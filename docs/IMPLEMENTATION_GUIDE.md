# 🌈 홍와우의 와쿠와쿠 - 완전 구현 가이드
**내일 홍냥이와 함께 학교 갈 생각에 와쿠와쿠해!**

---

## 📋 프로젝트 구조

```
wakuwaku-system/
├── backend/
│   ├── app.py                  # Flask 백엔드 서버
│   ├── requirements.txt         # Python 의존성
│   └── model.pt               # YOLO 감정 인식 모델
├── frontend/
│   ├── index.html             # 웹 인터페이스
│   ├── style.css              # 스타일
│   └── script.js              # 실시간 업데이트
├── esp32/
│   └── esp32_firmware.py       # ESP32 펌웨어 (MicroPython)
├── hardware/
│   ├── wiring_diagram.md       # 배선도
│   └── sensor_specs.md         # 센서 사양
└── README.md
```

---

## ⚙️ 하드웨어 배선

### ESP32 핀 할당

```
ESP32 핀 맵:

I2C 통신 (심박수 + 체온):
├── Pin 21 (SDA) → 심박수 센서 (MAX30102) / 체온 센서 (MLX90614)
└── Pin 22 (SCL) → 심박수 센서 / 체온 센서

ADC 입력 (GSR + EMG):
├── Pin 34 (ADC1_CH6) → GSR 센서
├── Pin 35 (ADC1_CH7) → EMG 좌측 (팔뚝)
└── Pin 32 (ADC1_CH4) → EMG 우측 (팔뚝)

PWM 출력 (제어):
├── Pin 25 → 펠티어 소자 PWM
├── Pin 26 → 햅틱 모터 PWM
└── Pin 17 (TX) / Pin 16 (RX) → 시리얼 (PC와 통신)

전원:
├── 3.3V → 센서 전원 (모두)
├── GND → 공통 그라운드
└── 5V → 펠티어/햅틱 드라이버 전원
```

### 센서별 배선

**MAX30102 (심박수 센서)**
```
VCC → 3.3V
GND → GND
SDA → Pin 21
SCL → Pin 22
```

**MLX90614 (체온 센서)**
```
VCC → 3.3V
GND → GND
SDA → Pin 21
SCL → Pin 22
```

**GSR 센서**
```
VCC → 3.3V
GND → GND
OUT → Pin 34 (ADC)
```

**EMG 센서 (AD8232)**
```
VCC → 3.3V
GND → GND
OUT → Pin 35 / Pin 32 (ADC)
REF → GND
```

**펠티어 드라이버**
```
IN → Pin 25 (PWM)
VCC → 5V
GND → GND
OUT1/OUT2 → 펠티어 소자
```

**햅틱 모터**
```
IN → Pin 26 (PWM)
VCC → 5V
GND → GND
```

---

## 🚀 설치 및 실행

### 1단계: 백엔드 설정

```bash
# 폴더 생성
mkdir wakuwaku-system
cd wakuwaku-system

# 필요한 라이브러리 설치
pip install flask flask-socketio python-socketio python-engineio
pip install opencv-python ultralytics numpy
pip install pyserial

# 모델 파일 준비
# model.pt를 backend/ 폴더에 배치
```

### 2단계: ESP32 펌웨어 업로드

```bash
# MicroPython 펌웨어 설치 (최초 1회)
# https://micropython.org/download/esp32/ 에서 다운로드

# esptool.py 설치
pip install esptool

# 펌웨어 플래싱
esptool.py --chip esp32 --port /dev/tty.usbserial-XXXX erase_flash
esptool.py --chip esp32 --port /dev/tty.usbserial-XXXX write_flash 0x0 esp32-*.bin

# esp32_firmware.py를 ESP32로 업로드
# Thonny IDE 또는 ampy 사용
ampy --port /dev/tty.usbserial-XXXX put esp32_firmware.py main.py
```

### 3단계: 백엔드 서버 실행

```bash
# 서버 포트: 5000
python app.py
```

### 4단계: 웹 브라우저 접속

```
http://localhost:5000
```

---

## 🎯 핵심 기능: 심박수 동기화 햅틱

### 어떻게 작동하는가?

```python
# 1. 심박수 측정 (BPM)
heart_rate = 75  # 분당 75박자

# 2. 스트레스 레벨 계산
stress_level = calculate_stress(heart_rate, gsr, emg)

# 3. 목표 심박수 결정
if stress_level > 70:
    target_bpm = 60  # 진정 유도 (60박자)
else:
    target_bpm = 70  # 정상 유지

# 4. 햅틱 패턴 생성
haptic_interval = 60000 / target_bpm  # ms 단위 간격
pattern = {
    'intensity': 50,
    'pattern': 'calming_pulse',
    'sync': {
        'to_heartbeat': True,
        'target_bpm': target_bpm
    }
}

# 5. ESP32로 전송
send_feedback_to_esp32(pattern)

# 6. ESP32에서 적용
# 햅틱 모터가 목표 심박수 리듬으로 진동
for beat in range(num_beats):
    haptic.pulse(intensity, pulse_duration)
    time.sleep(haptic_interval - pulse_duration)
```

