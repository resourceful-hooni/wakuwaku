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

# ==================== 설정 ====================
CONFIG = {
    'esp32_port': '/dev/tty.usbserial-1420',  # macOS
    'esp32_baud': 115200,
    'model_path': 'feryolo-11x-64.pt',
    'camera_device': 1,  # 0: External, 1: Internal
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
        try:
            self.model = YOLO(model_path)
            self.cap = cv2.VideoCapture(CONFIG['camera_device'], cv2.CAP_AVFOUNDATION)
            # Optimize camera
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            print("✅ YOLO Model Loaded")
        except Exception as e:
            print(f"❌ YOLO Load Failed: {e}")
    
    def detect_emotion(self):
        ret, frame = self.cap.read()
        if not ret:
            return None, 0.0
        
        results = self.model(frame, device="mps", verbose=False)
        
        if len(results) > 0:
            result = results[0]
            if hasattr(result, 'probs') and result.probs is not None:
                emotion_id = result.probs.top1
                emotion = self.model.names[emotion_id].lower()
                confidence = float(result.probs.top1conf)
                return emotion, confidence
        
        return None, 0.0

    def release(self):
        if self.cap:
            self.cap.release()

# ==================== Main Monitoring Loop ====================
def monitoring_loop():
    print("🚀 Starting Monitoring Loop...")
    
    robot = RobotController()
    recognizer = EmotionRecognizer()
    
    last_emotion = "neutral"
    
    while system_state['is_running']:
        try:
            # 1. Detect Emotion
            emotion, confidence = recognizer.detect_emotion()
            
            if emotion:
                # 2. Update State
                system_state['current_emotion'] = emotion
                system_state['emotion_confidence'] = confidence
                
                timestamp = datetime.now().strftime("%H:%M:%S")
                system_state['history']['emotions'].append(emotion)
                system_state['history']['timestamps'].append(timestamp)
                
                # 3. Control Robot (Only send if emotion changes or periodically?)
                # Sending every loop might flood serial if interval is short.
                # But ESP32 handles state. Sending same command is fine (idempotent).
                # To reduce traffic, maybe send only on change?
                # But if packet loss, robot might get stuck.
                # Let's send every time for robustness, ESP32 parses fast.
                
                robot.send_emotion(emotion)
                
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
    robot.close()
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
