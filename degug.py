import cv2
from ultralytics import YOLO
import time
import numpy as np
import os


print("=" * 60)
print("YOLO11 실시간 감정 인식 - Classification 버전")
print("=" * 60)


# 모델 파일명 확인
pt_files = [f for f in os.listdir('.') if f.endswith('.pt')]


if not pt_files:
    print("❌ .pt 파일이 없습니다!")
    exit()


model_name = pt_files[0]
print(f"📦 모델 로드 중: {model_name}")


try:
    model = YOLO(model_name)
    print(f"✅ 모델 로드 성공!")
except Exception as e:
    print(f"❌ 모델 로드 실패: {e}")
    exit()


# 모델의 실제 클래스 정보 가져오기
print("\n" + "=" * 60)
print("모델의 클래스 정보:")
print("=" * 60)

model_names = model.names
print(f"모델 클래스: {model_names}\n")


# 기본 감정 색상
default_colors = {
    "angry": (0, 0, 255),      # 빨강
    "disgust": (0, 165, 255),  # 주황
    "fear": (128, 0, 128),     # 보라
    "fearful": (128, 0, 128),  # 보라 (fearful 변형)
    "happy": (0, 255, 255),    # 노랑
    "sad": (255, 0, 0),        # 파랑
    "surprise": (255, 165, 0), # 하늘색
    "neutral": (200, 200, 200) # 회색
}

# 감정 색상 매핑
emotion_colors = {}
for idx, name in model_names.items():
    clean_name = name.strip().lower()
    # 정확한 매칭 먼저 시도
    if clean_name in default_colors:
        color = default_colors[clean_name]
    else:
        # 부분 매칭
        matched_color = (200, 200, 200)  # 기본값
        for key in default_colors.keys():
            if key in clean_name:
                matched_color = default_colors[key]
                break
        color = matched_color
    
    emotion_colors[clean_name] = color
    print(f"✅ {idx}: {name} → BGR색상 {color}")


print("=" * 60)


print("\n웹캠 초기화 중...")

cap = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
cap.set(cv2.CAP_PROP_FPS, 30)


if not cap.isOpened():
    print("❌ 웹캠을 열 수 없습니다")
    exit()


print("✅ 웹캠 준비 완료!")
print("'q' 키를 눌러 종료하세요")
print("-" * 60)


fps = 0
frame_count = 0
start_time = time.time()
last_print_time = start_time
detected_emotion = None
detected_confidence = 0
last_emotion_print_time = 0


try:
    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.5)
            continue
        
        frame = np.array(frame, copy=True)
        
        # 추론 (Classification)
        results = model(frame, device="mps", verbose=False)
        
        if results is None or len(results) == 0:
            continue
        
        result = results[0]
        
        # ✅ Classification 결과 처리
        if hasattr(result, 'probs') and result.probs is not None:
            # 상위 클래스들의 확률 가져오기
            probs = result.probs
            top_class_id = probs.top1
            top_class_name = model.names[top_class_id].strip().lower()
            top_confidence = float(probs.top1conf)
            
            detected_emotion = top_class_name
            detected_confidence = top_confidence
        else:
            detected_emotion = None
            detected_confidence = 0
        
        # 감정 출력 (1초마다 한 번)
        if detected_emotion is not None:
            current_time = time.time()
            if current_time - last_emotion_print_time >= 1.0:
                confidence_percent = detected_confidence * 100
                print(f"😊 {detected_emotion.upper()} ({confidence_percent:.1f}%)")
                last_emotion_print_time = current_time
        
        # FPS 계산
        frame_count += 1
        current_time = time.time()
        if current_time - last_print_time >= 1.0:
            elapsed = current_time - start_time
            fps = frame_count / elapsed
            last_print_time = current_time
        
        # ===== 프레임을 복사해서 표시 =====
        display_frame = frame.copy()
        
        # ===== 오른쪽 상단에 감정 표시 =====
        if detected_emotion:
            confidence_percent = int(detected_confidence * 100)
            
            # 감정 색상 가져오기
            emotion_color = emotion_colors.get(detected_emotion, (200, 200, 200))
            
            # 텍스트와 크기 계산
            emotion_text = f"{detected_emotion.upper()}"
            percent_text = f"{confidence_percent}%"
            
            # ✅ 수정: FONT_HERSHEY_SIMPLEX 사용 (FONT_HERSHEY_BOLD는 없음)
            emotion_size = cv2.getTextSize(emotion_text, cv2.FONT_HERSHEY_SIMPLEX, 1.5, 3)[0]
            percent_size = cv2.getTextSize(percent_text, cv2.FONT_HERSHEY_SIMPLEX, 1.0, 2)[0]
            
            total_width = emotion_size[0] + percent_size[0] + 50
            total_height = max(emotion_size[1], percent_size[1]) + 25
            
            box_padding = 15
            x_end = display_frame.shape[1] - box_padding
            y_start = box_padding
            x_start = x_end - total_width - box_padding
            y_end = y_start + total_height + box_padding
            
            # ✅ 배경 박스 (감정에 맞는 색상)
            cv2.rectangle(
                display_frame,
                (x_start, y_start),
                (x_end, y_end),
                emotion_color,
                -1
            )
            
            # ✅ 테두리 (흰색)
            cv2.rectangle(
                display_frame,
                (x_start, y_start),
                (x_end, y_end),
                (255, 255, 255),
                3
            )
            
            # ✅ 감정 텍스트
            cv2.putText(
                display_frame,
                emotion_text,
                (x_start + 15, y_start + emotion_size[1] + 8),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.5,
                (255, 255, 255),
                3
            )
            
            # ✅ 백분율 텍스트
            cv2.putText(
                display_frame,
                percent_text,
                (x_start + emotion_size[0] + 25, y_start + percent_size[1] + 8),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.0,
                (255, 255, 255),
                2
            )
        
        # ===== 왼쪽 상단에 FPS 표시 =====
        cv2.putText(
            display_frame,
            f"FPS: {fps:.1f}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2
        )
        
        cv2.putText(
            display_frame,
            "Press 'q' to quit",
            (10, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )
        
        # 화면에 표시
        try:
            cv2.imshow("YOLO11 Emotion Detection - M2 MacBook Air", display_frame)
        except Exception as e:
            pass
        
        # 키 입력
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            print("\n'q' 키 감지 - 종료합니다")
            break


except KeyboardInterrupt:
    print("\n⚠️  사용자 중단 (Ctrl+C)")


finally:
    cap.release()
    cv2.destroyAllWindows()
    
    print("\n" + "=" * 60)
    print(f"✅ 종료 완료 - 평균 FPS: {fps:.2f}")
    print(f"📊 총 처리 프레임: {frame_count}개")
    print("=" * 60)