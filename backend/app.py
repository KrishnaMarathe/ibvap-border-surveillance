from __future__ import annotations
import asyncio, base64, csv, io, os, shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel, Field
from .config import FRONTEND,EVIDENCE_DIR,CLIPS_DIR,HOST,PORT,SESSION_SECRET,SESSION_HTTPS_ONLY,SESSION_SAME_SITE,EVALUATION_SEED,DETECT_EVERY_N,PERSON_CONFIDENCE,VEHICLE_CONFIDENCE,ANIMAL_CONFIDENCE,GUN_CONFIDENCE,DRONE_CONFIDENCE,PLATE_CONFIDENCE,YOLO_IMAGE_SIZE,HEALTH_RETENTION_DAYS,DETECTION_RETENTION_DAYS,AUDIT_RETENTION_DAYS
from . import database as db
from .auth import OPERATIONAL_ROLES, PREVIEW_PROFILES, can_access, can_supervise_activity, current_user, require_access, require_force_hq, require_any_role
from .camera_manager import CameraManager
from .browser_pipeline import BrowserAnalyticsPipeline
import cv2, numpy as np
from .maintenance import cleanup_operational_history
from .preview_feed import jpeg as preview_jpeg
from .supabase_storage import mirror

app=FastAPI(title="SIH26187 Smart Border Surveillance",version="28.0",description="Python FastAPI/OpenCV backend for AI border surveillance")
@app.middleware("http")
async def preview_write_lock(request: Request, call_next):
    if request.session.get("preview_role") and request.method not in {"GET","HEAD","OPTIONS"} and not request.url.path.startswith("/api/preview/") and request.url.path not in {"/api/auth/logout", "/api/browser-analysis"} and not request.url.path.endswith("/rules"):
        return JSONResponse({"detail":"Evaluation preview is read-only."},status_code=403)
    return await call_next(request)
allowed_origins=[origin.strip() for origin in os.getenv("SIH_CORS_ORIGINS","http://localhost:5173").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=allowed_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, session_cookie="sih_session", same_site=SESSION_SAME_SITE, https_only=SESSION_HTTPS_ONLY, max_age=60 * 60 * 8)
db.init_db(); manager=CameraManager()
if (FRONTEND/"css").is_dir(): app.mount("/css",StaticFiles(directory=FRONTEND/"css"),name="css")
if (FRONTEND/"js").is_dir(): app.mount("/js",StaticFiles(directory=FRONTEND/"js"),name="js")
if (FRONTEND/"docs").is_dir(): app.mount("/docs-files",StaticFiles(directory=FRONTEND/"docs"),name="docs-files")
if (FRONTEND/"assets").is_dir(): app.mount("/assets",StaticFiles(directory=FRONTEND/"assets"),name="assets")

class CameraIn(BaseModel):
    id:str=Field(min_length=1,max_length=64); name:str=Field(min_length=1,max_length=120); type:str="browser"; source:str="0"; state:str|None=None; district:str|None=None; frontier:str|None=None; bopId:str|None=None; latitude:float|None=None; longitude:float|None=None; note:str|None=None; rules:dict[str,Any]={}
class CameraPatch(BaseModel):
    name:str|None=None; type:str|None=None; source:str|None=None; state:str|None=None; district:str|None=None; frontier:str|None=None; bopId:str|None=None; latitude:float|None=None; longitude:float|None=None; note:str|None=None; rules:dict[str,Any]|None=None
class StatusPatch(BaseModel): status:str
class IncidentPatch(BaseModel): status:str|None=None; officer_name:str|None=None; investigation_notes:str|None=None; assigned_officer:str|None=None; resolution_reason:str|None=Field(default=None,max_length=1000)
class NoteIn(BaseModel): note:str=Field(min_length=1,max_length=1000); officer_name:str="Officer"
class EscalateIn(BaseModel): reason:str=Field(min_length=3,max_length=1000)
class DispatchIn(BaseModel):
    assigned_to:str=Field(min_length=2,max_length=120)
    resource_type:str=Field(min_length=2,max_length=80)
    eta_minutes:int|None=Field(default=None,ge=0,le=1440)
    notes:str|None=Field(default=None,max_length=1000)
class DispatchPatch(BaseModel):
    status:str=Field(pattern="^(ACKNOWLEDGED|EN_ROUTE|ON_SITE|COMPLETED|CANCELLED)$")
    notes:str|None=Field(default=None,max_length=1000)
class LoginIn(BaseModel): officer_id:str=Field(min_length=3,max_length=64); password:str=Field(min_length=1,max_length=256)
class RegisterIn(BaseModel):
    name:str=Field(min_length=2,max_length=120)
    officer_id:str=Field(min_length=3,max_length=64)
    password:str=Field(min_length=8,max_length=256)
    role:str=Field(pattern="^(force-hq|frontier-hq|state-command|bop)$")
    frontier:str|None=None; state:str|None=None; district:str|None=None; bop_id:str|None=None
class AlertReviewIn(BaseModel): reason:str=Field(min_length=3,max_length=1000)
class CameraProbeIn(BaseModel): type:str="browser"; source:str="0"
class BrowserFrameIn(BaseModel):
    image:str=Field(min_length=100)
    camera_id:str|None=Field(default=None,max_length=64)
class UserPatch(BaseModel):
    display_name:str|None=Field(default=None,min_length=2,max_length=120)
    role:str|None=Field(default=None,pattern="^(force-hq|frontier-hq|state-command|bop)$")
    frontier:str|None=None; state:str|None=None; district:str|None=None; bop_id:str|None=None; active:bool|None=None; approval_status:str|None=Field(default=None,pattern="^(PENDING|APPROVED|REJECTED)$")
class AnnouncementIn(BaseModel):
    title:str=Field(min_length=3,max_length=140); message:str=Field(min_length=3,max_length=2000); priority:str=Field(default="INFORMATION",pattern="^(INFORMATION|OPERATIONAL|URGENT|CRITICAL)$")
    target_role:str|None=Field(default=None,pattern="^(force-hq|frontier-hq|state-command|bop)$"); target_frontier:str|None=None; target_state:str|None=None; target_bop:str|None=None; acknowledgement_required:bool=False

