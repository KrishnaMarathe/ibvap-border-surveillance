# SIH26187 — Step 20 False-Alert Reduction

This build continues the clean State → District and Frontier → BOP camera hierarchy and the Alert/Incident workflow from Step 13.

## Current surveillance flow
Camera → AI detection/tracking → security rule / behavioral analysis → Alert → Incident → Investigation → Resolution

## AI / video analytics now covered
- Human detection and stable tracking
- Vehicle detection and classification: car, truck, bus, motorcycle, bicycle
- Face detection overlay
- ANPR prototype for Indian number plates from confirmed vehicle crops
- Virtual border crossing detection
- Restricted-zone entry detection
- Suspicious loitering / prolonged restricted-zone presence
- Night-time movement detection for tracked persons/vehicles in low-light scenes
- Real-time alert generation
- Event logging and formal incident management with evidence snapshots when available

## Alert types
- Human Alert
- Vehicle Alert
- Border Crossing Alert
- Restricted Zone Alert
- Suspicious Activity Alert (loitering)
- Night Movement Alert

Border Crossing and Restricted Zone events create critical incidents. Loitering and Night Movement create high-severity incidents. Normal Human/Vehicle alerts can still be escalated manually.

## Real-data rule
No dummy operational data is inserted. ANPR does not invent a number plate when OCR fails. Face detection does not invent an identity.

## Important implementation boundary
The browser prototype can run AI on Browser/USB camera video. Existing RTSP/IP CCTV deployment should use a backend video ingest and inference service (for example OpenCV/GStreamer + AI models) and send normalized events to the same command-centre UI.

This step implements **face detection**, not biometric identity recognition. Facial recognition requires an authorized enrollment database, face embeddings, access controls and an explicit matching policy; it should be added as a controlled module rather than pretending a face identity was recognized.


## Step 15 - Automatic Alert Snapshots
- Every real Human, Vehicle, Border Crossing, Restricted Zone, Loitering, and Night Movement alert attempts to capture the current Browser/USB camera frame automatically.
- The snapshot is stored with the alert and displayed when the alert is expanded in Live Cameras and when opened in Alert Centre.
- Suspicious incidents reuse the same event snapshot as incident evidence.
- No image is fabricated when a frame cannot be captured; the UI shows Snapshot unavailable.
- To reduce browser storage pressure, snapshots are retained on the newest alerts and older alert records keep their text/event data without the image.

## Step 16 - Camera Tamper & System Health

Step 16 adds a real camera-health layer without seeded operational data.

### Browser / USB camera checks
- Camera disconnected / video track stopped
- Frozen video feed (frame time no longer advances)
- Possible lens obstruction / near-black uniform frame
- Persistent excessive blur / very low usable detail
- AI model processing failure
- Last frame and last health-check timestamps
- AI active / night / loading / error state

A health problem creates one alert on the transition into the fault state. It is not repeated every frame. If the fault clears, the System Health record returns to normal without producing a CLEAR alert.

### System Health page
The dashboard `System Health` button now opens `system-health.html`, showing only cameras authorized for the logged-in role. It shows configured, online, warning, offline and AI-active totals plus camera-level feed/AI status and active issues.

### Alert Centre
Technical alerts are available in Alert Centre filters:
- Camera Offline
- Frozen Feed
- Camera Obstruction
- Camera Blur
- AI Error

Technical camera-health alerts do not automatically create border-security incidents.

### Important prototype boundary
Browser/USB visual health checks run while the browser camera monitoring page is active. MJPEG connectivity can be checked in-browser, but RTSP/IP continuous tamper analysis and continuous background monitoring require the planned backend video/AI service. No fake health readings are inserted when that backend is absent.


## Step 17 - Direction-Aware Border Crossing + Alert Severity

Step 17 upgrades the virtual border from a simple line-crossing trigger into a direction-aware security rule.

### Border direction
- Every drawn border displays **Side A** and **Side B** on the live camera overlay.
- The operator can configure the intrusion direction as **A → B**, **B → A**, or **Both directions**.
- Every actual tracked crossing stores its direction in the alert and incident record.
- The configured intrusion direction receives the selected border severity; the reverse direction is still logged as a lower-priority reverse crossing.

