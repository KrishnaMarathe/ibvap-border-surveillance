# SIH26187 — Python Smart Border Surveillance

This is the Python conversion of the SIH26187 surveillance project.

The web interface remains HTML/CSS/JavaScript because it runs in a browser, but the **operational surveillance logic is now Python**:

`Camera -> Python/OpenCV -> AI detector -> tracking -> security rules -> alert + snapshot/video -> incident -> SQLite -> dashboard`

## Project structure

```text
SIH26187_Step28_Python/
├── frontend/                  # Browser UI only
│   ├── index.html
│   ├── dashboard.html
│   ├── live-cameras.html
│   ├── camera-setup.html
│   ├── alerts.html
│   ├── incidents.html
│   ├── border-map.html
│   ├── multi-camera.html
│   ├── reports.html
│   ├── system-health.html
│   ├── css/
│   └── js/                    # UI/API calls; AI inference is no longer here
├── backend/                   # Python application
│   ├── app.py                 # FastAPI application
│   ├── server.py              # launcher
│   ├── config.py
│   ├── database.py
│   ├── camera_manager.py
│   ├── camera_worker.py
│   ├── ai/
│   │   ├── detector.py
│   │   ├── tracker.py
│   │   └── rules.py
│   ├── services/
│   │   └── global_tracking.py
│   └── storage/
│       ├── evidence/
│       └── clips/
├── database/
│   ├── schema.sql
│   └── sih26187.db            # generated automatically; empty initially
├── install_windows.bat
├── install_base_windows.bat
├── run_windows.bat
└── run_linux.sh
```

## Windows — recommended full setup

1. Install **Python 3.10+**.
2. Extract the ZIP.
3. Open the project folder.
4. Run `install_windows.bat` once.
5. Run `run_windows.bat`.
6. Open `http://127.0.0.1:8000`.

You can also run manually:

```bash
python -m pip install -r backend/requirements.txt
python -m backend.server
```

## Sign in and access control

The browser no longer contains account passwords. Sign-in is verified by the Python backend and creates a signed server session. Every operational API, live stream, report export, alert, incident, and evidence file is restricted to the signed-in officer's assigned area.

For the local demonstration database, these accounts are created once when the backend first starts:

| Officer ID | Password | Role |
|---|---|---|
| `FHQ001` | `FHQ@123` | Force Headquarters |
| `FRONTIER001` | `FTR@123` | Frontier Headquarters |
| `STATE001` | `STATE@123` | State Command Centre |
| `BOP001` | `BOP@123` | BOP / Field Unit |

Before deployment, set a strong `SIH_SESSION_SECRET` using the provided [.env.example](</C:/Users/Sahera%20Shaikh/OneDrive/Documents/SIH26187_Step28_Python/.env.example>) values and replace the local demo accounts through your administrator provisioning process.

## AI modes

### Full YOLO mode

When `ultralytics` is installed, the backend loads `yolov8n.pt` by default and supports person + vehicle detection/classification. Ultralytics may download the model the first time. To use an already downloaded model:

```text
SIH_YOLO_MODEL=C:\models\yolov8n.pt
```

### Offline/base fallback

If Ultralytics/model loading is unavailable, the project falls back to OpenCV HOG **person detection** so the Python pipeline can still run. Vehicle classification requires the YOLO mode.

## Camera sources

In Camera Setup:

- Local USB/webcam: Source Type `Browser / USB`, source `0` (use `1`, `2`, etc. for another local device)
- RTSP: `rtsp://...`
- IP/MJPEG: `http://...`

Unlike the old browser prototype, Python/OpenCV opens the camera on the machine where the backend is running.

## Implemented Python pipeline

- Human detection + stable tracking
- Vehicle detection/classification in YOLO mode
- Face detection
- Optional ANPR OCR prototype
- Person/vehicle counters and presence time
- Virtual border line + direction-aware crossing
- Restricted-zone intrusion
- Loitering detection
- Unusual vehicle stop detection
- Night person/vehicle movement rule
- Crowd detection
- Group intrusion detection
- False-alert reduction through stable tracking/cooldowns
- Camera health: offline, frame-read failure, freeze, obstruction/dark frame, blur, AI error
- Real-time alerts
- Automatic snapshot evidence
- Short Python event video clip for suspicious incidents
- Incident creation and investigation notes/status
- SQLite persistence
- Multi-camera Global Track IDs; exact ANPR plate matching plus conservative appearance-prototype correlation
- Live Border Map reads real Python database incidents/camera coordinates
- Reports/System Health read Python APIs

## Evidence

Snapshots are written under `backend/storage/evidence/` and suspicious event clips under `backend/storage/clips/`. Alert and incident records store references to those files.

## ANPR

Set environment variable `SIH_ENABLE_ANPR=1` and install the Tesseract OCR desktop executable. The ANPR implementation is intentionally conservative and does not invent a plate when OCR is uncertain.

For reliable moving-vehicle plates, place a YOLO model trained specifically for licence plates at `models/license_plate_detector.pt`, or set `SIH_PLATE_MODEL` to its full path. The backend automatically detects the plate inside each tracked vehicle, gathers multiple sharp crops, and only accepts repeat OCR readings. Without this model, it uses a lower-accuracy OpenCV fallback.

## API

FastAPI exposes interactive API documentation at:

`http://127.0.0.1:8000/docs`

Useful endpoints include:

- `GET /api/cameras`
- `POST /api/cameras`
- `POST /api/cameras/{camera_id}/start`
- `GET /api/cameras/{camera_id}/stream`
- `GET /api/cameras/{camera_id}/status`
- `PUT /api/cameras/{camera_id}/rules`
- `GET /api/alerts`
- `GET /api/incidents`
- `GET /api/system-health`
- `GET /api/tracks`
- `GET /api/analytics/summary`

## Deployment note

This is an SIH prototype architecture, not a hardened operational border-security product. Before real deployment, add authenticated server-side sessions/RBAC, encrypted camera credentials, TLS, audited user management, production Re-ID/ANPR models, model validation, signed evidence retention and a production database/message queue.

No dummy operational camera, alert, incident, detection or track records are inserted.
