"""
홍와우의 와쿠와쿠 - Backend 서버 (v2.0)
Emotion-Only Pneumatic Robot Controller
"""

from flask import Flask, render_template, jsonify, request
from flask import Response
from flask_socketio import SocketIO, emit
from ultralytics import YOLO
import serial
import json
import threading
import time
from collections import deque
import cv2
from datetime import datetime
import numpy as np
import glob
import sys
import sqlite3

app = Flask(__name__, template_folder='../frontend', static_folder='../frontend')
socketio = SocketIO(app, cors_allowed_origins="*")

import os

# ==================== 설정 ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'wakuwaku.db')

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS emotion_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT (datetime('now', 'localtime')),
                emotion TEXT,
                confidence REAL,
                waku_index REAL
            )
        ''')
        conn.commit()

def save_emotion_log(emotion, confidence, waku_index):
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO emotion_logs (timestamp, emotion, confidence, waku_index)
                VALUES (datetime('now', 'localtime'), ?, ?, ?)
            ''', (emotion, confidence, waku_index))
            conn.commit()
    except Exception as e:
        print(f"DB Error: {e}")

# Initialize DB
init_db()

CONFIG = {
    'esp32_port': '/dev/tty.usbserial-1130',  # macOS
    'esp32_baud': 115200,
    'model_path': os.path.join(BASE_DIR, '../feryolo-11x-64.pt'),
    'camera_device': 1,  # 1: 카메라 장치
    'camera_flip_horizontal': True,  # 좌우 반전(거울 모드)
    'inference_max_width': 640,  # YOLO 추론 입력 리사이즈(가로 최대)
    # UI update cadence (Socket.IO emit). Inference can run faster than this.
    # Emit ~6-7 updates/sec by default (UI friendly)
    'emit_interval': 0.15,  # Seconds
    # Minimum time between inferences (0 = as fast as possible)
    'min_infer_interval': 0.0,  # Seconds
    'aggregation_window': 24,  # frames to combine between emits
    'history_size': 50
}

# Candidate camera indices to try on macOS when capture is black/frozen.
# Preference order: configured device, then common alternates.
CAMERA_FALLBACK_INDICES = [0, 1, 2]

# Debug toggles (keep default OFF to preserve original behavior)
DEBUG_EMOTION = os.getenv('WAKUWAKU_DEBUG_EMOTION', '0') == '1'
DEBUG_SAVE_FRAME = os.getenv('WAKUWAKU_DEBUG_SAVE_FRAME', '0') == '1'

def print_macos_tips():
    """Print tips for macOS users"""
    if sys.platform.startswith('darwin'):
        print("\n" + "="*50)
        print("💡 [macOS 꿀팁] 인식률을 높이려면?")
        print("   화면 우측 상단 '제어 센터' -> '비디오 효과' -> '인물 사진'을 켜보세요.")
        print("   배경이 흐려지면 얼굴 인식이 더 정확해질 수 있습니다.")
        print("="*50 + "\n")

# Runtime (UI) debug override (default OFF)
runtime_debug = {
    'enabled': False,
    'save_frame_once': False,
}

# ==================== 전역 상태 ====================
system_state = {
    'is_running': False,
    'current_emotion': 'neutral',
    'emotion_confidence': 0.0,
    'robot_status': 'Connected', # Connected, Disconnected
    'history': {
        'emotions': deque(maxlen=CONFIG['history_size']),
        'timestamps': deque(maxlen=CONFIG['history_size'])
    }
}

# Latest frame for preview streaming (updated by monitoring loop)
latest_frame = {
    'bgr': None,
    'ts': 0.0,
}

# Dedicated camera capture (single capture shared by preview + inference)
camera_capture = {
    'cap': None,
    'running': False,
    'thread': None,
    'lock': threading.Lock(),
}

# Global Robot Instance
robot_controller = None

