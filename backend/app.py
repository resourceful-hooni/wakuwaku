"""
홍와우의 와쿠와쿠 - Backend 서버
내일 학교 갈 생각에 와쿠와쿠해!

통합 감정 + 생체신호 분석 시스템
"""

from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit, join_room, leave_room
import cv2
from ultralytics import YOLO
import serial
import json
import threading
import time
from collections import deque
import numpy as np
from datetime import datetime

app = Flask(__name__, template_folder='../frontend', static_folder='../frontend')
socketio = SocketIO(app, cors_allowed_origins="*")

# ==================== 설정 ====================
CONFIG = {
    'esp32_port': '/dev/tty.usbserial-1420',  # macOS
    'esp32_baud': 115200,
    'model_path': 'feryolo-11x-64.pt',
    'camera_device': 1,  # 맥북 내장 카메라로 변경 (0: 외부 카메라, 1: 내장 카메라)
    'update_interval': 0.5,  # 초
    'buffer_size': 60  # 60초 데이터 버퍼
}

# ==================== 전역 상태 ====================
system_state = {
    'is_running': False,
    'current_emotion': 'neutral',
    'emotion_confidence': 0.0,
    'biometric_data': {
        'heart_rate': 0,
        'hrv': 0,
        'gsr': 0,
        'temperature': 0.0,
        'emg_left': 0,
        'emg_right': 0
    },
    'analysis': {
        'stress_level': 0,  # 0-100
        'wellness_score': 0,  # 0-100
        'emotion_stability': 'stable',  # stable, unstable, high_stress
        'recommendation': '',
        'wakuwaku_level': 0  # 와쿠와쿠 지수 (0-100)
    },
    'history': {
        'emotions': deque(maxlen=CONFIG['buffer_size']),
        'heart_rates': deque(maxlen=CONFIG['buffer_size']),
        'stress_levels': deque(maxlen=CONFIG['buffer_size']),
        'wakuwaku_levels': deque(maxlen=CONFIG['buffer_size'])
    },
    'feedback': {
        'haptic_intensity': 0,
        'haptic_pattern': 'none',
        'temperature_mode': 'neutral',
        'temperature_intensity': 0
    }
}

# ==================== ESP32 시리얼 통신 ====================
class BiometricController:
    def __init__(self, port=CONFIG['esp32_port'], baud=CONFIG['esp32_baud']):
        try:
            self.ser = serial.Serial(port, baud, timeout=1)
            time.sleep(2)  # ESP32 부팅 대기
            self.connected = True
            print("✅ ESP32 연결 성공")
        except Exception as e:
            self.connected = False
            print(f"❌ ESP32 연결 실패: {e}")
    
    def send_feedback(self, haptic_data, temperature_data):
        """
        햅틱 + 온도 피드백 전송
        
        haptic_data: {
            'intensity': 0-100,
            'pattern': 'pulse', 'wave', 'relax', 'calming'
        }
        temperature_data: {
            'mode': 'heat', 'cool', 'neutral',
            'intensity': 0-100
        }
        """
        if not self.connected:
            return
        
        data = {
            'cmd': 'feedback',
            'haptic': haptic_data,
            'temperature': temperature_data,
            'timestamp': time.time()
        }
        
        try:
            json_data = json.dumps(data) + '\n'
            self.ser.write(json_data.encode())
        except Exception as e:
            print(f"❌ 피드백 전송 실패: {e}")
    
    def read_biometric_data(self):
        """
        ESP32에서 생체신호 데이터 수신
        
        반환 형식:
        {
            'heart_rate': int,
            'hrv': float,
            'gsr': int (0-4095),
            'temperature': float,
            'emg_left': int,
            'emg_right': int,
            'signal_quality': float (0-1)
        }
        """
        if self.ser.in_waiting > 0:
            try:
                line = self.ser.readline().decode().strip()
                data = json.loads(line)
                return data
            except:
                return None
        return None
    
    def close(self):
        if self.connected:
            self.ser.close()