@app.on_event("shutdown")
def shutdown(): manager.stop_all()
@app.on_event("startup")
def maintenance_startup():
    cleanup_operational_history()
    if EVALUATION_SEED and not db.list_cameras():
        from tools.reset_evaluation_data import seed
        seed()

@app.get("/api/health")
def health(): return {"status":"ok","service":"SIH26187 Python backend","detector":manager.detector.mode,"database_engine":db.DATABASE_ENGINE}
@app.post("/api/auth/login")
def login(payload: LoginIn, request: Request):
    user=db.authenticate(payload.officer_id,payload.password)
    if not user: raise HTTPException(401,"Invalid Officer ID or password")
    request.session.clear(); request.session["officer_id"]=user["officer_id"]
    db.add_audit(user["officer_id"],"login")
    return db.public_user(user)
@app.post("/api/preview/{role}")
def enter_preview(role: str, request: Request):
    if role not in OPERATIONAL_ROLES: raise HTTPException(404,"Preview role not found")
    request.session.clear(); request.session["preview_role"]=role
    return PREVIEW_PROFILES[role]
@app.post("/api/auth/register", status_code=201)
def register(payload: RegisterIn):
    if not any(ch.isupper() for ch in payload.password) or not any(not ch.isalnum() for ch in payload.password): raise HTTPException(422,"Password must contain at least 8 characters, one uppercase letter and one special symbol")
    officer_id = payload.officer_id.strip().upper()
    if db.get_user(officer_id): raise HTTPException(409, "Officer ID is already registered")
    user = db.create_user({"officer_id": officer_id, "password": payload.password, "role": payload.role, "display_name": payload.name.strip(), "frontier": payload.frontier, "state": payload.state, "district": payload.district, "bop_id": payload.bop_id, "approval_status":"PENDING"})
    db.add_audit(officer_id,"registration_requested","user",officer_id,{"role":payload.role})
    return db.public_user(user)
@app.post("/api/auth/logout")
def logout(request: Request):
    officer_id=request.session.get("officer_id"); request.session.clear()
    if officer_id: db.add_audit(officer_id,"logout")
    return {"ok":True}
@app.get("/api/auth/me")
def me(user:dict=Depends(current_user)): return db.public_user(user)
@app.get("/api/users")
def users(user:dict=Depends(current_user)):
    require_force_hq(user); return db.list_users()
@app.patch("/api/users/{officer_id}")
def patch_user(officer_id:str,payload:UserPatch,user:dict=Depends(current_user)):
    require_force_hq(user)
    target=db.get_user(officer_id)
    if not target: raise HTTPException(404,"User not found")
    changes=payload.model_dump(exclude_unset=True)
    if target["officer_id"]==user["officer_id"] and changes.get("active") is False:
        raise HTTPException(400,"You cannot disable your own Force HQ account")
    updated=db.update_user(officer_id,changes); db.add_audit(user["officer_id"],"user_updated","user",officer_id,{"fields":list(changes)})
    return db.public_user(updated)
@app.get("/api/announcements")
def announcements(limit:int=100,user:dict=Depends(current_user)): return db.list_announcements(user,min(max(limit,1),500))
@app.post("/api/announcements",status_code=201)
def create_announcement(payload:AnnouncementIn,user:dict=Depends(current_user)):
    require_force_hq(user); item=db.create_announcement(payload.model_dump(),user["officer_id"]); db.add_audit(user["officer_id"],"announcement_sent","announcement",item["announcement_id"],{"priority":item["priority"],"target_role":item.get("target_role")}); return item
@app.post("/api/announcements/{announcement_id}/read")
def read_announcement(announcement_id:str,user:dict=Depends(current_user)):
    if not any(item["announcement_id"]==announcement_id for item in db.list_announcements(user,500)): raise HTTPException(404,"Announcement not found")
    db.mark_announcement(announcement_id,user["officer_id"]); return {"ok":True}
@app.post("/api/announcements/{announcement_id}/acknowledge")
def acknowledge_announcement(announcement_id:str,user:dict=Depends(current_user)):
    if not any(item["announcement_id"]==announcement_id for item in db.list_announcements(user,500)): raise HTTPException(404,"Announcement not found")
    db.mark_announcement(announcement_id,user["officer_id"],True); db.add_audit(user["officer_id"],"announcement_acknowledged","announcement",announcement_id); return {"ok":True}
@app.post("/api/force-hq/emergency-operational-view/{officer_id}")
def emergency_operational_view(officer_id:str,reason:NoteIn,user:dict=Depends(current_user)):
    require_force_hq(user); target=db.get_user(officer_id)
    if not target or target.get("role") not in {"frontier-hq","state-command"}: raise HTTPException(404,"Frontier HQ or State Command account not found")
    db.add_audit(user["officer_id"],"emergency_operational_view","user",officer_id,{"reason":reason.note,"scope":{"frontier":target.get("frontier"),"state":target.get("state")}})
    return {"officer_id":target["officer_id"],"display_name":target["display_name"],"role":target["role"],"frontier":target.get("frontier"),"state":target.get("state"),"notice":"Audited read-only operational view authorised for this session."}
browser_pipelines: dict[str, BrowserAnalyticsPipeline] = {}
preview_browser_rules: dict[str, dict] = {}

# Preview accounts are intentionally served from an in-memory operational
# picture.  They never add cameras, alerts, or evidence to the shared database.
# Keep this concise so the CCTV wall remains useful during an evaluation.
PREVIEW_CAMERAS = (
    {"id":"CAM-PREVIEW-PERIMETER-01", "name":"North Perimeter Watch", "type":"preview", "source":"preview://perimeter", "state":"Uttarakhand", "district":"Pithoragarh", "frontier":"Ranikhet", "bop":"BOP-001", "bopId":"BOP-001", "latitude":30.316, "longitude":80.114},
    {"id":"CAM-PREVIEW-GATE-02", "name":"East Gate Observation", "type":"preview", "source":"preview://gate", "state":"Uttarakhand", "district":"Pithoragarh", "frontier":"Ranikhet", "bop":"BOP-001", "bopId":"BOP-001", "latitude":30.318, "longitude":80.118},
)