# ==================== Robot Controller ====================
class RobotController:
    def __init__(self, port=CONFIG['esp32_port'], baud=CONFIG['esp32_baud']):
        self.port = port
        self.baud = baud
        self.ser = None
        self.connected = False
        self.connect()

    def _find_esp32_port(self):
        """Find potential ESP32 ports on macOS/Linux"""
        if sys.platform.startswith('darwin'):
            patterns = ['/dev/tty.usbserial*', '/dev/tty.usbmodem*', '/dev/tty.SLAB_USBtoUART*']
        elif sys.platform.startswith('linux'):
            patterns = ['/dev/ttyUSB*', '/dev/ttyACM*']
        else:
            return []
            
        ports = []
        for p in patterns:
            ports.extend(glob.glob(p))
        return ports

    def connect(self):
        # 1. Try configured port first
        try:
            print(f"🔌 Connecting to configured port {self.port}...")
            self.ser = serial.Serial(self.port, self.baud, timeout=1)
            time.sleep(2) # Wait for ESP32 reset
            self.connected = True
            system_state['robot_status'] = 'Connected'
            print(f"✅ Robot Connected on {self.port}")
            return
        except Exception as e:
            print(f"⚠️ Configured port failed: {e}")
        
        # 2. Auto-discovery
        print("🔎 Searching for other ports...")
        candidates = self._find_esp32_port()
        for p in candidates:
            if p == self.port: continue # Already tried
            try:
                print(f"   Trying {p}...")
                self.ser = serial.Serial(p, self.baud, timeout=1)
                time.sleep(2)
                self.connected = True
                self.port = p # Update current port
                system_state['robot_status'] = 'Connected'
                print(f"✅ Robot Auto-Connected on {self.port}")
                return
            except Exception:
                pass
        
        self.connected = False
        system_state['robot_status'] = 'Disconnected'
        print("❌ Robot Connection Failed (No valid port found)")

    def send_emotion(self, emotion):
        """Send emotion command to ESP32"""
        if not self.connected:
            # Try to reconnect periodically?
            # For now just return
            return

        try:
            # Command format: "HAPPY\n"
            cmd = f"{emotion.upper()}\n"
            self.ser.write(cmd.encode())
            # print(f"📤 Sent to Robot: {cmd.strip()}")
        except Exception as e:
            print(f"❌ Send Failed: {e}")
            self.connected = False
            system_state['robot_status'] = 'Disconnected'

    def send_raw(self, cmd_str):
        """Send raw command string to ESP32"""
        if not self.connected:
            return False
        try:
            cmd = f"{cmd_str}\n"
            self.ser.write(cmd.encode())
            print(f"📤 Sent Raw to Robot: {cmd.strip()}")
            return True
        except Exception as e:
            print(f"❌ Send Raw Failed: {e}")
            self.connected = False
            system_state['robot_status'] = 'Disconnected'
            return False

    def close(self):
        if self.connected and self.ser:
            self.ser.close()

