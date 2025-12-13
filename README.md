# 🎉 홍와우의 와쿠와쿠 (Hongwow's WakuWaku)

> **내일 학교 갈 생각에 와쿠와쿠해!**  
> *Tomorrow's school day makes me wakuwaku!*

실시간 **얼굴 감정 인식(YOLO)** 결과로 웹 UI를 업데이트하고, (선택) **ESP32 로봇**을 제어하는 프로젝트입니다.

현재 이 저장소는 **생체신호(심박/체온/GSR/EMG) 기능을 제거**하고, **감정 인식 기반 제어**만 남긴 버전입니다.

![Architecture](wakuwaku_architecture.png)

---

## ✨ 주요 기능

### 1. 🎭 감정 인식 (YOLO)
- **YOLOv11 분류 모델** 기반 실시간 얼굴 감정 인식
- 지원 감정: `happy`, `sad`, `angry`, `fearful`, `neutral`
- Apple Silicon (MPS) 가속 지원
- 실시간 FPS/지연시간 표시 (UI / model / end-to-end)

### 2. � 카메라 프리뷰 (MJPEG)
- macOS에서 브라우저 `getUserMedia`와 OpenCV 동시 사용 시 충돌/검은 화면이 자주 발생해서,
  **백엔드가 카메라를 한 번만 열고(Mono Capture)** 프레임을 **MJPEG 스트림**으로 제공합니다.
- 프론트는 `<img>`로 MJPEG를 받아서 항상 프리뷰가 보이도록 구성되어 있습니다.

### 3. � 차트 스무딩 + 로봇 동작 정합
- 서버는 프레임 단위 추론을 **슬라이딩 윈도우로 스무딩(aggregation)** 합니다.
- 프론트 차트는 **1초에 1번(1Hz)** 대표 감정을 계산해서 부드럽게 표시합니다.
- (선택) 로봇 제어도 **스무딩된 감정 신호**를 기준으로 동작하도록 맞춰져 있습니다.
### 4. 🖥️ 실시간 웹 대시보드
- 웹캠 영상 + 감정 오버레이
- Chart.js 기반 시계열 차트
- WebSocket 실시간 통신

---

## 📁 프로젝트 구조

```
yolo/
├── backend/
│   ├── app.py              # Flask 메인 서버 (감정 인식 + MJPEG + 로봇 제어)
│   ├── smoke_test_emotion.py# 카메라/모델 간단 점검 스크립트
│   ├── emotion_test.py     # (보조) 감정 인식 테스트
│   └── chart_script.py     # (보조) 차트 생성 스크립트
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
- (선택) ESP32 로봇 (시리얼 연결)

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
./.venv/bin/python backend/app.py
```

### 5. 브라우저 접속
```
http://127.0.0.1:5050
```

### (선택) 로컬에서 카메라/모델만 빠르게 점검
```bash
./.venv/bin/python backend/smoke_test_emotion.py
```

---

## 🤖 로봇 프로토콜 (ESP32)

ESP32 펌웨어(`firmware/WAKUWAKU.ino`)는 시리얼(115200 baud)로 아래 텍스트 커맨드(개행 `\n` 포함)를 받으면 동작합니다.

| 커맨드 | 동작 |
|---|---|
| `HAPPY` | 기쁨 (빠른 호흡, 꼬리 흔듦, 온열) |
| `SAD` | 슬픔 (느린 호흡, 온열) |
| `ANGRY` | 분노 (빠른 팽창, 냉각) |
| `SURPRISED` | 놀람 (급격한 반응) |
| `NEUTRAL` | 평온 (기본 상태) |
| `STOP` | 모든 동작 정지 |

---

## 🔧 설정

`backend/app.py`의 `CONFIG` 섹션에서 설정을 변경할 수 있습니다:

```python
CONFIG = {
    'esp32_port': '/dev/tty.usbserial-1130',  # ESP32 시리얼 포트
    'esp32_baud': 115200,
    'model_path': '../feryolo-11x-64.pt',      # YOLO 모델 경로
    'camera_device': 1,                        # 카메라 인덱스 (0/1/2...)
    'camera_flip_horizontal': True,            # 좌우 반전(거울모드)
    'emit_interval': 0.15,                     # UI 전송 주기(초)
    'min_infer_interval': 0.0,                 # 추론 최소 간격(0=최대 성능)
    'aggregation_window': 24,                  # 서버 스무딩(프레임)
}
```

#### MJPEG 스트림 튜닝(환경변수)
MJPEG 프리뷰 품질/대역폭을 조절하고 싶으면 아래 환경변수를 사용할 수 있습니다.

- `WAKUWAKU_STREAM_FPS` (기본값: 서버 기본)
- `WAKUWAKU_STREAM_JPEG_QUALITY` (예: 60~90)
- `WAKUWAKU_STREAM_MAX_WIDTH` (예: 640)

예시:

```bash
WAKUWAKU_STREAM_FPS=20 WAKUWAKU_STREAM_JPEG_QUALITY=75 ./.venv/bin/python backend/app.py
```

#### (선택) 디버그
- `WAKUWAKU_DEBUG_EMOTION=1`: 프레임 상태/시그니처 로그 출력
- `WAKUWAKU_DEBUG_SAVE_FRAME=1`: `backend/debug_frame.jpg` 저장(1회)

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
| **센서** | (현재 버전에서는 사용하지 않음) |

---

## 🧯 트러블슈팅

### 1) 브라우저는 뜨는데 프리뷰가 검은 화면이에요
- macOS에서 카메라 권한이 막혀있을 수 있습니다. 시스템 설정에서 사용 중인 터미널/파이썬에 카메라 권한을 허용해 주세요.
- `backend/app.py`의 `camera_device`를 `0` 또는 `1`로 바꿔 테스트해 보세요.

### 2) 5050 포트가 이미 사용 중이라고 나와요
- 다른 프로세스가 5050을 사용 중일 수 있습니다. 해당 프로세스를 종료하고 다시 실행하세요.

### 3) LibreSSL / urllib3 경고가 떠요
```
NotOpenSSLWarning: urllib3 v2 only supports OpenSSL...
```
이건 **경고(warning)** 로, 보통 로컬 실행에는 치명적이지 않습니다.

### 4) ESP32가 없어도 실행되나요?
네. **UI + 감정 인식은 단독으로 동작**합니다. ESP32는 연결되면 감정 신호를 받아 로봇이 반응합니다.

### 5) USB 포트가 바뀌었어요 (자동 연결)
서버는 설정된 포트(`CONFIG['esp32_port']`) 연결에 실패하면, 자동으로 `/dev/tty.usbserial*` 또는 `/dev/tty.usbmodem*` 포트를 찾아 연결을 시도합니다.
따라서 USB를 다른 곳에 꽂아도 대부분 **자동으로 인식**됩니다.

---

## 💡 꿀팁: 인식률 높이기 (macOS)

MacBook 기본 카메라는 **'인물 사진 모드(Portrait Mode)'**를 지원합니다. 배경을 흐리게 처리하면 복잡한 배경 노이즈가 줄어들어 **얼굴 인식 정확도**가 올라갈 수 있습니다.

1. 서버를 실행하고 카메라가 켜진 상태에서,
2. macOS 상단 메뉴바의 **제어 센터(Control Center)** 아이콘을 클릭합니다.
3. **비디오 효과(Video Effects)**를 클릭하고 **인물 사진(Portrait)**을 켭니다.
4. 이제 배경이 흐려진 상태로 인식이 진행됩니다.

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