def preview_camera(camera_id: str, user: dict) -> dict | None:
    camera = next((dict(item) for item in PREVIEW_CAMERAS if item["id"] == camera_id), None)
    return camera if camera and can_access(user, camera) else None

def preview_camera_list(user: dict) -> list[dict]:
    return [dict(item) for item in PREVIEW_CAMERAS if can_access(user, item)]

def preview_alert_list(user: dict) -> list[dict]:
    """Alerts correspond to the two camera views above and remain session-only."""
    stamp = datetime.now(timezone.utc).isoformat()
    alerts = [
        {"alert_id":"ALT-PRV-001", "camera_id":"CAM-PREVIEW-PERIMETER-01", "camera_name":"North Perimeter Watch", "event_type":"Restricted-zone entry", "severity":"HIGH", "status":"OPEN", "object_type":"person", "track_id":"T-101", "confidence":0.92, "direction":"Approach", "snapshot_ref":"/api/preview/evidence/CAM-PREVIEW-PERIMETER-01", "event_time":stamp, "state":"Uttarakhand", "district":"Pithoragarh", "frontier":"Ranikhet", "bop":"BOP-001", "metadata":{"source":"camera-analytics"}},
        {"alert_id":"ALT-PRV-002", "camera_id":"CAM-PREVIEW-GATE-02", "camera_name":"East Gate Observation", "event_type":"Vehicle movement", "severity":"MEDIUM", "status":"OPEN", "object_type":"vehicle", "track_id":"T-102", "vehicle_class":"car", "confidence":0.94, "direction":"Eastbound", "snapshot_ref":"/api/preview/evidence/CAM-PREVIEW-GATE-02", "event_time":stamp, "state":"Uttarakhand", "district":"Pithoragarh", "frontier":"Ranikhet", "bop":"BOP-001", "metadata":{"source":"camera-analytics"}},
    ]
    return [alert for alert in alerts if can_access(user, alert)]