# ==================== YOLO Emotion Recognizer ====================
class EmotionRecognizer:
    def __init__(self, model_path=CONFIG['model_path']):
        # Inference no longer owns the camera. We consume frames from `latest_frame`.
        self.cap = None
        self._debug_last_print = 0.0
        self._prev_sig = None
        self._prev_sig_t = 0.0
        self._saved_once = False
        self._frozen_streak = 0
        self._backend_mode = None
        try:
            print(f"📂 Loading model from: {model_path}")
            self.model = YOLO(model_path)
            print("✅ YOLO Model Loaded")
            
            print_macos_tips()  # Show tips after model load

            self._last_infer_ms = 0.0
            self._last_e2e_ms = 0.0
            
            # Ensure shared camera capture is running.
            _ensure_camera_capture_running()
                
        except Exception as e:
            print(f"❌ EmotionRecognizer Init Failed: {e}")

    # Camera handling moved to shared capture thread.
    
    def detect_emotion(self):
        # Consume the most recent frame from the shared camera capture.
        frame = latest_frame.get('bgr')
        if frame is None:
            return None, 0.0

        # Copy to avoid concurrent mutation / keep inference consistent
        try:
            frame = frame.copy()
        except Exception:
            pass

        # Mirror mode to match the on-screen preview
        try:
            if CONFIG.get('camera_flip_horizontal', False):
                frame = cv2.flip(frame, 1)
        except Exception:
            pass

        # `latest_frame` is updated by capture thread; no need to overwrite here.

        # Debug: detect frozen frames (signature from downscaled grayscale)
        debug_on = DEBUG_EMOTION or runtime_debug.get('enabled', False)
        save_frame = DEBUG_SAVE_FRAME or runtime_debug.get('save_frame_once', False)

        if debug_on:
            try:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                small = cv2.resize(gray, (64, 36), interpolation=cv2.INTER_AREA)
                sig = int(np.mean(small) * 1000) ^ int(np.std(small) * 1000)
                now = time.time()
                if self._prev_sig is not None and now - self._prev_sig_t > 1.0:
                    same = (sig == self._prev_sig)
                    self._prev_sig_t = now
                    self._prev_sig = sig
                    if same:
                        self._frozen_streak += 1
                    else:
                        self._frozen_streak = 0
                    print(f"🧪 frame_sig={sig} frozen={same} frozen_streak={self._frozen_streak}")

                    # If frames look frozen for a few seconds, ask capture thread to reopen.
                    if self._frozen_streak >= 3:
                        print("⚠️ Camera frames look frozen. Re-opening shared capture...")
                        try:
                            _reopen_camera_capture()
                        except Exception:
                            pass
                        self._frozen_streak = 0
                        return None, 0.0
                elif self._prev_sig is None:
                    self._prev_sig = sig
                    self._prev_sig_t = now

                if save_frame and not self._saved_once:
                    # Save only when it's clearly not a black frame
                    try:
                        vmax = int(frame.max())
                    except Exception:
                        vmax = 0
                    if vmax > 10:
                        out_path = os.path.join(BASE_DIR, 'debug_frame.jpg')
                        cv2.imwrite(out_path, frame)
                        self._saved_once = True
                        print(f"🧪 saved debug frame -> {out_path}")
                        # One-shot save requested from UI
                        runtime_debug['save_frame_once'] = False
            except Exception as e:
                print(f"⚠️ debug frame signature failed: {e}")
        
        # Prepare frame for inference (resize to reduce compute)
        infer_frame = frame
        try:
            max_w = int(CONFIG.get('inference_max_width') or 0)
            if max_w and infer_frame is not None:
                h, w = infer_frame.shape[:2]
                if w > max_w:
                    new_h = int(h * (max_w / float(w)))
                    infer_frame = cv2.resize(infer_frame, (max_w, new_h), interpolation=cv2.INTER_AREA)
        except Exception:
            infer_frame = frame

        # Run inference
        try:
            e2e0 = time.time()
            t0 = time.time()
            results = self.model(infer_frame, device="mps", verbose=False)
            t1 = time.time()
            self._last_infer_ms = (t1 - t0) * 1000.0
            self._last_e2e_ms = (time.time() - e2e0) * 1000.0
        except Exception as e:
            print(f"❌ Model inference error: {e}")
            return None, 0.0

        if not results or len(results) == 0:
            return None, 0.0

        result = results[0]

        # ------------------------------
        # Case 1: Classification (result.probs)
        # ------------------------------
        probs = getattr(result, 'probs', None)
        if probs is not None:
            try:
                emotion_id = int(probs.top1)
                confidence = float(probs.top1conf)  # 0..1
                emotion = self.model.names.get(emotion_id, str(emotion_id)).lower()

                # Debug: print top-k occasionally (once every ~2s)
                now = time.time()
                if now - self._debug_last_print > 2.0:
                    self._debug_last_print = now
                    try:
                        top5 = getattr(probs, 'top5', None)
                        top5conf = getattr(probs, 'top5conf', None)
                        if top5 is not None and top5conf is not None:
                            # ultralytics may return lists OR tensors depending on version/device
                            if hasattr(top5, "tolist"):
                                ids_raw = top5.tolist()
                            else:
                                ids_raw = list(top5)
                            if hasattr(top5conf, "tolist"):
                                confs_raw = top5conf.tolist()
                            else:
                                confs_raw = list(top5conf)

                            ids = [int(x) for x in ids_raw]
                            confs = [float(x) for x in confs_raw]
                            pairs = [(self.model.names.get(i, str(i)).lower(), c) for i, c in zip(ids, confs)]
                            print("🧪 top5:", ", ".join([f"{e}:{c:.2f}" for e, c in pairs[:3]]), "...")
                    except Exception:
                        # keep debug best-effort; never break inference
                        pass

                # --- [Correction Logic] ---
                # If 'sad' is detected but confidence is low (< 0.6), fallback to 'neutral'
                # This helps reduce false-positive sadness when face is just resting.
                if emotion == 'sad' and confidence < 0.65:
                    # Check if neutral is in top-k with decent score?
                    # For simplicity, just force neutral if sad is weak.
                    # print(f"🔧 Correcting weak sad({confidence:.2f}) -> neutral")
                    emotion = 'neutral'
                
                return emotion, confidence
            except Exception as e:
                print(f"⚠️ Error extracting probs: {e}")

        # ------------------------------
        # Case 2: Detection (result.boxes)
        # ------------------------------
        boxes = getattr(result, 'boxes', None)
        if boxes is not None:
            try:
                confs = getattr(boxes, 'conf', None)
                clss = getattr(boxes, 'cls', None)
                if confs is not None and clss is not None and len(confs) > 0:
                    # convert tensors -> list
                    try:
                        conf_list = confs.detach().cpu().tolist()
                    except Exception:
                        conf_list = list(confs)

                    try:
                        cls_list = clss.detach().cpu().tolist()
                    except Exception:
                        cls_list = list(clss)

                    # choose highest confidence detection (emotion)
                    best_i = max(range(len(conf_list)), key=lambda i: float(conf_list[i]))
                    cls_id = int(cls_list[best_i])
                    confidence = float(conf_list[best_i])  # 0..1
                    emotion = self.model.names.get(cls_id, str(cls_id)).lower()
                    # print(f"🔍 Detected box: {emotion} ({confidence:.3f})")
                    return emotion, confidence
            except Exception as e:
                print(f"⚠️ Error extracting boxes: {e}")

        return None, 0.0

    def last_inference_ms(self) -> float:
        try:
            return float(self._last_infer_ms)
        except Exception:
            return 0.0

    def last_e2e_ms(self) -> float:
        try:
            return float(self._last_e2e_ms)
        except Exception:
            return 0.0

    def release(self):
        # Shared capture is managed globally.
        return


