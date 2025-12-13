"""
홍와우의 와쿠와쿠 - Backend 서버 (v2.0)
Emotion-Only Pneumatic Robot Controller
"""

from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
from ultralytics import YOLO
import serial
import json
import threading
import time
from collections import deque
import cv2
from datetime import datetime

app = Flask(__name__, template_folder='../frontend', static_folder='../frontend')
socketio = SocketIO(app, cors_allowed_origins="*")

import os

# ==================== 설정 ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG = {
    'esp32_port': '/dev/tty.usbserial-1420',  # macOS
    'esp32_baud': 115200,
    'model_path': os.path.join(BASE_DIR, '../feryolo-11x-64.pt'),
    'camera_device': 1,  # 1: 카메라 장치
    'update_interval': 0.5,  # Seconds
    'history_size': 50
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

    def connect(self):
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=1)
            time.sleep(2) # Wait for ESP32 reset
            self.connected = True
            system_state['robot_status'] = 'Connected'
            print(f"✅ Robot Connected on {self.port}")
        except Exception as e:
            self.connected = False
            system_state['robot_status'] = 'Disconnected'
            print(f"❌ Robot Connection Failed: {e}")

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

    def close(self):
        if self.connected and self.ser:
            self.ser.close()

# ==================== YOLO Emotion Recognizer ====================
class EmotionRecognizer:
    def __init__(self, model_path=CONFIG['model_path']):
        self.cap = None
        try:
            print(f"📂 Loading model from: {model_path}")
            self.model = YOLO(model_path)
            print("✅ YOLO Model Loaded")
            
            print(f"📷 Opening camera {CONFIG['camera_device']}...")
            # Try default backend first
            self.cap = cv2.VideoCapture(CONFIG['camera_device'])
            if not self.cap.isOpened():
                print("⚠️ Default camera backend failed. Trying AVFOUNDATION...")
                self.cap = cv2.VideoCapture(CONFIG['camera_device'], cv2.CAP_AVFOUNDATION)
            
            if not self.cap.isOpened():
                print("❌ Failed to open camera! Please check camera permissions or device index.")
            else:
                print("✅ Camera Opened Successfully")
                
        except Exception as e:
            print(f"❌ EmotionRecognizer Init Failed: {e}")
    
    def detect_emotion(self):
        if not self.cap or not self.cap.isOpened():
            # print("⚠️ Camera not ready")
            return None, 0.0
        
        ret, frame = self.cap.read()
        if not ret:
            print("⚠️ Failed to read frame from camera")
            return None, 0.0
        
        # Run inference
        try:
            results = self.model(frame, device="mps", verbose=False)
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
                # print(f"🔍 Detected classification: {emotion} ({confidence:.3f})")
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

    def release(self):
        if self.cap:
            self.cap.release()

# ==================== Main Monitoring Loop ====================
def monitoring_loop():
    print("🚀 Starting Monitoring Loop...")
    
    global robot_controller
    if robot_controller is None:
        robot_controller = RobotController()
    
    recognizer = EmotionRecognizer()
    
    last_emotion = "neutral"
    
    while system_state['is_running']:
        try:
            # 1. Detect Emotion
            emotion, confidence = recognizer.detect_emotion()
            
            # 감정이 None이면 neutral로 처리
            if emotion is None:
                emotion = 'neutral'
                confidence = 0.0
            
            # 2. Update State
            system_state['current_emotion'] = emotion
            system_state['emotion_confidence'] = confidence
            
            timestamp = datetime.now().strftime("%H:%M:%S")
            system_state['history']['emotions'].append(emotion)
            system_state['history']['timestamps'].append(timestamp)
            
            # 3. Control Robot
            if robot_controller:
                robot_controller.send_emotion(emotion)
            
            # 4. Emit to Frontend
            socketio.emit('update', {
                'emotion': emotion,
                'confidence': f"{confidence*100:.1f}",
                'robot_status': system_state['robot_status'],
                'timestamp': timestamp
            })
            
            time.sleep(CONFIG['update_interval'])
            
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

@app.route('/api/history')
def get_history():
    return jsonify({
        'emotions': list(system_state['history']['emotions']),
        'timestamps': list(system_state['history']['timestamps'])
    })

@app.route('/api/control', methods=['POST'])
def manual_control():
    global robot_controller
    data = request.json
    cmd = data.get('command')
    
    if robot_controller is None:
        robot_controller = RobotController()
        
    if robot_controller and cmd:
        robot_controller.send_emotion(cmd)
        return jsonify({'status': 'sent', 'command': cmd})
    
    return jsonify({'status': 'error', 'message': 'Robot connection failed'}), 500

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
    emit('system_status', {'status': 'stopped'})

if __name__ == '__main__':
    print("WAKUWAKU Server v2.0 Starting...")
    socketio.run(app, host='0.0.0.0', port=5050, debug=True)
