"""Quick smoke test for camera + YOLO model output shape.
Run:
  ../.venv/bin/python backend/smoke_test_emotion.py
"""

import os
import time
import cv2
from ultralytics import YOLO

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "../feryolo-11x-64.pt")


def main():
    print("MODEL_PATH:", MODEL_PATH)
    model = YOLO(MODEL_PATH)
    print("model.task:", getattr(model, "task", None))
    print("names count:", len(getattr(model, "names", {})))

    # Prefer the project's default camera index first (mac often uses 1)
    # and fall back only if it fails.
    for idx in [1, 0, 2]:
        cap = cv2.VideoCapture(idx)
        if not cap.isOpened():
            cap = cv2.VideoCapture(idx, cv2.CAP_AVFOUNDATION)
        print(f"camera {idx} opened:", cap.isOpened())
        if cap.isOpened():
            ret, frame = cap.read()
            print("frame read:", ret, "shape:", (None if frame is None else frame.shape))
            if ret:
                t0 = time.time()
                results = model(frame, device="mps", verbose=False)
                dt = time.time() - t0
                print("inference dt:", dt)
                r0 = results[0]
                print("has probs:", hasattr(r0, "probs"), "probs is None:", getattr(r0, "probs", None) is None)
                print("has boxes:", hasattr(r0, "boxes"), "boxes len:", (len(r0.boxes) if getattr(r0, "boxes", None) is not None else None))

                if getattr(r0, "probs", None) is not None:
                    print("top1:", r0.probs.top1, "top1conf:", float(r0.probs.top1conf))
                    print("top1 name:", model.names[int(r0.probs.top1)].lower())

                if getattr(r0, "boxes", None) is not None and len(r0.boxes) > 0:
                    b = r0.boxes[0]
                    cls_id = int(b.cls[0])
                    conf = float(b.conf[0])
                    print("box0 cls/conf:", cls_id, conf, "name:", model.names.get(cls_id, cls_id))

            cap.release()
            break
        cap.release()


if __name__ == "__main__":
    main()