### 햅틱 패턴 종류

| 패턴 | 용도 | 심박수 | 특징 |
|------|------|--------|------|
| **calming_pulse** | 고스트레스 진정 | 55-60 BPM | 느리고 깊은 리듬 |
| **relaxing_wave** | 중간 스트레스 이완 | 60-70 BPM | 완만한 증감 |
| **cheerful_pulse** | 행복 상태 강화 | 85-95 BPM | 빠르고 명확한 박자 |
| **soothing_pulse** | 슬픔 위로 | 50-60 BPM | 부드럽고 따뜻한 리듬 |
| **grounding_pulse** | 불안 안정화 | 65-70 BPM | 안정적인 중간 리듬 |

---

## 📊 실시간 데이터 흐름

```
카메라 (감정 인식)
    ↓
ESP32 (생체신호 수집)
    ├─ 심박수 (BPM)
    ├─ GSR (스트레스 0-4095)
    ├─ 체온 (°C)
    └─ EMG (근육 긴장)
    ↓
Flask 백엔드 (분석)
    ├─ HRV 계산
    ├─ 스트레스 레벨 (0-100)
    ├─ 웰니스 점수 (0-100)
    ├─ 와쿠와쿠 지수 (0-100)
    └─ 최적 피드백 결정
    ↓
WebSocket (실시간 전송)
    ├─ 프론트엔드 (시각화)
    └─ ESP32 (햅틱 + 온도)
```

---

## 🔧 트러블슈팅

### Q: 센서가 인식이 안 돼요
```bash
# I2C 센서 확인
from machine import I2C, Pin
i2c = I2C(scl=Pin(22), sda=Pin(21))
print(i2c.scan())  # [87, 90] 정도가 출력되면 정상
```

### Q: 햅틱이 반응 안 해요
- PWM 핀 확인 (Pin 25, 26)
- 드라이버 전원 확인 (5V)
- 신호 강도 확인 (0-1023 범위)

### Q: 실시간 업데이트가 안 돼요
- WebSocket 연결 확인: 브라우저 콘솔에서 `socket.connected` 확인
- Flask-SocketIO 설치 확인: `pip list | grep socketio`

---

## 💡 커스터마이징

### 1. 감정별 피드백 수정

**app.py의 FeedbackEngine 클래스에서 수정:**

```python
def _generate_haptic_pattern(self, emotion, stress, emg_tension):
    if emotion == 'happy':
        return {
            'intensity': 75,  # 원래 60 → 75로 증가
            'pattern': 'cheerful_pulse',
            'sync': {
                'to_heartbeat': True,
                'target_bpm': 95  # 원래 90 → 95로 변경
            }
        }
```

### 2. 와쿠와쿠 지수 가중치 조정

**app.py의 BiometricAnalyzer 클래스에서 수정:**

```python
def calculate_wakuwaku_level(self, emotion, confidence, wellness_score):
    emotion_wakuwaku = {
        'happy': 80,  # 기본값
        # 원하는 대로 조정
    }
```

### 3. 스트레스 임계값 변경

**app.py에서 수정:**

```python
if stress_level > 60:  # 원래 70 → 60으로 낮춤
    # 고스트레스 처리
```

---

## 📱 모바일 접근 (선택사항)

### 같은 네트워크에서 접근

```bash
# 로컬 IP 확인 (macOS)
ifconfig | grep inet

# 예시: 192.168.1.100
# 모바일에서: http://192.168.1.100:5000
```

### 인터넷으로 공개 (ngrok 사용)

```bash
pip install ngrok
# app.py 실행 후

# 다른 터미널에서:
ngrok http 5000

# 출력된 URL로 접근 가능
```

---

## 📈 성능 최적화

| 항목 | 최적화 | 효과 |
|------|--------|------|
| 업데이트 주기 | 500ms → 250ms | 반응성 2배 증가 |
| 데이터 버퍼 | 60초 → 300초 | 장시간 추이 분석 |
| EMG 샘플링 | 10 → 20 | 노이즈 감소 |
| HRV 윈도우 | 10 → 30 | 정확도 개선 |

---

## 🎓 학습 자료

- **YOLO 감정 인식**: https://docs.ultralytics.com/tasks/classify/
- **Flask-SocketIO**: https://flask-socketio.readthedocs.io/
- **ESP32 MicroPython**: https://micropython.org/documentation/
- **MAX30102 심박수**: https://datasheets.com/parts/MAX30102
- **MLX90614 온도**: https://datasheets.com/parts/MLX90614

---

## 🎉 완성!

축하합니다! 이제 당신은 **개인 맞춤형 감정-반응 웰니스 시스템**을 완성했습니다!

내일 홍냥이와 함께 학교 갈 생각에 **와쿠와쿠해**! 🌟

---

**제작**: 홍와우  
**시스템명**: 홍와우의 와쿠와쿠  
**슬로건**: 내일 홍냥이와 함께 학교 갈 생각에 와쿠와쿠해!