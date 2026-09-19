# Python backend

The backend is now the operational core of SIH26187.

## Main stack

- FastAPI: web API and frontend hosting
- OpenCV: USB/RTSP/IP camera capture, image processing, MJPEG streaming and evidence capture
- Ultralytics YOLO (recommended): person + vehicle detection/classification
- OpenCV centroid tracking: stable local track IDs
- SQLite: cameras, alerts, incidents, health, detections and global-track observations
- pytesseract/Tesseract (optional): ANPR OCR prototype

## Important files

- `app.py` — FastAPI routes
- `camera_manager.py` — owns camera workers
- `camera_worker.py` — capture + AI + rules + evidence pipeline
- `ai/detector.py` — YOLO / OpenCV fallback + face + optional ANPR
- `ai/tracker.py` — local object tracking
- `ai/rules.py` — virtual border, restricted zone, loitering, stop, crowd/group and night rules
- `services/global_tracking.py` — conservative cross-camera correlation
- `database.py` — SQLite persistence
- `auth.py` — signed server sessions and role/scope authorization

The backend never seeds operational alerts/incidents/detections.

The first local run creates four demonstration officer accounts in SQLite for UI testing. Their passwords are hashed with PBKDF2 and are never sent to or stored in browser code. See the root README for the local credentials and deployment configuration.