# ==================== YOLO 감정 인식 ====================
class EmotionRecognizer:
    def __init__(self, model_path=CONFIG['model_path']):
        try:
            self.model = YOLO(model_path)
            self.cap = cv2.VideoCapture(CONFIG['camera_device'], cv2.CAP_AVFOUNDATION)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            print("✅ YOLO 모델 및 카메라 로드 성공")
        except Exception as e:
            print(f"❌ YOLO 모델 로드 실패: {e}")
    
    def detect_emotion(self):
        """
        카메라에서 감정 인식
        반환: (emotion, confidence, fps)
        """
        ret, frame = self.cap.read()
        if not ret:
            return None, 0.0, 0
        
        start_time = time.time()
        results = self.model(frame, device="mps", verbose=False)
        end_time = time.time()
        inference_time = end_time - start_time
        fps = 1 / inference_time if inference_time > 0 else 0
        
        if len(results) > 0:
            result = results[0]
            if hasattr(result, 'probs') and result.probs is not None:
                emotion_id = result.probs.top1
                emotion = self.model.names[emotion_id].lower()
                confidence = float(result.probs.top1conf)
                return emotion, confidence, fps
        
        return None, 0.0, fps

# ==================== 생체신호 분석 엔진 ====================
class BiometricAnalyzer:
    """감정 + 생체신호 통합 분석"""
    
    def __init__(self):
        self.emotion_color_map = {
            'happy': '#FFD700',
            'sad': '#4169E1',
            'angry': '#FF4500',
            'fearful': '#9932CC',
            'neutral': '#808080'
        }
    
    def calculate_stress_level(self, heart_rate, hrv, gsr, emg_avg):
        """
        스트레스 레벨 계산 (0-100)
        
        기준:
        - 심박수: 60-100 정상, >100 상승
        - HRV: >50ms 정상, <50ms 스트레스
        - GSR: 저항 높을수록 스트레스 높음
        - EMG: 근육 긴장 지표
        """
        stress = 0
        
        # 심박수 기반 (30점)
        if heart_rate > 100:
            stress += min(30, (heart_rate - 100) * 0.5)
        elif heart_rate < 60:
            stress += 15  # 너무 낮으면 불안
        
        # HRV 기반 (30점)
        if hrv < 50:
            stress += 30 - (hrv / 50 * 30)
        
        # GSR 기반 (20점)
        # GSR이 높으면 스트레스 높음
        gsr_normalized = min(100, gsr / 20)  # 0-2000 → 0-100
        stress += gsr_normalized * 0.2
        
        # EMG 기반 (20점)
        emg_normalized = min(100, emg_avg / 300)  # 0-300 → 0-100
        stress += emg_normalized * 0.2
        
        return min(100, int(stress))
    
    def calculate_hrv(self, heart_rates):
        """
        HRV (Heart Rate Variability) 계산
        최근 10개 심박수 데이터로 변이도 계산
        """
        if len(heart_rates) < 2:
            return 50  # 기본값
        
        rr_intervals = []
        for i in range(1, len(heart_rates)):
            rr = (60000 / heart_rates[i]) if heart_rates[i] > 0 else 1000
            rr_intervals.append(rr)
        
        hrv = np.std(rr_intervals)
        return max(0, min(100, hrv))
    
    def calculate_wellness_score(self, emotion, stress_level, gsr):
        """
        웰니스 점수 계산 (0-100)
        높을수록 좋음
        """
        wellness = 100
        
        # 감정 영향 (-30점 ~ 0)
        emotion_scores = {
            'happy': 0,
            'neutral': -10,
            'sad': -20,
            'fearful': -25,
            'angry': -30
        }
        wellness += emotion_scores.get(emotion, -15)
        
        # 스트레스 영향
        wellness -= stress_level * 0.5
        
        return max(0, min(100, int(wellness)))
    
    def calculate_wakuwaku_level(self, emotion, confidence, wellness_score):
        """
        와쿠와쿠 지수 계산 (0-100)
        행복도 + 안정성 기반
        
        와쿠와쿠: 일본어로 들뜬 설렘, 기대감
        """
        wakuwaku = 0
        
        # 감정 기반
        emotion_wakuwaku = {
            'happy': 80,
            'neutral': 50,
            'sad': 10,
            'fearful': 20,
            'angry': 5
        }
        wakuwaku += emotion_wakuwaku.get(emotion, 30) * (confidence * 0.5 + 0.5)
        
        # 웰니스 기반
        wakuwaku += wellness_score * 0.3
        
        return min(100, int(wakuwaku))
    
    def get_recommendation(self, emotion, stress_level, wellness_score):
        """
        사용자 상태에 따른 추천사항
        """
        if stress_level > 70:
            return "🧘 깊게 숨을 쉬며 이완해보세요. 펠티어가 차가운 자극을 줄게요."
        elif stress_level > 50:
            return "😌 조금 긴장하고 있네요. 어깨를 돌려보세요!"
        elif emotion == 'happy' and wellness_score > 80:
            return "🎉 와쿠와쿠 최고 상태! 이 기분을 계속 유지하세요!"
        elif emotion == 'sad':
            return "💙 따뜻한 온도와 부드러운 진동이 도움이 될 거예요."
        elif emotion == 'fearful':
            return "🤗 괜찮아요. 손목의 따뜻함을 느껴보세요."
        else:
            return "😊 편안한 상태네요. 좋은 하루 되세요!"
    
    def analyze(self, emotion, confidence, biometric_data):
        """
        모든 데이터를 종합 분석
        """
        hr = biometric_data['heart_rate']
        gsr = biometric_data['gsr']
        emg_avg = (biometric_data['emg_left'] + biometric_data['emg_right']) / 2
        
        # 최근 HRV 계산
        if system_state['history']['heart_rates']:
            hrv = self.calculate_hrv(list(system_state['history']['heart_rates'])[-10:])
        else:
            hrv = 50
        
        # 스트레스 레벨
        stress_level = self.calculate_stress_level(hr, hrv, gsr, emg_avg)
        
        # 웰니스 점수
        wellness_score = self.calculate_wellness_score(emotion, stress_level, gsr)
        
        # 와쿠와쿠 지수
        wakuwaku_level = self.calculate_wakuwaku_level(emotion, confidence, wellness_score)
        
        # 감정 안정성
        emotion_stability = 'stable'
        if stress_level > 70:
            emotion_stability = 'high_stress'
        elif stress_level > 50:
            emotion_stability = 'unstable'
        
        # 추천사항
        recommendation = self.get_recommendation(emotion, stress_level, wellness_score)
        
        return {
            'stress_level': stress_level,
            'hrv': hrv,
            'wellness_score': wellness_score,
            'wakuwaku_level': wakuwaku_level,
            'emotion_stability': emotion_stability,
            'recommendation': recommendation
        }