@app.post("/api/browser-analysis")
def browser_analysis(payload:BrowserFrameIn, user:dict=Depends(current_user)):
    try:
        raw=payload.image.split(",",1)[-1]; frame=cv2.imdecode(np.frombuffer(base64.b64decode(raw),np.uint8),cv2.IMREAD_COLOR)
        if frame is None: raise ValueError()
    except Exception: raise HTTPException(400,"Invalid webcam frame")
    camera = db.get_camera(payload.camera_id) if payload.camera_id else None
    if camera:
        require_access(user,camera)
    # The pipe is session-scoped so two officers cannot merge their tracks.
    key=f"{user['officer_id']}:{payload.camera_id or 'browser'}"
    pipeline=browser_pipelines.setdefault(key,BrowserAnalyticsPipeline(manager.detector))
    rules = (camera or {}).get("rules") or preview_browser_rules.get(key, {})
    result = pipeline.analyse(frame, rules)
    # Preview sessions remain visual/read-only. Operational sessions write only
    # high-risk rule events, never every person or vehicle box.
    if camera and not user.get("preview"):
        for event in result["events"]:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            evidence_path = EVIDENCE_DIR / f"{camera['id']}_{event['event_type']}_{stamp}.jpg"
            cv2.imwrite(str(evidence_path), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
            mirror(evidence_path, "evidence")
            alert = db.create_alert(camera["id"], event["event_type"], event["severity"], track_id=event["track_id"], snapshot_ref=f"/evidence/{evidence_path.name}", metadata={**event.get("meta", {}), "source": "browser-camera"})
            if event["severity"] in {"CRITICAL", "HIGH"}:
                db.create_incident_from_alert(alert)
    return result

@app.get("/api/cameras")
def cameras(user:dict=Depends(current_user)):
    if user.get("preview"):
        return preview_camera_list(user)
    return [c for c in db.list_cameras() if can_access(user,c)]
@app.post("/api/cameras",status_code=201)
def create_camera(payload:CameraIn,user:dict=Depends(current_user)):
    require_any_role(user,"force-hq","frontier-hq","state-command","bop")
    require_access(user,payload.model_dump())
    if db.get_camera(payload.id.upper()): raise HTTPException(409,"Camera ID already exists")
    data=payload.model_dump(); data["id"]=data["id"].upper();
    camera=db.create_camera(data); db.add_audit(user["officer_id"],"camera_created","camera",camera["id"]); return camera

@app.post("/api/cameras/browser-session")
def ensure_browser_camera(user:dict=Depends(current_user)):
    """Attach a browser/USB webcam to its BOP scope before processing frames."""
    if user.get("role") != "bop":
        raise HTTPException(403, "A BOP account is required to attach a local camera")
    bop_id = str(user.get("bop_id") or "").strip()
    if not bop_id:
        raise HTTPException(422, "This BOP account has no outpost assignment")
    camera_id = f"CAM-{bop_id.upper().replace(' ', '-')}-WEB"
    existing = db.get_camera(camera_id)
    if existing:
        require_access(user, existing)
        return existing
    if user.get("preview"):
        # The public account has a fixed, two-camera CCTV wall.  Laptop camera
        # access belongs to a signed-in BOP operator, never a public session.
        raise HTTPException(403, "Browser camera access requires an operational BOP session")
    camera = db.create_camera({"id":camera_id,"name":f"{bop_id} Operator Webcam","type":"browser","source":"browser://local","state":user.get("state"),"district":user.get("district"),"frontier":user.get("frontier"),"bopId":bop_id,"note":"Browser/USB camera attached to BOP operator"})
    db.add_audit(user["officer_id"],"browser_camera_attached","camera",camera_id)
    return camera
@app.post("/api/cameras/probe")
def probe_camera(payload:CameraProbeIn,user:dict=Depends(current_user)):
    result=manager.probe(payload.source,payload.type); db.add_audit(user["officer_id"],"camera_connection_test",details={"type":payload.type,"ok":result["ok"]}); return result
@app.patch("/api/cameras/{camera_id}")
def patch_camera(camera_id:str,payload:CameraPatch,user:dict=Depends(current_user)):
    require_any_role(user,"force-hq","frontier-hq","state-command","bop")
    camera=db.get_camera(camera_id)
    if not camera:raise HTTPException(404,"Camera not found")
    require_access(user,camera); updated={**camera,**payload.model_dump(exclude_unset=True)}; require_access(user,updated)
    updated_camera=db.update_camera(camera_id,payload.model_dump(exclude_unset=True)); db.add_audit(user["officer_id"],"camera_updated","camera",camera_id,{"fields":list(payload.model_dump(exclude_unset=True))}); return updated_camera
@app.delete("/api/cameras/{camera_id}")
def delete_camera(camera_id:str,user:dict=Depends(current_user)):
    require_any_role(user,"force-hq","frontier-hq","state-command","bop")
    camera=db.get_camera(camera_id)
    if not camera:raise HTTPException(404,"Camera not found")
    require_access(user,camera); manager.stop(camera_id); db.delete_camera(camera_id); db.add_audit(user["officer_id"],"camera_deleted","camera",camera_id); return {"ok":True}
@app.post("/api/cameras/{camera_id}/start")
def start_camera(camera_id:str,user:dict=Depends(current_user)):
    camera=preview_camera(camera_id,user) if user.get("preview") else db.get_camera(camera_id)
    if not camera: raise HTTPException(404,"Camera not found")
    require_access(user,camera)
    if camera.get("type")=="preview": return {"ok":True,"camera_id":camera_id,"capture":"preview"}
    if camera.get("type") == "browser":
        return {"ok":True,"camera_id":camera_id,"capture":"browser"}
    if not manager.start(camera_id):raise HTTPException(404,"Camera not found")
    return {"ok":True,"camera_id":camera_id}
@app.post("/api/cameras/{camera_id}/stop")
def stop_camera(camera_id:str,user:dict=Depends(current_user)):
    camera=preview_camera(camera_id,user) if user.get("preview") else db.get_camera(camera_id)
    if not camera: raise HTTPException(404,"Camera not found")
    require_access(user,camera)
    if camera.get("type")=="preview": return {"ok":True,"camera_id":camera_id}
    manager.stop(camera_id); return {"ok":True}
@app.post("/api/cameras/start-all")
def start_all_cameras(user:dict=Depends(current_user)):
    """Start every camera inside the signed-in officer's authorised area."""
    available=[camera for camera in db.list_cameras() if can_access(user,camera) and camera.get("type") != "browser"]
    started=[]
    for camera in available:
        if manager.start(camera["id"]): started.append(camera["id"])
    db.add_audit(user["officer_id"],"cameras_started_bulk",details={"count":len(started)})
    return {"ok":True,"started":started,"count":len(started)}
@app.post("/api/cameras/stop-all")
def stop_all_cameras(user:dict=Depends(current_user)):
    """Stop every camera inside the signed-in officer's authorised area."""
    available=[camera for camera in db.list_cameras() if can_access(user,camera)]
    stopped=[]
    for camera in available:
        manager.stop(camera["id"]); stopped.append(camera["id"])
    db.add_audit(user["officer_id"],"cameras_stopped_bulk",details={"count":len(stopped)})
    return {"ok":True,"stopped":stopped,"count":len(stopped)}
@app.get("/api/cameras/{camera_id}/status")
def camera_status(camera_id:str,user:dict=Depends(current_user)):
    camera=preview_camera(camera_id,user) if user.get("preview") else db.get_camera(camera_id)
    if not camera: raise HTTPException(404,"Camera not found")
    require_access(user,camera)
    if camera.get("type")=="preview":
        health=next((item for item in db.latest_health() if item["camera_id"]==camera_id),{})
        person_camera=camera_id=="CAM-PREVIEW-PERIMETER-01"
        return {"running":True,"feed":health.get("feed_status","ONLINE"),"ai":health.get("ai_status","ONLINE"),"issue":health.get("issue_type"),"persons_now":1 if person_camera else 0,"vehicles_now":0 if person_camera else 1,"animals_now":0}
    s=manager.status(camera_id)
    if s is None:raise HTTPException(404,"Camera not found")
    return s
@app.get("/api/cameras/{camera_id}/rules")
def get_rules(camera_id:str,user:dict=Depends(current_user)):
    c=preview_camera(camera_id,user) if user.get("preview") else db.get_camera(camera_id)
    if user.get("preview"):
        if c: require_access(user,c)
        return preview_browser_rules.get(f"{user['officer_id']}:{camera_id}", {})
    if not c:raise HTTPException(404,"Camera not found")
    require_access(user,c)
    return c.get("rules") or {}
@app.put("/api/cameras/{camera_id}/rules")
async def put_rules(camera_id:str,request:Request,user:dict=Depends(current_user)):
    camera=preview_camera(camera_id,user) if user.get("preview") else db.get_camera(camera_id)
    rules=await request.json()
    if user.get("preview"):
        if camera: require_access(user,camera)
        preview_browser_rules[f"{user['officer_id']}:{camera_id}"]=rules
        return rules
    if not camera:raise HTTPException(404,"Camera not found")
    require_access(user,camera)
    db.add_audit(user["officer_id"],"camera_rules_updated","camera",camera_id); return db.update_camera(camera_id,{"rules":rules}).get("rules")
@app.get("/api/cameras/{camera_id}/stream")
async def stream(camera_id:str,user:dict=Depends(current_user)):
    camera=preview_camera(camera_id,user) if user.get("preview") else db.get_camera(camera_id)
    if not camera: raise HTTPException(404,"Camera not found")
    require_access(user,camera)
    if camera.get("type")=="preview":
        async def evaluation_stream():
            frame_no=0
            while True:
                frame_no+=1; jpg=preview_jpeg(camera.get("name") or camera_id,camera_id,frame_no)
                yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "+str(len(jpg)).encode()+b"\r\n\r\n"+jpg+b"\r\n"
                await asyncio.sleep(.12)
        return StreamingResponse(evaluation_stream(),media_type="multipart/x-mixed-replace; boundary=frame")
    w=manager.get(camera_id)
    if not w: raise HTTPException(404,"Camera not found")
    w.start()
    async def gen():
        while True:
            jpg=w.jpeg()
            if jpg: yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "+str(len(jpg)).encode()+b"\r\n\r\n"+jpg+b"\r\n"
            await asyncio.sleep(.05)
    return StreamingResponse(gen(),media_type="multipart/x-mixed-replace; boundary=frame")

@app.get("/api/preview/evidence/{camera_id}")
def preview_evidence(camera_id: str, user: dict = Depends(current_user)):
    """Return a camera-frame snapshot for its matching preview alert."""
    if not user.get("preview"):
        raise HTTPException(404, "Evidence not found")
    camera = preview_camera(camera_id, user)
    if not camera:
        raise HTTPException(404, "Camera not found")
    return Response(content=preview_jpeg(camera["name"], camera_id, 1), media_type="image/jpeg")

def visible_alerts(user:dict, limit:int):
    if user.get("preview"):
        return preview_alert_list(user)[:limit]
    items=[a for a in db.list_alerts(limit) if can_access(user,a)]
    # Force HQ receives national intelligence and escalations, not every routine
    # camera event. Lower levels retain their full authorised operational feed.
    if user.get("role")=="force-hq":
        items=[a for a in items if str(a.get("severity","")).upper() in {"HIGH","CRITICAL"}]
    return items
@app.get("/api/alerts")
def alerts(limit:int=500,user:dict=Depends(current_user)): return visible_alerts(user,min(max(limit,1),2000))
@app.get("/api/alerts/search")
def search_alerts(query:str="",status:str="",severity:str="",event_type:str="",camera_id:str="",limit:int=50,offset:int=0,user:dict=Depends(current_user)):
    items=visible_alerts(user,5000)
    query=query.strip().lower(); status=status.strip().upper(); severity=severity.strip().upper(); event_type=event_type.strip(); camera_id=camera_id.strip()
    if query: items=[a for a in items if query in " ".join(str(a.get(k,"")).lower() for k in ("alert_id","camera_id","event_type","number_plate","global_track_id","bop"))]
    if status: items=[a for a in items if a.get("status")==status]
    if severity: items=[a for a in items if a.get("severity")==severity]
    if event_type: items=[a for a in items if a.get("event_type")==event_type]
    if camera_id: items=[a for a in items if a.get("camera_id")==camera_id]
    limit=min(max(limit,1),200); offset=max(offset,0)
    return {"items":items[offset:offset+limit],"total":len(items),"offset":offset,"limit":limit}
@app.get("/api/alerts/{alert_id}")
def alert(alert_id:str,user:dict=Depends(current_user)):
    if user.get("preview"):
        found=next((item for item in preview_alert_list(user) if item["alert_id"]==alert_id),None)
        if not found: raise HTTPException(404,"Alert not found")
        return found
    a=db.get_alert(alert_id)
    if not a:raise HTTPException(404,"Alert not found")
    require_access(user,a)
    return a
@app.patch("/api/alerts/{alert_id}")
def alert_status(alert_id:str,payload:StatusPatch,user:dict=Depends(current_user)):
    a=db.get_alert(alert_id)
    if not a:raise HTTPException(404,"Alert not found")
    require_access(user,a)
    if payload.status.upper() not in {"OPEN","ACKNOWLEDGED","REVIEWED","RESOLVED"}:raise HTTPException(400,"Invalid alert status")
    updated=db.update_alert_status(alert_id,payload.status); db.add_audit(user["officer_id"],"alert_status_updated","alert",alert_id,{"status":payload.status.upper()}); return updated
@app.post("/api/alerts/{alert_id}")
def alert_status_post(alert_id:str,payload:StatusPatch,user:dict=Depends(current_user)):
    return alert_status(alert_id,payload,user)
@app.post("/api/alerts/{alert_id}/false-positive")
def false_positive(alert_id:str,payload:AlertReviewIn,user:dict=Depends(current_user)):
    a=db.get_alert(alert_id)
    if not a: raise HTTPException(404,"Alert not found")
    require_access(user,a)
    updated=db.review_alert(alert_id,"FALSE_POSITIVE",user["officer_id"],payload.reason)
    db.add_audit(user["officer_id"],"alert_false_positive","alert",alert_id,{"reason":payload.reason})
    return updated
@app.post("/api/alerts/{alert_id}/incident")
def alert_to_incident(alert_id:str,user:dict=Depends(current_user)):
    a=db.get_alert(alert_id)
    if not a:raise HTTPException(404,"Alert not found")
    require_access(user,a)
    incident=db.create_incident_from_alert(a); db.add_timeline(incident["incident_id"],"Incident created",user["officer_id"],f"Created from alert {alert_id}"); db.add_audit(user["officer_id"],"incident_created_from_alert","incident",incident["incident_id"],{"alert_id":alert_id}); return db.get_incident(incident["incident_id"])

@app.get("/api/incidents")
def incidents(limit:int=500,user:dict=Depends(current_user)): return [i for i in db.list_incidents(min(max(limit,1),2000)) if can_access(user,i)]
@app.get("/api/incidents/search")
def search_incidents(query:str="",status:str="",limit:int=50,offset:int=0,user:dict=Depends(current_user)):
    items=[i for i in db.list_incidents(5000) if can_access(user,i)]
    query=query.strip().lower(); status=status.strip().upper()
    if query: items=[i for i in items if query in " ".join(str(i.get(k,"")).lower() for k in ("incident_id","camera_id","incident_type","assigned_officer","officer_name"))]
    if status: items=[i for i in items if i.get("status")==status]
    limit=min(max(limit,1),200); offset=max(offset,0)
    return {"items":items[offset:offset+limit],"total":len(items),"offset":offset,"limit":limit}
@app.get("/api/incidents/{incident_id}")
def incident(incident_id:str,user:dict=Depends(current_user)):
    i=db.get_incident(incident_id)
    if not i:raise HTTPException(404,"Incident not found")
    require_access(user,i)
    return i
@app.patch("/api/incidents/{incident_id}")
def incident_patch(incident_id:str,payload:IncidentPatch,user:dict=Depends(current_user)):
    incident=db.get_incident(incident_id)
    if not incident:raise HTTPException(404,"Incident not found")
    require_access(user,incident)
    if payload.status and payload.status.upper() not in {"OPEN","INVESTIGATING","RESOLVED"}:raise HTTPException(400,"Invalid status")
    changes=payload.model_dump(exclude_unset=True)
    if str(changes.get("status","")).upper() in {"OPEN","INVESTIGATING","RESOLVED"} and not changes.get("officer_name"):
        changes["officer_name"]=user["officer_id"]
    updated=db.update_incident(incident_id,**changes); db.add_timeline(incident_id,"Incident updated",user["officer_id"],", ".join(f"{key}: {value}" for key,value in changes.items())); db.add_audit(user["officer_id"],"incident_updated","incident",incident_id,{"fields":list(changes)}); return db.get_incident(incident_id)
@app.post("/api/incidents/{incident_id}/acknowledge")
def acknowledge_incident(incident_id:str,user:dict=Depends(current_user)):
    incident=db.get_incident(incident_id)
    if not incident: raise HTTPException(404,"Incident not found")
    require_access(user,incident)
    updated=db.acknowledge_incident(incident_id,user["officer_id"]); db.add_timeline(incident_id,"Incident acknowledged",user["officer_id"],"Investigation assigned"); db.add_audit(user["officer_id"],"incident_acknowledged","incident",incident_id); return db.get_incident(incident_id)
@app.post("/api/incidents/{incident_id}/notes")
def incident_note(incident_id:str,payload:NoteIn,user:dict=Depends(current_user)):
    incident=db.get_incident(incident_id)
    if not incident:raise HTTPException(404,"Incident not found")
    require_access(user,incident)
    updated=db.add_note(incident_id,payload.note,user["officer_id"]); db.add_timeline(incident_id,"Operational note added",user["officer_id"],payload.note); db.add_audit(user["officer_id"],"incident_note_added","incident",incident_id); return db.get_incident(incident_id)
@app.post("/api/incidents/{incident_id}/escalate")
def escalate_incident(incident_id:str,payload:EscalateIn,user:dict=Depends(current_user)):
    incident=db.get_incident(incident_id)
    if not incident: raise HTTPException(404,"Incident not found")
    require_access(user,incident)
    next_level={"bop":"state-command","state-command":"frontier-hq","frontier-hq":"force-hq"}.get(user.get("role"))
    if not next_level: raise HTTPException(403,"This role cannot escalate an incident further")
    updated=db.escalate_incident(incident_id,next_level,user["officer_id"],payload.reason)
    db.add_audit(user["officer_id"],"incident_escalated","incident",incident_id,{"to":next_level,"reason":payload.reason})
    return updated
@app.post("/api/incidents/{incident_id}/dispatch", status_code=201)
def dispatch_incident(incident_id:str,payload:DispatchIn,user:dict=Depends(current_user)):
    incident=db.get_incident(incident_id)
    if not incident: raise HTTPException(404,"Incident not found")
    require_access(user,incident)
    dispatch=db.create_dispatch(incident_id,payload.model_dump(),user["officer_id"])
    db.add_timeline(incident_id,"Response dispatched",user["officer_id"],f"{payload.resource_type} assigned to {payload.assigned_to}")
    db.add_audit(user["officer_id"],"response_dispatched","dispatch",dispatch["dispatch_id"],{"incident_id":incident_id,"resource_type":payload.resource_type,"assigned_to":payload.assigned_to})
    return db.get_incident(incident_id)
@app.get("/api/dispatches")
def dispatches(limit:int=500,user:dict=Depends(current_user)):
    return [item for item in db.list_dispatches(min(max(limit,1),2000)) if can_access(user,item)]
@app.patch("/api/dispatches/{dispatch_id}")
def patch_dispatch(dispatch_id:str,payload:DispatchPatch,user:dict=Depends(current_user)):
    dispatch=db.get_dispatch(dispatch_id)
    if not dispatch: raise HTTPException(404,"Dispatch not found")
    require_access(user,dispatch)
    updated=db.update_dispatch(dispatch_id,payload.status,user["officer_id"],payload.notes)
    db.add_timeline(updated["incident_id"],f"Response {payload.status.lower().replace('_',' ')}",user["officer_id"],payload.notes or updated["resource_type"])
    db.add_audit(user["officer_id"],"dispatch_updated","dispatch",dispatch_id,{"status":payload.status})
    return updated

FRONTIER_HQ = {
    "Ranikhet": ["Uttarakhand"], "Lucknow": ["Uttar Pradesh"], "Patna": ["Bihar"],
    "Siliguri": ["West Bengal", "Sikkim"], "Guwahati": ["Assam"], "Tezpur": ["Arunachal Pradesh"],
}
def _parse_time(value: str | None):
    try: return datetime.fromisoformat(str(value).replace("Z","+00:00"))
    except (ValueError, TypeError): return None
def _frontier_overview():
    cameras=db.list_cameras(); incidents=db.list_incidents(5000); alerts=db.list_alerts(5000); users=db.list_users()
    latest={entry["camera_id"]:entry for entry in db.latest_health()}
    frontiers=[]
    for name, states in FRONTIER_HQ.items():
        cams=[camera for camera in cameras if camera.get("state") in states]
        related=[incident for incident in incidents if incident.get("state") in states]
        active=[incident for incident in related if incident.get("status") != "RESOLVED"]
        critical=[alert for alert in alerts if alert.get("state") in states and str(alert.get("severity")).upper()=="CRITICAL" and alert.get("status")!="RESOLVED"]
        offline=sum(1 for camera in cams if str(latest.get(camera["id"],{}).get("feed_status","OFFLINE")).upper() != "ONLINE")
        state_commands=sum(1 for account in users if account.get("role")=="state-command" and account.get("state") in states and account.get("active") and account.get("approval_status")=="APPROVED")
        frontiers.append({"name":name,"states":states,"cameras":len(cams),"bops":len({camera.get("bopId") for camera in cams if camera.get("bopId")}),"state_commands":state_commands,"active_incidents":len(active),"critical_alerts":len(critical),"offline_cameras":offline,"status":"ATTENTION" if critical or offline else "OPERATIONAL"})
    return frontiers
@app.get("/api/force-hq/overview")
def force_hq_overview(period:str="7d",user:dict=Depends(current_user)):
    require_force_hq(user)
    alerts=db.list_alerts(5000); incidents=db.list_incidents(5000); cameras=db.list_cameras(); latest={entry["camera_id"]:entry for entry in db.latest_health()}
    now=datetime.now(timezone.utc); days={"24h":1,"7d":7,"30d":30}.get(period,7); start=now-timedelta(days=days)
    priority=[alert for alert in alerts if str(alert.get("severity")).upper() in {"HIGH","CRITICAL"} and alert.get("status")!="RESOLVED"]
    escalated=[incident for incident in incidents if incident.get("escalation_level")=="force-hq" and incident.get("status")!="RESOLVED"]
    buckets=[]
    for offset in range(days):
        day=(now-timedelta(days=days-offset-1)).date(); count=sum(1 for alert in alerts if (stamp:=_parse_time(alert.get("event_time"))) and stamp.date()==day and str(alert.get("severity")).upper() in {"HIGH","CRITICAL"})
        buckets.append({"label":day.strftime("%d %b") if days>1 else f"{offset+1}h","count":count})
    types={}
    for alert in priority:
        label=str(alert.get("event_type") or "security-event").replace("-"," ").title(); types[label]=types.get(label,0)+1
    health={"online":0,"offline":0,"attention":0}
    for camera in cameras:
        row=latest.get(camera["id"],{}); feed=str(row.get("feed_status","OFFLINE")).upper(); issue=row.get("issue_type")
        if feed=="ONLINE" and not issue: health["online"]+=1
        elif feed=="ONLINE": health["attention"]+=1
        else: health["offline"]+=1
    users=db.list_users(); active_incidents=[incident for incident in incidents if incident.get("status")!="RESOLVED"]
    return {"updated_at":now.isoformat(),"kpis":{"active_threats":len(priority),"escalated_incidents":len(escalated),"critical_threats":sum(1 for alert in priority if str(alert.get("severity")).upper()=="CRITICAL"),"frontiers":len(FRONTIER_HQ),"bops":len({camera.get("bopId") for camera in cameras if camera.get("bopId")}),"cameras":len(cameras)},"frontiers":_frontier_overview(),"escalated":escalated,"recent_events":priority[:12],"trend":buckets,"threat_types":[{"label":label,"count":count} for label,count in sorted(types.items(),key=lambda item:item[1],reverse=True)],"camera_health":health,"personnel":{"active":sum(1 for item in users if item.get("active")),"total":len(users)},"active_incidents":len(active_incidents),"activity":db.list_audit(8)}

@app.get("/api/system/readiness")
def system_readiness(user:dict=Depends(current_user)):
    """Latest authorised BOP connectivity, derived only from saved camera-health checks."""
    cameras=[camera for camera in db.list_cameras() if can_access(user,camera)]
    latest={row["camera_id"]:row for row in db.latest_health()}
    groups={}
    for camera in cameras:
        bop=camera.get("bopId") or "Unassigned BOP"
        group=groups.setdefault(bop,{"bop":bop,"frontier":camera.get("frontier"),"state":camera.get("state"),"district":camera.get("district"),"cameras":0,"online":0,"attention":0,"offline":0,"last_sync":None})
        group["cameras"]+=1
        health=latest.get(camera["id"],{})
        feed=str(health.get("feed_status","OFFLINE")).upper()
        if feed=="ONLINE" and not health.get("issue_type"): group["online"]+=1
        elif feed=="ONLINE": group["attention"]+=1
        else: group["offline"]+=1
        checked=health.get("checked_at")
        if checked and (not group["last_sync"] or checked>group["last_sync"]): group["last_sync"]=checked
    result=[]
    for group in groups.values():
        group["link_status"]="SECURE" if group["offline"]==0 and group["attention"]==0 else "ATTENTION" if group["online"] else "OFFLINE"
        result.append(group)
    return sorted(result,key=lambda item:(item["link_status"]!="OFFLINE",item["bop"]))

@app.get("/api/ai-policy")
def ai_policy(user:dict=Depends(current_user)):
    require_force_hq(user)
    return {"model_input_size":YOLO_IMAGE_SIZE,"detect_every_n_frames":DETECT_EVERY_N,"thresholds":[
        {"class":"Person","confidence":PERSON_CONFIDENCE,"policy":"Persistent detections are confirmed before alerting."},
        {"class":"Vehicle","confidence":VEHICLE_CONFIDENCE,"policy":"Vehicle class is stabilised across frames before alerting."},
        {"class":"Animal","confidence":ANIMAL_CONFIDENCE,"policy":"Routine animal movement is logged at low priority."},
        {"class":"Weapon","confidence":GUN_CONFIDENCE,"policy":"Requires the configured specialist model and critical review."},
        {"class":"Drone","confidence":DRONE_CONFIDENCE,"policy":"Requires the configured specialist model and critical review."},
        {"class":"Number plate","confidence":PLATE_CONFIDENCE,"policy":"Plate text is accepted only after multi-frame OCR agreement."},
    ],"alert_policy":[
        {"severity":"Critical","rule":"Intrusion, weapon, drone or confirmed high-risk fence breach","response":"Immediate notification and incident review"},
        {"severity":"High","rule":"Restricted-zone entry, high-risk vehicle or camera offline","response":"Persistent notification and acknowledgement"},
        {"severity":"Medium","rule":"Movement warning, blur or AI processing warning","response":"Notification centre and review queue"},
        {"severity":"Low","rule":"Routine person, animal or vehicle detection","response":"Recorded intelligence only"},
    ]}

@app.get("/api/system/retention-policy")
def retention_policy(user:dict=Depends(current_user)):
    return {"health_days":HEALTH_RETENTION_DAYS,"detection_days":DETECTION_RETENTION_DAYS,"audit_days":AUDIT_RETENTION_DAYS,"incident_evidence":"Retained until an authorised incident review determines otherwise.","media_storage":"Local protected evidence storage in this installation."}

@app.get("/api/system-health")
def system_health(user:dict=Depends(current_user)):
    cams=[c for c in db.list_cameras() if can_access(user,c)]; latest={x["camera_id"]:x for x in db.latest_health()}; out=[]
    for c in cams:
        live=manager.status(c["id"]); h=latest.get(c["id"],{})
        out.append({"camera":c,"status":live or {"running":False,"feed":h.get("feed_status","OFFLINE"),"ai":h.get("ai_status","STOPPED"),"issue":h.get("issue_type"),"last_check":h.get("checked_at")}})
    return out
@app.get("/api/tracks")
def tracks(user:dict=Depends(current_user)):
    require_any_role(user,"force-hq","frontier-hq","state-command")
    return [track for track in db.list_tracks() if any(can_access(user,observation) for observation in track.get("observations",[]))]
@app.get("/api/analytics/summary")
def analytics_summary(user:dict=Depends(current_user)):
    alerts=[a for a in db.list_alerts(5000) if can_access(user,a)]; incidents=[i for i in db.list_incidents(5000) if can_access(user,i)]; cams=[c for c in db.list_cameras() if can_access(user,c)]; health=system_health(user)
    event_counts={}; severity={}
    for a in alerts:
        event_counts[a["event_type"]]=event_counts.get(a["event_type"],0)+1; severity[a["severity"]]=severity.get(a["severity"],0)+1
    return {"cameras":len(cams),"running_cameras":sum(1 for x in health if x["status"].get("feed")=="ONLINE"),"alerts":len(alerts),"open_alerts":sum(1 for a in alerts if a["status"]=="OPEN"),"incidents":len(incidents),"active_incidents":sum(1 for i in incidents if i["status"]!="RESOLVED"),"event_counts":event_counts,"severity_counts":severity}
@app.get("/api/system/storage")
def storage_summary(user:dict=Depends(current_user)):
    def total_size(folder:Path): return sum(item.stat().st_size for item in folder.glob("*") if item.is_file())
    disk=shutil.disk_usage(EVIDENCE_DIR)
    return {"evidence_files":len(list(EVIDENCE_DIR.glob("*"))),"evidence_bytes":total_size(EVIDENCE_DIR),"clip_files":len(list(CLIPS_DIR.glob("*"))),"clip_bytes":total_size(CLIPS_DIR),"disk_free_bytes":disk.free,"disk_total_bytes":disk.total}
@app.post("/api/system/retention/run")
def run_retention(user:dict=Depends(current_user)):
    require_force_hq(user)
    result=cleanup_operational_history(); db.add_audit(user["officer_id"],"retention_cleanup",details=result)
    return {"ok":True,"deleted":result,"policy":"Health records 30 days; detections 90 days; audit records 180 days. Incident and critical evidence are retained."}
@app.get("/api/audit-log")
def audit_log(limit:int=200,user:dict=Depends(current_user)):
    require_force_hq(user); return db.list_audit(min(max(limit,1),1000))
@app.get("/api/command-activity")
def command_activity(limit:int=100,user:dict=Depends(current_user)):
    items=[item for item in db.list_audit(min(max(limit,1),500)) if can_supervise_activity(user,item)]
    return items
@app.get("/api/export/alerts.csv")
def export_alerts(user:dict=Depends(current_user)):
    items=[a for a in db.list_alerts(10000) if can_access(user,a)]; buf=io.StringIO(); w=csv.writer(buf); w.writerow(["alert_id","event_time","event_type","severity","status","camera_id","bop","object_type","vehicle_class","number_plate","direction"])
    for a in items:w.writerow([a.get(k,"") for k in ["alert_id","event_time","event_type","severity","status","camera_id","bop","object_type","vehicle_class","number_plate","direction"]])
    return StreamingResponse(iter([buf.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=alerts.csv"})
@app.get("/api/export/incidents.csv")
def export_incidents(user:dict=Depends(current_user)):
    items=[i for i in db.list_incidents(10000) if can_access(user,i)]; buf=io.StringIO(); w=csv.writer(buf); w.writerow(["incident_id","opened_at","incident_type","severity","status","camera_id","bop","assigned_officer","source_alert_id"])
    for i in items:w.writerow([i.get(k,"") for k in ["incident_id","opened_at","incident_type","severity","status","camera_id","bop","assigned_officer","source_alert_id"]])
    return StreamingResponse(iter([buf.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=incidents.csv"})

def protected_storage(root:Path,name:str,user:dict):
    path=(root/name).resolve()
    if root.resolve() not in path.parents or not path.is_file(): raise HTTPException(404,"Evidence file not found")
    ref=("/evidence/" if root==EVIDENCE_DIR else "/clips/")+name
    linked=db.row("""SELECT c.state,c.district,c.bop FROM alerts a LEFT JOIN cameras c ON c.camera_id=a.camera_id
        WHERE a.snapshot_ref=? OR a.pre_event_video_ref=? OR a.post_event_video_ref=? OR a.metadata_json LIKE ?
        UNION SELECT c.state,c.district,c.bop FROM incidents i LEFT JOIN cameras c ON c.camera_id=i.camera_id
        WHERE i.evidence_snapshot_ref=? OR i.evidence_video_ref=? LIMIT 1""",(ref,ref,ref,f'%{ref}%',ref,ref))
    if not linked: raise HTTPException(404,"Evidence file is not linked to an operational record")
    require_access(user,linked)
    return FileResponse(path)
@app.get("/evidence/{name}")
def evidence(name:str,user:dict=Depends(current_user)): return protected_storage(EVIDENCE_DIR,name,user)
@app.get("/clips/{name}")
def clip(name:str,user:dict=Depends(current_user)): return protected_storage(CLIPS_DIR,name,user)

# Static frontend routes kept last so /api takes priority.
@app.get("/")
def index(): return FileResponse(FRONTEND/"index.html")
@app.get("/{page_name}.html")
def html_page(page_name:str):
    p=(FRONTEND/f"{page_name}.html").resolve()
    if FRONTEND.resolve() not in p.parents or not p.exists():raise HTTPException(404)
    return FileResponse(p)

@app.get("/{client_path:path}")
def client_application(client_path:str):
    """Serve the React application for client-side routes in a single-host deployment."""
    index=(FRONTEND/"index.html").resolve()
    if not index.is_file(): raise HTTPException(404,"Frontend build is not available")
    return FileResponse(index)

if __name__=="__main__":
    import uvicorn
    uvicorn.run("backend.app:app",host=HOST,port=PORT,reload=False)