def _open_shared_camera(preferred_index: int):
    """Open a single shared camera capture for both preview streaming and inference."""
    indices = [preferred_index] + [i for i in CAMERA_FALLBACK_INDICES if i != preferred_index]
    backends = [
        (cv2.CAP_AVFOUNDATION, "AVFOUNDATION"),
        (None, "DEFAULT"),
    ]

    for idx in indices:
        for backend, _label in backends:
            try:
                cap = cv2.VideoCapture(idx) if backend is None else cv2.VideoCapture(idx, backend)
                if not cap.isOpened():
                    try:
                        cap.release()
                    except Exception:
                        pass
                    continue
                try:
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                except Exception:
                    pass
                try:
                    cap.set(cv2.CAP_PROP_FPS, 30)
                except Exception:
                    pass
                # Reduce capture resolution to help throughput (best-effort)
                try:
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                except Exception:
                    pass

                # quick warmup
                for _ in range(5):
                    cap.read()
                    time.sleep(0.02)
                ret, frame = cap.read()
                if not ret or frame is None:
                    try:
                        cap.release()
                    except Exception:
                        pass
                    continue
                try:
                    if int(frame.max()) <= 10:
                        cap.release()
                        continue
                except Exception:
                    pass
                return cap
            except Exception:
                continue
    return None


def _camera_capture_loop():
    """Continuously capture frames for `/api/camera/stream` and inference."""
    target_fps = float(os.getenv('WAKUWAKU_PREVIEW_CAPTURE_FPS', '24'))
    interval = 1.0 / max(target_fps, 1.0)
    
    with camera_capture['lock']:
        if camera_capture.get('cap') is None:
            preferred_index = int(CONFIG.get('camera_device', 0) or 0)
            camera_capture['cap'] = _open_shared_camera(preferred_index)

    while camera_capture.get('running', False):
        cap = camera_capture.get('cap')
        if cap is None or not cap.isOpened():
            with camera_capture['lock']:
                try:
                    if camera_capture.get('cap') is not None:
                        camera_capture['cap'].release()
                except Exception:
                    pass
                preferred_index = int(CONFIG.get('camera_device', 0) or 0)
                camera_capture['cap'] = _open_shared_camera(preferred_index)
            time.sleep(0.2)
            continue

        ret, frame = cap.read()
        if ret and frame is not None:
            try:
                if CONFIG.get('camera_flip_horizontal', False):
                    frame = cv2.flip(frame, 1)
            except Exception:
                pass
            try:
                latest_frame['bgr'] = frame
                latest_frame['ts'] = time.time()
            except Exception:
                pass
        time.sleep(interval)