# ==================== 피드백 제어 엔진 ====================
class FeedbackEngine:
    """감정 + 생체신호 기반 적응형 피드백"""
    
    def generate_feedback(self, emotion, analysis, biometric_data):
        """
        감정 + 분석 결과에 따른 최적 피드백 생성
        
        반환: {
            'haptic': {'intensity': 0-100, 'pattern': str},
            'temperature': {'mode': str, 'intensity': 0-100}
        }
        """
        stress = analysis['stress_level']
        emg_avg = (biometric_data['emg_left'] + biometric_data['emg_right']) / 2
        
        # ===== 햅틱 피드백 동기화 =====
        haptic = self._generate_haptic_pattern(emotion, stress, emg_avg)
        
        # ===== 온도 피드백 =====
        temperature = self._generate_temperature_feedback(emotion, stress, analysis['wellness_score'])
        
        return {
            'haptic': haptic,
            'temperature': temperature
        }
    
    def _generate_haptic_pattern(self, emotion, stress, emg_tension):
        """
        심박수 & GSR & EMG 동기화 햅틱 패턴
        
        핵심: 심박수와 동기화된 맥박 리듬 + GSR/EMG 강도 조절
        """
        
        if stress > 70:
            # 고스트레스: 이완 유도
            return {
                'intensity': 70,
                'pattern': 'calming_pulse',  # 천천운 맥박 리듬
                'sync': {
                    'to_heartbeat': True,
                    'target_bpm': 60  # 안정적인 60bpm으로 유도
                }
            }
        
        elif stress > 50:
            # 중간 스트레스: 이완 자극
            return {
                'intensity': 50,
                'pattern': 'relaxing_wave',  # 파동 리듬
                'sync': {
                    'to_heartbeat': True,
                    'target_bpm': 70
                }
            }
        
        elif emotion == 'happy':
            # 행복: 경쾌한 진동
            return {
                'intensity': 60,
                'pattern': 'cheerful_pulse',
                'sync': {
                    'to_heartbeat': True,
                    'target_bpm': 90
                }
            }
        
        elif emotion == 'sad':
            # 슬픔: 따뜻한 위로
            return {
                'intensity': 40,
                'pattern': 'soothing_pulse',  # 느린 맥박
                'sync': {
                    'to_heartbeat': True,
                    'target_bpm': 55
                }
            }
        
        elif emotion == 'fearful':
            # 불안: 안정화 진동
            return {
                'intensity': 50,
                'pattern': 'grounding_pulse',
                'sync': {
                    'to_heartbeat': True,
                    'target_bpm': 65
                }
            }
        
        elif emotion == 'angry':
            # 분노: 진정 유도
            return {
                'intensity': 80,
                'pattern': 'calming_pulse',
                'sync': {
                    'to_heartbeat': True,
                    'target_bpm': 60
                }
            }
        
        else:
            # 중립: 편안한 유지
            return {
                'intensity': 30,
                'pattern': 'gentle_pulse',
                'sync': {
                    'to_heartbeat': True,
                    'target_bpm': 70
                }
            }
    
    def _generate_temperature_feedback(self, emotion, stress, wellness):
        """
        감정에 따른 온도 제어
        """
        if stress > 70:
            # 고스트레스: 냉각 (진정)
            return {
                'mode': 'cool',
                'intensity': min(100, 60 + (stress - 70)),
                'duration': 5000  # 5초
            }
        
        elif emotion == 'happy':
            return {
                'mode': 'heat',
                'intensity': 70,
                'duration': 3000
            }
        
        elif emotion == 'sad':
            return {
                'mode': 'heat',
                'intensity': 60,
                'duration': 4000
            }
        
        elif emotion == 'fearful':
            return {
                'mode': 'heat',
                'intensity': 75,
                'duration': 5000
            }
        
        elif emotion == 'angry':
            return {
                'mode': 'cool',
                'intensity': 80,
                'duration': 4000
            }
        
        else:
            return {
                'mode': 'neutral',
                'intensity': 30,
                'duration': 2000
            }

