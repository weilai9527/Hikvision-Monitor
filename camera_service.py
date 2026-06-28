import os
import threading
import time
from dataclasses import dataclass, field
from typing import Generator

import cv2
from PIL import Image

from config import (
    DETECT_EVERY_N_FRAMES,
    ENABLE_YOLO,
    JPEG_QUALITY,
    RECONNECT_DELAY,
    STREAM_WIDTH,
    RTSP_TRANSPORT,
    YOLO_DEVICE,
    YOLO_MODEL_PATH,
    get_camera_ip,
    get_rtsp_url,
)

PERSON_CLASS_IDS = [0]
VEHICLE_CLASS_IDS = [1, 2, 3, 5, 7]


@dataclass
class CameraStatus:
    connected: bool = False
    detecting: bool = False
    detection_enabled: bool = False
    target: str = "person"
    count: int = 0
    width: int = 0
    height: int = 0
    elapsed_ms: int = 0
    frames: int = 0
    updated_at: float = field(default_factory=time.time)
    error: str = ""


_status = CameraStatus()
_status_lock = threading.Lock()
_yolo_model = None
_resolved_device = None


def get_status() -> dict:
    with _status_lock:
        data = _status.__dict__.copy()
    data["has_rtsp_url"] = bool(get_rtsp_url())
    data["camera_ip"] = get_camera_ip()
    data["yolo_available"] = ENABLE_YOLO
    data["updated_at"] = round(data["updated_at"], 3)
    return data


def _update_status(**kwargs) -> None:
    with _status_lock:
        for key, value in kwargs.items():
            setattr(_status, key, value)
        _status.updated_at = time.time()


def _resolve_device():
    global _resolved_device
    if _resolved_device is not None:
        return _resolved_device

    configured = (YOLO_DEVICE or "").strip().lower()
    if configured in {"", "auto"}:
        try:
            import torch
        except ImportError:
            _resolved_device = None
        else:
            _resolved_device = "0" if torch.cuda.is_available() else None
    elif configured in {"cpu", "none"}:
        _resolved_device = None
    else:
        _resolved_device = YOLO_DEVICE
    return _resolved_device


def _get_yolo_model():
    global _yolo_model
    if _yolo_model is None:
        if not YOLO_MODEL_PATH.exists():
            raise FileNotFoundError(f"YOLO model not found: {YOLO_MODEL_PATH}")
        from ultralytics import YOLO

        _yolo_model = YOLO(str(YOLO_MODEL_PATH))
    return _yolo_model


def _resize_frame(frame):
    if STREAM_WIDTH <= 0:
        return frame
    height, width = frame.shape[:2]
    if width <= STREAM_WIDTH:
        return frame
    scale = STREAM_WIDTH / width
    return cv2.resize(frame, (STREAM_WIDTH, max(1, int(height * scale))), interpolation=cv2.INTER_AREA)


def _detect_frame(frame, target: str) -> list[dict]:
    model = _get_yolo_model()
    class_ids = VEHICLE_CLASS_IDS if target == "vehicle" else PERSON_CLASS_IDS
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = Image.fromarray(rgb_frame)
    predict_kwargs = {
        "source": image,
        "classes": class_ids,
        "conf": 0.22,
        "iou": 0.50,
        "imgsz": 960,
        "max_det": 300,
        "verbose": False,
    }
    device = _resolve_device()
    if device:
        predict_kwargs["device"] = device

    results = model.predict(**predict_kwargs)
    boxes = []
    result = results[0]
    if result.boxes is None:
        return boxes

    for xyxy, confidence in zip(result.boxes.xyxy.cpu().tolist(), result.boxes.conf.cpu().tolist()):
        x1, y1, x2, y2 = [int(round(value)) for value in xyxy]
        if x2 <= x1 or y2 <= y1:
            continue
        if (x2 - x1) * (y2 - y1) < 35:
            continue
        boxes.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "conf": float(confidence)})
    return boxes


def _draw_boxes(frame, boxes: list[dict]):
    for index, box in enumerate(boxes, start=1):
        x1, y1, x2, y2 = (int(box["x1"]), int(box["y1"]), int(box["x2"]), int(box["y2"]))
        label = f"{index} {box.get('conf', 0):.2f}"
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 212, 106), 2)
        label_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 1)
        label_y = max(y1, label_size[1] + 8)
        cv2.rectangle(
            frame,
            (x1, label_y - label_size[1] - 8),
            (x1 + label_size[0] + 10, label_y + baseline - 4),
            (0, 166, 86),
            -1,
        )
        cv2.putText(frame, label, (x1 + 5, label_y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 1)
    return frame


def generate_stream(detect: bool = False, target: str = "person", camera_id: str = "") -> Generator[bytes, None, None]:
    rtsp_url = get_rtsp_url(camera_id or None)
    if not rtsp_url:
        _update_status(connected=False, error="RTSP_URL is not configured")
        return

    os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", f"rtsp_transport;{RTSP_TRANSPORT}|stimeout;5000000")
    target = "vehicle" if target == "vehicle" else "person"
    detect = bool(detect and ENABLE_YOLO)
    frame_index = 0
    last_boxes = []

    while True:
        rtsp_url = get_rtsp_url(camera_id or None)
        if not rtsp_url:
            _update_status(connected=False, error="RTSP_URL is not configured")
            return

        cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            _update_status(connected=False, detection_enabled=detect, target=target, error="Cannot open RTSP stream")
            time.sleep(RECONNECT_DELAY)
            continue

        _update_status(connected=True, detection_enabled=detect, target=target, error="")
        try:
            while True:
                ok, frame = cap.read()
                if not ok or frame is None:
                    _update_status(connected=False, error="RTSP frame read failed, reconnecting")
                    break

                frame = _resize_frame(frame)
                frame_index += 1
                height, width = frame.shape[:2]

                if detect and (frame_index == 1 or frame_index % max(1, DETECT_EVERY_N_FRAMES) == 0):
                    started_at = time.perf_counter()
                    _update_status(detecting=True)
                    try:
                        last_boxes = _detect_frame(frame, target)
                        elapsed_ms = round((time.perf_counter() - started_at) * 1000)
                        _update_status(
                            detecting=False,
                            count=len(last_boxes),
                            width=width,
                            height=height,
                            elapsed_ms=elapsed_ms,
                            frames=frame_index,
                            error="",
                        )
                    except Exception as exc:
                        last_boxes = []
                        _update_status(detecting=False, count=0, error=str(exc))

                if detect and last_boxes:
                    frame = _draw_boxes(frame, last_boxes)

                ok, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY])
                if not ok:
                    continue

                if not detect:
                    _update_status(
                        connected=True,
                        detection_enabled=False,
                        target=target,
                        width=width,
                        height=height,
                        frames=frame_index,
                        error="",
                    )

                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n"
        finally:
            cap.release()
            _update_status(connected=False)
            time.sleep(RECONNECT_DELAY)
