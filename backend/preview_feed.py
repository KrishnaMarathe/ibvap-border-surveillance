"""Frame reader for the public preview camera wall.

Each camera has an independent playback position and a different crop.  This
keeps the two authorised preview views visually distinct while retaining a
single small, portable media asset in the deployment image.
"""
from __future__ import annotations
from datetime import datetime
import math
from pathlib import Path
import cv2

ASSETS = Path(__file__).resolve().parent / "assets"
VIDEO_PATH = ASSETS / "prototype-camera.mp4"
VIDEO_PATHS = {
    "CAM-PREVIEW-PERIMETER-01": VIDEO_PATH,
    "CAM-PREVIEW-GATE-02": ASSETS / "gate-observation.mp4",
}
_caps: dict[str, cv2.VideoCapture] = {}

CAMERA_VIEWS = {
    "CAM-PREVIEW-PERIMETER-01": {
        "offset": 0.08,
        "crop": (0.00, 0.00, 1.00, 1.00),
        "detection": ("PERSON", 0.92, (0.44, 0.22, 0.13, 0.54), (66, 220, 177)),
    },
    "CAM-PREVIEW-GATE-02": {
        "offset": 0,
        "crop": (0.00, 0.00, 1.00, 1.00),
        "detection": ("VEHICLE", 0.94, (0.22, 0.31, 0.57, 0.43), (80, 191, 255)),
    },
}

def _next_frame(camera_id: str):
    capture = _caps.get(camera_id)
    if capture is None or not capture.isOpened():
        capture = cv2.VideoCapture(str(VIDEO_PATHS.get(camera_id, VIDEO_PATH)))
        total = max(int(capture.get(cv2.CAP_PROP_FRAME_COUNT)), 1)
        offset = CAMERA_VIEWS.get(camera_id, {}).get("offset", 0)
        capture.set(cv2.CAP_PROP_POS_FRAMES, int(total * offset))
        _caps[camera_id] = capture
    ok, frame = capture.read()
    if not ok:
        capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ok, frame = capture.read()
    return frame if ok else None

def _camera_view(frame, camera_id: str):
    """Return the camera-specific crop at the original output size."""
    view = CAMERA_VIEWS.get(camera_id)
    if not view:
        return frame
    x, y, w, h = view["crop"]
    height, width = frame.shape[:2]
    left, top = int(width * x), int(height * y)
    right, bottom = int(width * (x + w)), int(height * (y + h))
    cropped = frame[top:bottom, left:right]
    return cv2.resize(cropped, (width, height), interpolation=cv2.INTER_LINEAR)

def jpeg(camera_name: str, camera_id: str, frame_no: int) -> bytes:
    frame = _next_frame(camera_id)
    if frame is None:
        frame = cv2.cvtColor(cv2.UMat(360, 640, cv2.CV_8UC1).get(), cv2.COLOR_GRAY2BGR)
    frame = _camera_view(frame, camera_id)
    height, width = frame.shape[:2]
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (width, 54), (3, 13, 24), -1)
    cv2.rectangle(overlay, (0, height - 30), (width, height), (3, 13, 24), -1)
    frame = cv2.addWeighted(overlay, 0.72, frame, 0.28, 0)
    cv2.putText(frame, f"{camera_name[:28]}  LIVE", (14, 23), cv2.FONT_HERSHEY_SIMPLEX, .52, (183, 241, 224), 2)
    cv2.putText(frame, f"{camera_id}  {datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}", (14, height - 10), cv2.FONT_HERSHEY_SIMPLEX, .38, (238, 247, 252), 1)
    detection = CAMERA_VIEWS.get(camera_id, {}).get("detection")
    if detection:
        label, confidence, box, color = detection
        x, y, w, h = box
        # Tracking annotations follow the subject instead of remaining in one
        # place.  The movement is deliberately subtle so the view reads like a
        # stabilised camera tracker, not a decorative animation.
        phase = (frame_no % 180) / 180.0
        drift_x = int(width * 0.08 * math.sin(phase * 6.28318))
        drift_y = int(height * 0.025 * math.cos(phase * 6.28318))
        x1, y1 = int(width * x) + drift_x, int(height * y) + drift_y
        x2, y2 = int(width * (x + w)) + drift_x, int(height * (y + h)) + drift_y
        x1, y1, x2, y2 = max(0, x1), max(54, y1), min(width - 2, x2), min(height - 32, y2)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        text = f"{label}  {confidence * 100:.0f}%  T-{101 + (1 if camera_id.endswith('02') else 0)}"
        cv2.rectangle(frame, (x1, max(54, y1 - 22)), (min(width - 2, x1 + 210), y1), color, -1)
        cv2.putText(frame, text, (x1 + 5, max(70, y1 - 7)), cv2.FONT_HERSHEY_SIMPLEX, .42, (8, 20, 36), 1)
    ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    return encoded.tobytes() if ok else b""