def _ensure_camera_capture_running():
    if camera_capture.get('running', False):
        return
    camera_capture['running'] = True
    t = threading.Thread(target=_camera_capture_loop, daemon=True)
    camera_capture['thread'] = t
    t.start()


def _reopen_camera_capture():
    """Force reopen of the shared camera capture."""
    preferred_index = int(CONFIG.get('camera_device', 0) or 0)
    with camera_capture['lock']:
        try:
            if camera_capture.get('cap') is not None:
                camera_capture['cap'].release()
        except Exception:
            pass
        camera_capture['cap'] = _open_shared_camera(preferred_index)

# ==================== Main Monitoring Loop ====================
def monitoring_loop():
    print("🚀 Starting Monitoring Loop...")
    
    global robot_controller
    if robot_controller is None:
        robot_controller = RobotController()
    
    recognizer = EmotionRecognizer()

    # Aggregate predictions between UI emits to improve stability/accuracy.
    # We keep a short rolling window of (emotion, confidence).
    agg_window = deque(maxlen=int(CONFIG.get('aggregation_window') or 24))
    last_emit_t = 0.0
    last_infer_t = 0.0
    last_log_t = 0.0
    
    while system_state['is_running']:
        try:
            now = time.time()

            # 1) Inference as fast as possible (optionally rate-limited)
            min_infer_interval = float(CONFIG.get('min_infer_interval') or 0.0)
            if (now - last_infer_t) >= min_infer_interval:
                emotion, confidence = recognizer.detect_emotion()
                infer_ms = recognizer.last_inference_ms()
                e2e_ms = recognizer.last_e2e_ms()
                last_infer_t = now

                if emotion is None:
                    emotion = 'neutral'
                    confidence = 0.0

                # store raw prediction for aggregation
                agg_window.append((emotion, float(confidence), float(infer_ms), float(e2e_ms)))

            # 2) Emit at a fixed cadence with aggregated result
            emit_interval = float(CONFIG.get('emit_interval') or 0.2)
            if (now - last_emit_t) >= emit_interval and len(agg_window) > 0:
                # weighted vote by confidence
                scores = {}
                happy_score_sum = 0.0
                infer_ms_last = 0.0
                e2e_ms_last = 0.0
                for e, c, ms, e2e in list(agg_window):
                    val = max(0.0, float(c))
                    scores[e] = scores.get(e, 0.0) + val
                    if e == 'happy':
                        happy_score_sum += val
                    infer_ms_last = ms
                    e2e_ms_last = e2e
                best_emotion = max(scores.keys(), key=lambda k: scores[k])
                total = sum(scores.values()) or 1.0
                best_conf = scores.get(best_emotion, 0.0) / total  # 0..1 (relative within window)
                wakuwaku_index = happy_score_sum / total # 0..1 (Happy ratio)

                # Update State
                system_state['current_emotion'] = best_emotion
                system_state['emotion_confidence'] = best_conf

                timestamp = datetime.now().strftime("%H:%M:%S")
                system_state['history']['emotions'].append(best_emotion)
                system_state['history']['timestamps'].append(timestamp)

                # Control Robot (use aggregated decision)
                if robot_controller:
                    robot_controller.send_emotion(best_emotion)

                socketio.emit('update', {
                    # Smoothed decision (used for both UI and robot)
                    'emotion': best_emotion,
                    'confidence': f"{best_conf*100:.1f}",
                    'smoothed_emotion': best_emotion,
                    'smoothed_confidence': f"{best_conf*100:.1f}",
                    'wakuwaku_index': f"{wakuwaku_index*100:.1f}", # New: Happy Score
                    'robot_status': system_state['robot_status'],
                    'timestamp': timestamp,
                    # Model-only forward timing (can be very high FPS on small inputs)
                    'model_ms': round(float(infer_ms_last), 2),
                    'model_fps': round(1000.0 / float(infer_ms_last), 2) if infer_ms_last and infer_ms_last > 0 else 0.0,
                    # End-to-end detect_emotion timing
                    'e2e_ms': round(float(e2e_ms_last), 2),
                    'e2e_fps': round(1000.0 / float(e2e_ms_last), 2) if e2e_ms_last and e2e_ms_last > 0 else 0.0,
                })

                last_emit_t = now

            # 3) Save to DB periodically (e.g., every 10 seconds)
            log_interval = 10.0
            if (now - last_log_t) >= log_interval and len(agg_window) > 0:
                scores = {}
                happy_score_sum = 0.0
                for e, c, ms, e2e in list(agg_window):
                    val = max(0.0, float(c))
                    scores[e] = scores.get(e, 0.0) + val
                    if e == 'happy':
                        happy_score_sum += val
                
                if scores:
                    best_emotion = max(scores.keys(), key=lambda k: scores[k])
                    total = sum(scores.values()) or 1.0
                    best_conf = scores.get(best_emotion, 0.0) / total
                    wakuwaku_index = happy_score_sum / total
                    
                    # Use local time for logging
                    save_emotion_log(best_emotion, best_conf, wakuwaku_index)
                    last_log_t = now

            # tiny sleep to prevent 100% CPU busy-loop
            time.sleep(0.001)
            
        except Exception as e:
            print(f"⚠️ Loop Error: {e}")
            time.sleep(1)
            
    # Cleanup
    # Don't close robot_controller here if we want to keep it alive for manual control?
    # But if monitoring stops, maybe we should close it?
    # Let's keep it open or handle it gracefully.
    # robot_controller.close() 
    recognizer.release()
    print("🛑 Monitoring Stopped")