# ==================== Flask Routes ====================

@app.route('/')
def index():
    """메인 페이지"""
    return render_template('index.html')

@app.route('/api/status')
def get_status():
    """시스템 상태 조회"""
    return jsonify({
        'is_running': system_state['is_running'],
        'current_emotion': system_state['current_emotion'],
        'emotion_confidence': system_state['emotion_confidence'],
        'biometric_data': system_state['biometric_data'],
        'analysis': system_state['analysis'],
        'feedback': system_state['feedback']
    })

@app.route('/api/start', methods=['POST'])
def start_system():
    """시스템 시작"""
    system_state['is_running'] = True
    socketio.emit('system_status', {'status': 'started'}, broadcast=True)
    return jsonify({'status': 'started'})

@app.route('/api/stop', methods=['POST'])
def stop_system():
    """시스템 중지"""
    system_state['is_running'] = False
    socketio.emit('system_status', {'status': 'stopped'}, broadcast=True)
    return jsonify({'status': 'stopped'})

@app.route('/api/history')
def get_history():
    """히스토리 조회"""
    return jsonify({
        'emotions': list(system_state['history']['emotions']),
        'heart_rates': list(system_state['history']['heart_rates']),
        'stress_levels': list(system_state['history']['stress_levels']),
        'wakuwaku_levels': list(system_state['history']['wakuwaku_levels'])
    })