### Severity
- Border intrusion: configurable **Critical / High / Medium**
- Reverse border crossing: Medium by default
- Restricted-zone entry: Critical
- Loitering / night movement: High
- Vehicle detection: Medium
- Human detection: Low
- Camera health faults retain their technical severity mapping

### Alert Centre
- Added severity badge to alert rows and details.
- Added severity filter: Critical / High / Medium / Low.
- Border alert titles include crossing direction.
- Alert snapshot, direction, severity, camera, BOP, track ID and time remain attached to the event.

### Incident Centre
- Incidents inherit the alert's actual severity instead of re-calculating it from event type.
- Border incidents retain the crossing direction and display it in case details.

The existing stable tracking/deadband/cooldown logic remains active so a tracked person or vehicle near the virtual line does not create an alert on every frame. No dummy crossings or seeded alerts are added.

## Step 18 - Automatic Event Video Evidence

Step 18 extends the automatic alert snapshot system with short video evidence for real Browser/USB camera security alerts.

### Browser prototype behavior
- Maintains a rolling independently-playable pre-event video segment while a Browser/USB camera is open.
- When a Human, Vehicle, Border Crossing, Restricted Zone, Loitering, or Night Movement alert is generated, the system saves the latest pre-event segment when available and records approximately 5 seconds after the event.
- Alert Centre displays BEFORE EVENT and AFTER EVENT video players.
- Incidents created from those alerts reuse the same video-evidence references.
- Video blobs are stored in IndexedDB rather than localStorage so alert metadata remains small and stable.
- The evidence store is capped; older video blobs may expire while the text alert/incident record remains.
- No fake/default video is generated. If MediaRecorder/IndexedDB is unavailable, the event remains valid with its snapshot and text evidence and the UI reports video unavailable.

### Important implementation boundary
A browser cannot reliably trim an arbitrary live MediaRecorder stream into an exact single 5-second-before + 5-second-after file without a media-processing backend. This prototype therefore preserves two independently playable evidence clips: the latest completed pre-event segment and a post-event segment. A production RTSP/IP backend should maintain an encoded ring buffer and mux an exact single event clip around the timestamp using FFmpeg/GStreamer or equivalent.

## Step 19 — Multi-Camera Tracking

A cross-camera correlation layer now assigns confirmed detections a Global Track ID and can associate the same person or vehicle when it later appears on another authorized camera. The matching layer combines time proximity, operational location, object type, vehicle class, ANPR plate when available, and a lightweight visual appearance signature. The new **Multi-Camera Tracking** dashboard page shows real movement trails and match confidence. Alerts and incidents retain the Global Track ID. No seeded tracking records are added.

For production CCTV deployment, replace the browser appearance signature with backend person/vehicle Re-ID embeddings and camera-topology/travel-time constraints. This browser build intentionally does not claim biometric identity recognition.


## Step 20 — False-Alert Reduction

Step 20 adds a verification layer before operational alerts are accepted. The goal is to reduce detector flicker, tiny/noisy proposals, virtual-line jitter and repeated alerts without inventing or seeding any activity.

### Detection verification
- Person proposals must meet a class-specific confidence threshold.
- Vehicle proposals use their own threshold so smaller motorcycle/bicycle detections are not treated exactly like people.
- Extremely tiny or geometrically unusable boxes are rejected before tracking.
- A detection must survive **4 near-consecutive AI hits** and persist for at least about **650 ms** before it becomes a confirmed track.
- Track confidence is smoothed across frames; alert details show the averaged AI confidence instead of a single-frame spike.
- Vehicle class is chosen by repeated class voting across the track rather than changing on every frame.

### Virtual border verification
- A wider line deadband/hysteresis region reduces left/right flipping while an object is close to the virtual border.
- A new side must be observed repeatedly before it is accepted.
- A minimum centre displacement is required across the line before a border crossing is generated.
- Per-track cooldown remains active after a genuine crossing.

