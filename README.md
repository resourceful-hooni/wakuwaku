# 🎉 홍와우의 와쿠와쿠 (Hongwow's WakuWaku)

> **내일 학교 갈 생각에 와쿠와쿠해!**  
> *Tomorrow's school day makes me wakuwaku!*

실시간 **감정 인식** + **생체신호 분석**을 결합한 적응형 웰니스 시스템입니다.  
YOLO 기반 얼굴 감정 인식과 ESP32 기반 생체신호(심박수, GSR, 체온, EMG) 수집을 통해  
사용자의 상태를 분석하고, 햅틱/온도 피드백을 제공합니다.

![Architecture](wakuwaku_architecture.png)

---

## ✨ 주요 기능

### 1. 🎭 감정 인식 (YOLO)
- **YOLOv11 분류 모델** 기반 실시간 얼굴 감정 인식
- 지원 감정: `happy`, `sad`, `angry`, `fearful`, `neutral`
- Apple Silicon (MPS) 가속 지원
- 실시간 FPS 표시

### 2. 💓 생체신호 수집 (ESP32)
| 센서 | 측정 항목 | 용도 |
|------|-----------|------|
| MAX30102 | 심박수 (bpm), SpO2 | HRV 분석, 스트레스 지표 |
| GSR 센서 | 피부 전도도 (μS) | 스트레스/각성 수준 |
| MLX90614 | 체온 (°C) | 펠티어 효과 모니터링 |
| EMG 센서 | 근전도 (좌/우) | 근육 긴장도 분석 |

### 3. 📊 종합 분석
- **스트레스 레벨** (0-100): 심박수, HRV, GSR, EMG 기반
- **웰니스 점수** (0-100): 감정 + 스트레스 통합
- **와쿠와쿠 지수** (0-100): 설렘/기대감 수치화
- 감정 안정성 판정 및 맞춤형 추천사항

### 4. 🎮 적응형 피드백
| 상태 | 햅틱 피드백 | 온도 피드백 |
|------|-------------|-------------|
| 고스트레스 | 진정 리듬 (60bpm) | 냉각 |
| 행복 | 경쾌한 박자 (90bpm) | 가열 |
| 슬픔 | 부드러운 리듬 (55bpm) | 가열 |
| 불안 | 안정화 리듬 (65bpm) | 가열 |
| 분노 | 진정 리듬 (60bpm) | 냉각 |

### 5. 🖥️ 실시간 웹 대시보드
- 웹캠 영상 + 감정 오버레이
- 생체신호 실시간 모니터링
- Chart.js 기반 시계열 차트
- WebSocket 실시간 통신

---

## 📁 프로젝트 구조

```
yolo/
├── backend/
│   ├── app.py              # Flask 메인 서버 (감정인식 + 분석 엔진)
│   ├── esp32_firmware.py   # ESP32 MicroPython 펌웨어
│   ├── emotion_test.py     # 감정 인식 테스트
│   └── chart_script.py     # 차트 생성 스크립트
├── frontend/
│   ├── index.html          # 메인 대시보드 UI
│   ├── style.css           # 스타일시트 (Apple 스타일)
│   ├── script.js           # 프론트엔드 로직 (WebSocket)
│   ├── assets/             # 이미지 리소스
│   └── fonts/              # 커스텀 폰트
├── docs/
│   ├── FINAL_SUMMARY.md    # 시스템 요약
│   └── IMPLEMENTATION_GUIDE.md  # 구현 가이드
├── feryolo-11x-64.pt       # YOLO 감정 인식 모델
└── wakuwaku_architecture.png  # 아키텍처 다이어그램
```

---

## 🚀 설치 및 실행

### 요구사항
- Python 3.9+
- macOS (Apple Silicon 권장) / Windows / Linux
- 웹캠
- (선택) ESP32 + 센서 모듈

### 1. 저장소 클론
```bash
git clone https://github.com/YOUR_USERNAME/wakuwaku.git
cd wakuwaku
```

### 2. 가상환경 생성 및 패키지 설치
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. 의존성 (requirements.txt)
```
flask
flask-socketio
ultralytics
opencv-python
numpy
pyserial
```

### 4. 서버 실행
```bash
cd /path/to/yolo
.venv/bin/python backend/app.py
```

### 5. 브라우저 접속
```
http://localhost:5050
```

---

## 🔧 설정

`backend/app.py`의 `CONFIG` 섹션에서 설정을 변경할 수 있습니다:

```python
CONFIG = {
    'esp32_port': '/dev/tty.usbserial-1420',  # ESP32 시리얼 포트
    'esp32_baud': 115200,
    'model_path': 'feryolo-11x-64.pt',        # YOLO 모델 경로
    'camera_device': 1,                        # 카메라 장치 (0 또는 1)
    'update_interval': 0.5,                    # 업데이트 주기 (초)
    'buffer_size': 60                          # 히스토리 버퍼 크기
}
```

---

## 🛠️ 기술 스택

| 영역 | 기술 |
|------|------|
| **Backend** | Flask, Flask-SocketIO, Python 3.9+ |
| **AI/ML** | YOLOv11 (Ultralytics), OpenCV |
| **Frontend** | HTML5, CSS3, JavaScript (ES6+) |
| **실시간 통신** | WebSocket (Socket.IO) |
| **차트** | Chart.js |
| **하드웨어** | ESP32, MicroPython |
| **센서** | MAX30102, MLX90614, GSR, EMG |

---

## 📸 스크린샷

### 메인 대시보드
- 좌측: 사이드바 (로고, 메뉴)
- 중앙: 웹캠 + 감정 인식 오버레이
- 하단: 생체신호, 분석 결과, 차트 패널

---

## 📄 라이선스

© 2025 Jihoon Kim | Dept. of Computer Engineering, Hongik University | All Rights Reserved

---

## 🙏 감사의 글

- [Ultralytics](https://ultralytics.com/) - YOLO 프레임워크
- [Flask-SocketIO](https://flask-socketio.readthedocs.io/) - 실시간 웹소켓
- [Chart.js](https://www.chartjs.org/) - 시각화 라이브러리

---

## 📞 문의

- **개발자**: 김지훈 (Jihoon Kim)
- **소속**: 홍익대학교 컴퓨터공학과
- **프로젝트**: 홍와우의 와쿠와쿠 (감정 + 생체신호 적응형 웰니스 시스템)