# ==================== WebSocket 실시간 통신 ====================
@socketio.on('camera_emotion_stream')
def handle_camera_emotion_stream():
    """카메라 감정 인식 스트림"""
    print('📷 카메라 감정 인식 스트림 시작')
    emotion_recognizer = EmotionRecognizer(CONFIG['model_path'])
    while True:
        emotion, confidence, fps = emotion_recognizer.detect_emotion()
        print(f"🎭 감정: {emotion}, 신뢰도: {confidence}, FPS: {fps}")
        socketio.emit('camera_emotion_update', {
            'emotion': emotion,
            'confidence': f"{confidence*100:.1f}",
            'fps': f"{fps:.1f}"
        })
        time.sleep(CONFIG['update_interval'])

@socketio.on('connect')
def handle_connect():
    print("✅ 클라이언트 연결됨")
    emit('connect_response', {'data': '시스템에 연결되었습니다'})

@socketio.on('start_monitoring')
def handle_start_monitoring():
    """모니터링 시작"""
    print("👁️ 모니터링 시작")
    system_state['is_running'] = True
    emit('monitoring_status', {'status': 'started'})
    
    # 모니터링 스레드 시작
    threading.Thread(target=monitoring_loop, daemon=True).start()

def monitoring_loop():
    """메인 모니터링 루프"""
    
    # 컨트롤러 초기화
    biometric_controller = BiometricController()
    emotion_recognizer = EmotionRecognizer()
    analyzer = BiometricAnalyzer()
    feedback_engine = FeedbackEngine()
    
    # 최근 심박수 버퍼 (HRV 계산용)
    recent_heart_rates = deque(maxlen=20)
    
    while system_state['is_running']:
        try:
            # 1️⃣ 감정 인식
            emotion, confidence = emotion_recognizer.detect_emotion()
            
            # 2️⃣ 생체신호 수집
            biometric_data = biometric_controller.read_biometric_data()
            
            if emotion and biometric_data:
                # 3️⃣ 분석
                analysis = analyzer.analyze(emotion, confidence, biometric_data)
                
                # 4️⃣ 히스토리 업데이트
                system_state['history']['emotions'].append(emotion)
                system_state['history']['heart_rates'].append(biometric_data['heart_rate'])
                system_state['history']['stress_levels'].append(analysis['stress_level'])
                system_state['history']['wakuwaku_levels'].append(analysis['wakuwaku_level'])
                
                # 5️⃣ 상태 업데이트
                system_state['current_emotion'] = emotion
                system_state['emotion_confidence'] = confidence
                system_state['biometric_data'] = biometric_data
                system_state['analysis'] = analysis
                
                # 6️⃣ 피드백 생성 및 전송
                feedback = feedback_engine.generate_feedback(emotion, analysis, biometric_data)
                system_state['feedback'] = feedback
                biometric_controller.send_feedback(feedback['haptic'], feedback['temperature'])
                
                # 7️⃣ WebSocket으로 실시간 업데이트
                socketio.emit('update', {
                    'emotion': emotion,
                    'confidence': f"{confidence*100:.1f}",
                    'biometric': biometric_data,
                    'analysis': analysis,
                    'feedback': feedback,
                    'timestamp': datetime.now().isoformat()
                }, broadcast=True)
            
            time.sleep(CONFIG['update_interval'])
        
        except Exception as e:
            print(f"❌ 모니터링 루프 에러: {e}")
            time.sleep(1)

# ==================== 메인 ====================

if __name__ == '__main__':
    print("""
    ╔════════════════════════════════════════════════════╗
    ║        홍와우의 와쿠와쿠                            ║
    ║    내일 학교 갈 생각에 와쿠와쿠해!                  ║
    ║                                                   ║
    ║    감정 + 생체신호 적응형 웰니스 시스템            ║
    ╚════════════════════════════════════════════════════╝
    """)
    
    socketio.run(app, host='0.0.0.0', port=5050, debug=True)