### Restricted-zone verification
- A tracked object must remain inside the zone for about **1.2 seconds** before entry is confirmed.
- Leaving the zone must also remain stable for about **0.9 seconds** before the state resets.
- This prevents edge jitter from repeatedly generating zone-entry alerts.

### Duplicate alert protection
- Recent alerts are checked by camera, event type, Track ID / Global Track ID and number plate when available.
- The same confirmed event is not inserted repeatedly within the duplicate-event window.
- Existing camera-health transition deduplication remains active.

### UI behavior
The camera card stays intentionally simple. While filtered AI is running, the existing analytics status displays **AI ACTIVE · FILTERED** (or **AI ACTIVE · NIGHT · FILTERED**). No extra dashboard clutter or dummy counters are added.

### Important note
False-alert reduction trades some sensitivity for reliability. The browser prototype uses conservative default thresholds. In a real deployment, thresholds should be calibrated per camera using representative day/night footage, camera angle, object distance and environmental conditions. Production RTSP/IP analytics should apply the same verification concepts in the backend inference service.


## Step 21 — Loitering + Unusual Stop Detection

The existing per-camera restricted/monitored zone now supports two configurable behavior rules using real tracked detections only:

- **Loitering:** a confirmed PERSON remains inside the configured zone longer than the selected threshold (10/20/30/60 seconds). Generates `Loitering Alert · CAM-ID`, snapshot, event video evidence, and a HIGH-severity incident.
- **Unusual vehicle stop:** a confirmed VEHICLE remains nearly stationary inside the configured zone longer than the selected threshold (8/12/20/30 seconds). Small detector jitter is tolerated; meaningful movement resets the stop timer. Generates `Unusual Stop Alert · CAM-ID`, snapshot, event video evidence, and a HIGH-severity incident.
- Thresholds can be disabled independently with `Loiter Off` or `Stop Off`.
- Leaving the zone resets the behavior state, and existing duplicate/cooldown logic prevents repeated event spam.
- Loitering is evaluated only for people; unusual-stop logic is evaluated only for vehicles.
- No seeded behavior events or dummy operational data are added.


## Step 22 — Crowd / Group Intrusion Detection
- Crowd: configurable 3+/4+/5+/6+/8+ unique tracked people inside a restricted zone, continuously confirmed for 5 seconds.
- Group intrusion: 3 unique tracked people enter a restricted zone or cross the configured intrusion direction within 6 seconds.
- 12-second group event cooldown and 2-second crowd reset reduce duplicate alerts.
- Group alerts store participant track IDs, snapshot/video evidence, severity, camera/BOP details, and automatically create incidents.
- No dummy or seeded detections.


## Step 23 — Live Border Map
The Border Map now renders real incident pins from authorized incident records. Camera coordinates are configured explicitly in Camera Setup; no location is inferred or seeded. Active pins update automatically and open incident evidence/details.

## Step 24 — AI Live Feed Reliability Fix
The Browser/USB AI startup path now waits for a valid playing video frame, initializes TensorFlow.js explicitly, uses a CPU fallback when WebGL initialization is unavailable, serializes COCO-SSD inference across camera cards, and retries transient inference failures before declaring an AI fault. The generic one-error-and-stop behavior has been removed. Model/library loading, backend failures, frame-readiness failures, and repeated inference errors now produce separate operator messages. A fallback CDN loader is included for the TensorFlow.js and COCO-SSD JavaScript libraries. Internet access is still required for first-time remote AI library/model downloads in this browser prototype.

## Step 25 — Analytics & Reports
The Reports dashboard now reads the existing real camera, alert, incident, health and presence-metric stores. It provides period/BOP/camera/severity filters, operational summaries, event trends, threat mix, severity distribution, BOP activity, camera/AI status, a detailed security-event report, CSV export and print support. Empty data remains zero/empty; no operational data is seeded.

## Step 26 — Built-in Border Map
The Border Map no longer depends on Google Maps, Leaflet, OpenStreetMap tiles, or an API key. It uses a self-contained operational coordinate map and places camera/incident pins from approved latitude/longitude values stored in Camera Setup. The background is intentionally schematic/not-to-scale; pin positions are calculated from configured GPS coordinates. No coordinates are guessed.