# ==================== Flask Routes ====================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/status')
def get_status():
    return jsonify({
        'is_running': system_state['is_running'],
        'current_emotion': system_state['current_emotion'],
        'robot_status': system_state['robot_status']
    })


@app.route('/api/camera/stream')
def camera_stream():
    """MJPEG stream of the latest camera frame captured by the backend.

    This avoids browser getUserMedia() camera contention on macOS.
    """

    # Make sure shared camera capture is running even if monitoring isn't started.
    _ensure_camera_capture_running()

    def gen():
        boundary = b"--frame"

        # Preview tuning knobs (keep conservative defaults)
        target_fps = float(os.getenv('WAKUWAKU_STREAM_FPS', '15'))
        jpeg_quality = int(os.getenv('WAKUWAKU_STREAM_JPEG_QUALITY', '70'))
        max_width = int(os.getenv('WAKUWAKU_STREAM_MAX_WIDTH', '960'))
        frame_interval = 1.0 / max(target_fps, 1.0)

        last_ts = 0.0
        last_send_t = 0.0

        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality]

        while True:
            frame = latest_frame.get('bgr')
            ts = float(latest_frame.get('ts') or 0.0)

            if frame is None:
                time.sleep(0.05)
                continue

            # If monitoring loop isn't producing new frames yet, don't burn CPU.
            if ts <= last_ts:
                time.sleep(0.01)
                continue

            # Cap output FPS (also protects CPU)
            now = time.time()
            if (now - last_send_t) < frame_interval:
                time.sleep(0.001)
                continue

            try:
                out = frame
                # Resize for preview to reduce encode cost + network
                try:
                    h, w = out.shape[:2]
                    if w > max_width:
                        new_h = int(h * (max_width / float(w)))
                        out = cv2.resize(out, (max_width, new_h), interpolation=cv2.INTER_AREA)
                except Exception:
                    pass

                ok, jpg = cv2.imencode('.jpg', out, encode_params)
                if not ok:
                    time.sleep(0.01)
                    continue

                data = jpg.tobytes()
                yield boundary + b"\r\n" + b"Content-Type: image/jpeg\r\n\r\n" + data + b"\r\n"

                last_ts = ts
                last_send_t = now
            except Exception:
                time.sleep(0.05)

    return Response(
        gen(),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={
            # Best-effort: reduce buffering that can increase latency/stutter
            'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
            'Pragma': 'no-cache',
        },
    )

@app.route('/api/history')
def get_history():
    return jsonify({
        'emotions': list(system_state['history']['emotions']),
        'timestamps': list(system_state['history']['timestamps'])
    })

