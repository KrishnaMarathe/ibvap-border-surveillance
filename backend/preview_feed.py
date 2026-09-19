"""Frame reader for the reusable prototype road-camera footage."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
import cv2

VIDEO_PATH = Path(__file__).resolve().parent / "assets" / "prototype-camera.mp4"
_caps: dict[str, cv2.VideoCapture] = {}

def _next_frame(camera_id: str):
    capture = _caps.get(camera_id)
    if capture is None or not capture.isOpened():
        capture = cv2.VideoCapture(str(VIDEO_PATH))
        _caps[camera_id] = capture
    ok, frame = capture.read()
    if not ok:
        capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ok, frame = capture.read()
    return frame if ok else None

def jpeg(camera_name: str, camera_id: str, frame_no: int) -> bytes:
    frame = _next_frame(camera_id)
    if frame is None:
        frame = cv2.cvtColor(cv2.UMat(360, 640, cv2.CV_8UC1).get(), cv2.COLOR_GRAY2BGR)
    height, width = frame.shape[:2]
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (width, 54), (3, 13, 24), -1)
    cv2.rectangle(overlay, (0, height - 30), (width, height), (3, 13, 24), -1)
    frame = cv2.addWeighted(overlay, 0.72, frame, 0.28, 0)
    cv2.putText(frame, f"{camera_name[:28]}  LIVE", (14, 23), cv2.FONT_HERSHEY_SIMPLEX, .52, (183, 241, 224), 2)
    cv2.putText(frame, f"{camera_id}  {datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}", (14, height - 10), cv2.FONT_HERSHEY_SIMPLEX, .38, (238, 247, 252), 1)
    ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    return encoded.tobytes() if ok else b""