@app.route('/api/diary', methods=['GET'])
def get_diary_logs():
    try:
        limit = request.args.get('limit', 100)
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM emotion_logs ORDER BY id DESC LIMIT ?', (limit,))
            rows = cursor.fetchall()
            logs = [dict(row) for row in rows]
            return jsonify(logs)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/control', methods=['POST'])
def manual_control():
    global robot_controller
    data = request.json
    cmd = data.get('command')
    
    if robot_controller is None:
        robot_controller = RobotController()
        
    if robot_controller and cmd:
        # Force reconnect if disconnected
        if not robot_controller.connected:
            print("⚠️ Robot disconnected, attempting to reconnect for manual command...")
            robot_controller.connect()
            
        robot_controller.send_emotion(cmd)
        return jsonify({'status': 'sent', 'command': cmd})
    
    return jsonify({'status': 'error', 'message': 'Robot connection failed'}), 500

@app.route('/api/robot/config', methods=['POST'])
def robot_config():
    global robot_controller
    data = request.json
    duration = data.get('duration')
    power = data.get('power')
    
    if robot_controller is None:
        robot_controller = RobotController()
        
    if robot_controller and duration is not None and power is not None:
        cmd = f"SET_AIR {duration} {power}"
        if robot_controller.send_raw(cmd):
            return jsonify({'status': 'sent', 'command': cmd})
        else:
            return jsonify({'status': 'error', 'message': 'Send failed'}), 500
            
    return jsonify({'status': 'error', 'message': 'Invalid parameters'}), 400

@app.route('/api/debug', methods=['GET', 'POST'])
def debug_settings():
    """Runtime debug toggle.

    GET  -> current settings
    POST -> { enabled: bool }
    """
    if request.method == 'POST':
        data = request.json or {}
        if 'enabled' in data:
            runtime_debug['enabled'] = bool(data.get('enabled'))
        return jsonify({'ok': True, **runtime_debug})
    return jsonify({'ok': True, **runtime_debug})


@app.route('/api/debug/frame', methods=['POST'])
def debug_save_frame():
    """Ask backend to save a fresh debug_frame.jpg once (when a non-black frame is available)."""
    runtime_debug['save_frame_once'] = True
    return jsonify({'ok': True, **runtime_debug})


@app.route('/api/config', methods=['GET', 'POST'])
def handle_config():
    """Get or Update runtime configuration."""
    if request.method == 'POST':
        data = request.json
        # Update allowed keys safely
        allowed_keys = ['emit_interval', 'aggregation_window', 'min_infer_interval']
        for k in allowed_keys:
            if k in data:
                try:
                    CONFIG[k] = float(data[k])
                except ValueError:
                    pass
        print(f"⚙️ Config Updated: {CONFIG}")
        return jsonify({'status': 'ok', 'config': CONFIG})
    
    return jsonify(CONFIG)

@app.route('/api/camera/config', methods=['POST'])
def camera_config():
    data = request.json
    if 'device_id' in data:
        try:
            new_id = int(data['device_id'])
            CONFIG['camera_device'] = new_id
            _reopen_camera_capture()
            return jsonify({"status": "ok", "message": f"Camera changed to {new_id}"})
        except ValueError:
            return jsonify({"status": "error", "message": "Invalid device_id"}), 400
    return jsonify({"status": "error", "message": "No device_id provided"}), 400

# ==================== SocketIO Events ====================

@socketio.on('connect')
def handle_connect():
    print("Client Connected")
    emit('system_status', {'is_running': system_state['is_running']})

@socketio.on('start_monitoring')
def handle_start():
    if not system_state['is_running']:
        system_state['is_running'] = True
        threading.Thread(target=monitoring_loop, daemon=True).start()
        emit('system_status', {'status': 'started'})

@socketio.on('stop_monitoring')
def handle_stop():
    system_state['is_running'] = False
    # Best-effort: stop preview capture to release camera when user stops.
    try:
        camera_capture['running'] = False
        cap = camera_capture.get('cap')
        if cap is not None:
            cap.release()
        camera_capture['cap'] = None
    except Exception:
        pass
    emit('system_status', {'status': 'stopped'})

if __name__ == '__main__':
    print("WAKUWAKU Server v2.0 Starting...")
    socketio.run(app, host='0.0.0.0', port=5050, debug=True)
