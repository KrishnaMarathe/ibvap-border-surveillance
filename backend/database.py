from __future__ import annotations
import json, sqlite3, threading, uuid, re
import base64, hashlib, hmac, os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from .config import DATABASE_PATH, DATABASE_URL, DATABASE_ENGINE, ROOT

_LOCK = threading.RLock()

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def _sql(query: str) -> str:
    return query if DATABASE_ENGINE == "sqlite" else query.replace("?", "%s")

def _conn():
    if DATABASE_ENGINE == "postgresql":
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("PostgreSQL is configured but psycopg is not installed. Run pip install -r backend/requirements-base.txt.") from exc
        url=DATABASE_URL.replace("postgresql+psycopg://", "postgresql://", 1)
        return psycopg.connect(url, row_factory=dict_row)
    con = sqlite3.connect(DATABASE_PATH, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    return con

def _run_schema(con, path: Path):
    script=path.read_text(encoding="utf-8")
    for statement in re.split(r";\s*(?:\n|$)", script):
        statement=statement.strip()
        if statement: con.execute(statement)

def init_db():
    if DATABASE_ENGINE == "postgresql":
        with _LOCK, _conn() as con:
            _run_schema(con, ROOT / "database" / "supabase_schema.sql")
            _bootstrap_users(con)
        return
    schema = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
    with _LOCK, _conn() as con:
        con.executescript(schema)
        # Forward-compatible migrations for the Python build.
        cols = {r[1] for r in con.execute("PRAGMA table_info(cameras)")}
        for name, ddl in {
            "note": "ALTER TABLE cameras ADD COLUMN note TEXT",
            "rules_json": "ALTER TABLE cameras ADD COLUMN rules_json TEXT",
            "updated_at": "ALTER TABLE cameras ADD COLUMN updated_at TEXT",
        }.items():
            if name not in cols:
                con.execute(ddl)
        for table, additions in {
            "users": {"approval_status":"TEXT NOT NULL DEFAULT 'APPROVED'"},
            "alerts": {"reviewed_by":"TEXT", "reviewed_at":"TEXT", "review_reason":"TEXT"},
            "incidents": {"assigned_officer":"TEXT", "acknowledged_at":"TEXT", "resolution_reason":"TEXT", "escalation_level":"TEXT", "escalated_at":"TEXT", "escalated_by":"TEXT", "escalation_reason":"TEXT"},
        }.items():
            existing={r[1] for r in con.execute(f"PRAGMA table_info({table})")}
            for name, definition in additions.items():
                if name not in existing: con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
        con.execute("UPDATE users SET approval_status='APPROVED' WHERE approval_status IS NULL OR approval_status='' ")
        con.execute("""CREATE TABLE IF NOT EXISTS incident_notes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id TEXT NOT NULL,
            officer_name TEXT,
            note TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(incident_id) REFERENCES incidents(incident_id) ON DELETE CASCADE
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS incident_timeline(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id TEXT NOT NULL, event_type TEXT NOT NULL, actor TEXT,
            details TEXT, created_at TEXT NOT NULL,
            FOREIGN KEY(incident_id) REFERENCES incidents(incident_id) ON DELETE CASCADE
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS incident_dispatches(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dispatch_id TEXT NOT NULL UNIQUE, incident_id TEXT NOT NULL,
            assigned_to TEXT NOT NULL, resource_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'DISPATCHED', eta_minutes INTEGER, notes TEXT,
            dispatched_by TEXT NOT NULL, dispatched_at TEXT NOT NULL,
            acknowledged_at TEXT, en_route_at TEXT, on_site_at TEXT, completed_at TEXT,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(incident_id) REFERENCES incidents(incident_id) ON DELETE CASCADE
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_dispatches_incident_status ON incident_dispatches(incident_id, status)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_incidents_escalation ON incidents(escalation_level, escalated_at)")
        con.execute("""CREATE TABLE IF NOT EXISTS detections(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            camera_id TEXT NOT NULL,
            local_track_id TEXT,
            global_track_id TEXT,
            object_type TEXT NOT NULL,
            vehicle_class TEXT,
            number_plate TEXT,
            confidence REAL,
            first_seen_at TEXT,
            last_seen_at TEXT,
            metadata_json TEXT,
            FOREIGN KEY(camera_id) REFERENCES cameras(camera_id)
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, officer_id TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, role TEXT NOT NULL, display_name TEXT NOT NULL,
            frontier TEXT, state TEXT, district TEXT, bop_id TEXT, active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS audit_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, officer_id TEXT, action TEXT NOT NULL,
            resource_type TEXT, resource_id TEXT, details_json TEXT, created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS announcements(
            id INTEGER PRIMARY KEY AUTOINCREMENT, announcement_id TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL, message TEXT NOT NULL, priority TEXT NOT NULL DEFAULT 'INFORMATION',
            target_role TEXT, target_frontier TEXT, target_state TEXT, target_bop TEXT,
            acknowledgement_required INTEGER NOT NULL DEFAULT 0, created_by TEXT NOT NULL,
            created_at TEXT NOT NULL, expires_at TEXT
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS announcement_reads(
            id INTEGER PRIMARY KEY AUTOINCREMENT, announcement_id TEXT NOT NULL, officer_id TEXT NOT NULL,
            read_at TEXT, acknowledged_at TEXT, UNIQUE(announcement_id, officer_id)
        )""")
        _bootstrap_users(con)
        con.commit()

def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000)
    return "pbkdf2_sha256$310000$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()

def password_matches(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt_text, digest_text = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256": return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), base64.b64decode(salt_text), int(rounds))
        return hmac.compare_digest(digest, base64.b64decode(digest_text))
    except Exception: return False

def _bootstrap_users(con):
    # Demo accounts require an explicit password and are never created in PostgreSQL.
    demo_password = os.getenv("SIH_DEMO_PASSWORD", "")
    if DATABASE_ENGINE != "sqlite" or len(demo_password) < 16:
        return
    accounts = [
        ("FHQ001", demo_password, "force-hq", "Force HQ Officer", None, None, None, None),
        ("FRONTIER001", demo_password, "frontier-hq", "Ranikhet Frontier Officer", "Ranikhet", None, None, None),
        ("STATE001", demo_password, "state-command", "Uttarakhand State Officer", None, "Uttarakhand", None, None),
        ("BOP001", demo_password, "bop", "BOP-001 Officer", None, "Uttarakhand", "Pithoragarh", "BOP-001"),
    ]
    for officer_id, password, role, display_name, frontier, state, district, bop_id in accounts:
        if not con.execute(_sql("SELECT 1 FROM users WHERE officer_id=?"), (officer_id,)).fetchone():
            con.execute(_sql("INSERT INTO users(officer_id,password_hash,role,display_name,frontier,state,district,bop_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)"), (officer_id, password_hash(password), role, display_name, frontier, state, district, bop_id, now_iso(), now_iso()))

def authenticate(officer_id: str, password: str):
    user = row("SELECT * FROM users WHERE officer_id=? AND active=TRUE AND approval_status='APPROVED'", (officer_id.upper(),))
    return user if user and password_matches(password, user["password_hash"]) else None

def get_user(officer_id: str):
    return row("SELECT * FROM users WHERE officer_id=?", (officer_id.upper(),))

def create_user(data: dict):
    now = now_iso()
    execute("INSERT INTO users(officer_id,password_hash,role,display_name,frontier,state,district,bop_id,approval_status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (data["officer_id"], password_hash(data["password"]), data["role"], data["display_name"], data.get("frontier"), data.get("state"), data.get("district"), data.get("bop_id"), data.get("approval_status","PENDING"), now, now))
    return get_user(data["officer_id"])

def public_user(user: dict) -> dict:
    return {key: user.get(key) for key in ("officer_id", "display_name", "role", "frontier", "state", "district", "bop_id", "active", "approval_status", "created_at", "updated_at")}

def list_users():
    return [public_user(user) for user in rows("SELECT * FROM users ORDER BY role, officer_id")]

def update_user(officer_id: str, data: dict):
    mapping={"display_name":"display_name","role":"role","frontier":"frontier","state":"state","district":"district","bop_id":"bop_id","active":"active","approval_status":"approval_status"}
    sets=[]; values=[]
    for key, column in mapping.items():
        if key in data:
            sets.append(f"{column}=?")
            values.append(data[key])
    if not sets: return get_user(officer_id)
    sets.append("updated_at=?"); values.append(now_iso()); values.append(officer_id.upper())
    execute(f"UPDATE users SET {','.join(sets)} WHERE officer_id=?", values)
    return get_user(officer_id)

def add_audit(officer_id: str | None, action: str, resource_type: str | None = None, resource_id: str | None = None, details: dict | None = None):
    execute("INSERT INTO audit_log(officer_id,action,resource_type,resource_id,details_json,created_at) VALUES(?,?,?,?,?,?)", (officer_id, action, resource_type, resource_id, json.dumps(details or {}), now_iso()))

def new_announcement_id(): return "ANN-"+datetime.now().strftime("%Y%m%d-")+uuid.uuid4().hex[:7].upper()
def create_announcement(data: dict, officer_id: str):
    aid=new_announcement_id()
    execute("""INSERT INTO announcements(announcement_id,title,message,priority,target_role,target_frontier,target_state,target_bop,acknowledgement_required,created_by,created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(aid,data["title"],data["message"],data.get("priority","INFORMATION"),data.get("target_role"),data.get("target_frontier"),data.get("target_state"),data.get("target_bop"),bool(data.get("acknowledgement_required")),officer_id,now_iso()))
    return row("SELECT * FROM announcements WHERE announcement_id=?",(aid,))
def list_announcements(user:dict,limit=100):
    items=rows("""SELECT a.*,r.read_at,r.acknowledged_at FROM announcements a LEFT JOIN announcement_reads r
        ON r.announcement_id=a.announcement_id AND r.officer_id=? ORDER BY a.created_at DESC LIMIT ?""",(user["officer_id"],limit))
    def applies(item):
        return (not item.get("target_role") or item["target_role"]==user.get("role")) and (not item.get("target_frontier") or item["target_frontier"]==user.get("frontier")) and (not item.get("target_state") or item["target_state"]==user.get("state")) and (not item.get("target_bop") or item["target_bop"]==user.get("bop_id"))
    return [item for item in items if applies(item)]
def mark_announcement(announcement_id:str,officer_id:str,acknowledge=False):
    current=row("SELECT * FROM announcement_reads WHERE announcement_id=? AND officer_id=?",(announcement_id,officer_id)); now=now_iso()
    if current: execute("UPDATE announcement_reads SET read_at=COALESCE(read_at,?),acknowledged_at=CASE WHEN ? THEN COALESCE(acknowledged_at,?) ELSE acknowledged_at END WHERE announcement_id=? AND officer_id=?",(now,bool(acknowledge),now,announcement_id,officer_id))
    else: execute("INSERT INTO announcement_reads(announcement_id,officer_id,read_at,acknowledged_at) VALUES(?,?,?,?)",(announcement_id,officer_id,now,now if acknowledge else None))

def list_audit(limit: int = 200):
    out=rows("""SELECT a.officer_id,a.action,a.resource_type,a.resource_id,a.details_json,a.created_at,
        u.display_name AS actor_name,u.role AS actor_role,u.frontier AS actor_frontier,u.state AS actor_state,
        u.district AS actor_district,u.bop_id AS actor_bop_id
        FROM audit_log a LEFT JOIN users u ON u.officer_id=a.officer_id ORDER BY a.id DESC LIMIT ?""",(limit,))
    for item in out: item["details"]=json_load(item.pop("details_json",None),{})
    return out

def rows(sql: str, params=()):
    with _LOCK, _conn() as con:
        return [dict(r) for r in con.execute(_sql(sql), params).fetchall()]

def row(sql: str, params=()):
    with _LOCK, _conn() as con:
        r = con.execute(_sql(sql), params).fetchone()
        return dict(r) if r else None

def execute(sql: str, params=()):
    with _LOCK, _conn() as con:
        cur = con.execute(_sql(sql), params)
        return getattr(cur, "lastrowid", None)

def json_load(value, default=None):
    if not value: return {} if default is None else default
    try: return json.loads(value)
    except Exception: return {} if default is None else default

def camera_public(c: dict) -> dict:
    c = dict(c)
    c["id"] = c.pop("camera_id")
    c["type"] = c.pop("source_type", "")
    c["source"] = c.pop("source_uri", "")
    c["bopId"] = c.pop("bop", "")
    c["rules"] = json_load(c.pop("rules_json", None), {})
    return c

def list_cameras(): return [camera_public(c) for c in rows("SELECT * FROM cameras ORDER BY state,district,bop,camera_id")]
def get_camera(camera_id):
    c=row("SELECT * FROM cameras WHERE camera_id=?",(camera_id,)); return camera_public(c) if c else None

def create_camera(data: dict):
    execute("""INSERT INTO cameras(camera_id,name,state,district,frontier,bop,source_type,source_uri,latitude,longitude,note,rules_json,created_at,updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(
        data["id"],data.get("name"),data.get("state"),data.get("district"),data.get("frontier"),data.get("bopId"),
        data.get("type"),data.get("source"),data.get("latitude"),data.get("longitude"),data.get("note"),json.dumps(data.get("rules") or {}),now_iso(),now_iso()))
    return get_camera(data["id"])

def update_camera(camera_id: str, data: dict):
    mapping={"name":"name","state":"state","district":"district","frontier":"frontier","bopId":"bop","type":"source_type","source":"source_uri","latitude":"latitude","longitude":"longitude","note":"note"}
    sets=[]; vals=[]
    for k,col in mapping.items():
        if k in data: sets.append(f"{col}=?"); vals.append(data[k])
    if "rules" in data: sets.append("rules_json=?"); vals.append(json.dumps(data["rules"] or {}))
    sets.append("updated_at=?"); vals.append(now_iso()); vals.append(camera_id)
    execute(f"UPDATE cameras SET {','.join(sets)} WHERE camera_id=?",vals)
    return get_camera(camera_id)

def delete_camera(camera_id): execute("DELETE FROM cameras WHERE camera_id=?",(camera_id,))

def new_alert_id(): return "ALT-"+datetime.now().strftime("%Y%m%d-%H%M%S-")+uuid.uuid4().hex[:6].upper()
def new_incident_id(): return "INC-"+datetime.now().strftime("%Y%m%d-")+uuid.uuid4().hex[:7].upper()
def new_dispatch_id(): return "DSP-"+datetime.now().strftime("%Y%m%d-")+uuid.uuid4().hex[:7].upper()

def create_alert(camera_id,event_type,severity="MEDIUM",object_type=None,track_id=None,global_track_id=None,vehicle_class=None,number_plate=None,direction=None,snapshot_ref=None,metadata=None,status="OPEN"):
    aid=new_alert_id(); t=now_iso()
    execute("""INSERT INTO alerts(alert_id,camera_id,event_type,severity,status,object_type,track_id,global_track_id,vehicle_class,number_plate,direction,snapshot_ref,event_time,metadata_json)
      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(aid,camera_id,event_type,severity,status,object_type,track_id,global_track_id,vehicle_class,number_plate,direction,snapshot_ref,t,json.dumps(metadata or {})))
    return get_alert(aid)

def get_alert(aid):
    a=row("SELECT a.*,c.name camera_name,c.state,c.district,c.frontier,c.bop,c.latitude,c.longitude FROM alerts a LEFT JOIN cameras c ON c.camera_id=a.camera_id WHERE alert_id=?",(aid,))
    if a: a["metadata"]=json_load(a.pop("metadata_json",None),{})
    return a

def list_alerts(limit=500):
    out=rows("SELECT a.*,c.name camera_name,c.state,c.district,c.frontier,c.bop,c.latitude,c.longitude FROM alerts a LEFT JOIN cameras c ON c.camera_id=a.camera_id ORDER BY event_time DESC LIMIT ?",(limit,))
    for a in out: a["metadata"]=json_load(a.pop("metadata_json",None),{})
    return out

def update_alert_status(aid,status): execute("UPDATE alerts SET status=? WHERE alert_id=?",(status.upper(),aid)); return get_alert(aid)

def review_alert(aid: str, status: str, officer_id: str, reason: str | None = None):
    execute("UPDATE alerts SET status=?,reviewed_by=?,reviewed_at=?,review_reason=? WHERE alert_id=?",(status.upper(),officer_id,now_iso(),reason,aid))
    return get_alert(aid)

def create_incident_from_alert(alert: dict):
    existing=row("SELECT * FROM incidents WHERE source_alert_id=?",(alert["alert_id"],))
    if existing: return get_incident(existing["incident_id"])
    iid=new_incident_id(); meta=dict(alert.get("metadata") or {})
    execute("""INSERT INTO incidents(incident_id,source_alert_id,camera_id,incident_type,severity,status,opened_at,evidence_snapshot_ref,metadata_json)
      VALUES(?,?,?,?,?,'OPEN',?,?,?)""",(iid,alert["alert_id"],alert["camera_id"],alert["event_type"],alert["severity"],now_iso(),alert.get("snapshot_ref"),json.dumps(meta)))
    return get_incident(iid)

def get_incident(iid):
    i=row("SELECT i.*,c.name camera_name,c.state,c.district,c.frontier,c.bop,c.latitude,c.longitude FROM incidents i LEFT JOIN cameras c ON c.camera_id=i.camera_id WHERE incident_id=?",(iid,))
    if i:
        i["metadata"]=json_load(i.pop("metadata_json",None),{})
        i["notes"]=rows("SELECT officer_name,note,created_at FROM incident_notes WHERE incident_id=? ORDER BY created_at",(iid,))
        i["timeline"]=rows("SELECT event_type,actor,details,created_at FROM incident_timeline WHERE incident_id=? ORDER BY created_at",(iid,))
        i["dispatches"]=rows("SELECT * FROM incident_dispatches WHERE incident_id=? ORDER BY dispatched_at DESC",(iid,))
    return i

def list_incidents(limit=500):
    out=rows("SELECT i.*,c.name camera_name,c.state,c.district,c.frontier,c.bop,c.latitude,c.longitude FROM incidents i LEFT JOIN cameras c ON c.camera_id=i.camera_id ORDER BY opened_at DESC LIMIT ?",(limit,))
    for i in out: i["metadata"]=json_load(i.pop("metadata_json",None),{})
    return out

def update_incident(iid,status=None,officer_name=None,investigation_notes=None,assigned_officer=None,resolution_reason=None):
    sets=[]; vals=[]
    if status:
        status=status.upper(); sets.append("status=?"); vals.append(status)
        if status=="RESOLVED": sets.append("resolved_at=?"); vals.append(now_iso())
        elif status in ("OPEN","INVESTIGATING"): sets.append("resolved_at=NULL")
    if officer_name is not None: sets.append("officer_name=?"); vals.append(officer_name)
    if assigned_officer is not None: sets.append("assigned_officer=?"); vals.append(assigned_officer)
    if resolution_reason is not None: sets.append("resolution_reason=?"); vals.append(resolution_reason)
    if investigation_notes is not None: sets.append("investigation_notes=?"); vals.append(investigation_notes)
    if sets: vals.append(iid); execute(f"UPDATE incidents SET {','.join(sets)} WHERE incident_id=?",vals)
    return get_incident(iid)

def acknowledge_incident(iid: str, officer_id: str):
    execute("UPDATE incidents SET status='INVESTIGATING',assigned_officer=?,officer_name=?,acknowledged_at=? WHERE incident_id=?",(officer_id,officer_id,now_iso(),iid))
    return get_incident(iid)

def add_timeline(iid: str, event_type: str, actor: str | None = None, details: str | None = None):
    execute("INSERT INTO incident_timeline(incident_id,event_type,actor,details,created_at) VALUES(?,?,?,?,?)",(iid,event_type,actor,details,now_iso()))

def escalate_incident(iid: str, level: str, actor: str, reason: str):
    execute("UPDATE incidents SET escalation_level=?,escalated_at=?,escalated_by=?,escalation_reason=? WHERE incident_id=?",(level,now_iso(),actor,reason,iid))
    add_timeline(iid, f"Escalated to {level.replace('-', ' ').upper()}", actor, reason)
    return get_incident(iid)

def add_note(iid,note,officer="Officer"):
    execute("INSERT INTO incident_notes(incident_id,officer_name,note,created_at) VALUES(?,?,?,?)",(iid,officer,note,now_iso())); return get_incident(iid)

def create_dispatch(iid: str, data: dict, officer_id: str):
    dispatch_id, now = new_dispatch_id(), now_iso()
    execute("""INSERT INTO incident_dispatches(dispatch_id,incident_id,assigned_to,resource_type,status,eta_minutes,notes,dispatched_by,dispatched_at,updated_at)
        VALUES(?,?,?,?, 'DISPATCHED',?,?,?,?,?)""", (dispatch_id, iid, data["assigned_to"], data["resource_type"], data.get("eta_minutes"), data.get("notes"), officer_id, now, now))
    return row("SELECT * FROM incident_dispatches WHERE dispatch_id=?", (dispatch_id,))

def update_dispatch(dispatch_id: str, status: str, actor: str, notes: str | None = None):
    status = status.upper(); now = now_iso(); stamps = {"ACKNOWLEDGED":"acknowledged_at", "EN_ROUTE":"en_route_at", "ON_SITE":"on_site_at", "COMPLETED":"completed_at"}
    sets=["status=?", "updated_at=?"]; values=[status, now]
    if notes is not None: sets.append("notes=?"); values.append(notes)
    if status in stamps: sets.append(f"{stamps[status]}=COALESCE({stamps[status]},?)"); values.append(now)
    values.append(dispatch_id)
    execute(f"UPDATE incident_dispatches SET {','.join(sets)} WHERE dispatch_id=?", values)
    return row("SELECT * FROM incident_dispatches WHERE dispatch_id=?", (dispatch_id,))

def get_dispatch(dispatch_id: str):
    return row("""SELECT d.*,i.camera_id,c.state,c.district,c.frontier,c.bop FROM incident_dispatches d
        JOIN incidents i ON i.incident_id=d.incident_id LEFT JOIN cameras c ON c.camera_id=i.camera_id WHERE d.dispatch_id=?""", (dispatch_id,))

def list_dispatches(limit: int = 500):
    return rows("""SELECT d.*,i.camera_id,i.incident_type,i.severity,i.status incident_status,c.state,c.district,c.frontier,c.bop
        FROM incident_dispatches d JOIN incidents i ON i.incident_id=d.incident_id LEFT JOIN cameras c ON c.camera_id=i.camera_id
        ORDER BY d.updated_at DESC LIMIT ?""", (limit,))

def save_health(camera_id,feed_status,ai_status,issue_type=None,metadata=None):
    execute("INSERT INTO camera_health(camera_id,feed_status,ai_status,issue_type,checked_at,metadata_json) VALUES(?,?,?,?,?,?)",(camera_id,feed_status,ai_status,issue_type,now_iso(),json.dumps(metadata or {})))

def latest_health():
    return rows("""SELECT h.* FROM camera_health h JOIN (SELECT camera_id,MAX(id) id FROM camera_health GROUP BY camera_id) x ON x.id=h.id ORDER BY h.camera_id""")

def save_detection(camera_id,track):
    execute("""INSERT INTO detections(camera_id,local_track_id,global_track_id,object_type,vehicle_class,number_plate,confidence,first_seen_at,last_seen_at,metadata_json)
    VALUES(?,?,?,?,?,?,?,?,?,?)""",(camera_id,track.get("track_id"),track.get("global_track_id"),track.get("object_type"),track.get("vehicle_class"),track.get("number_plate"),track.get("confidence"),track.get("first_seen"),track.get("last_seen"),json.dumps(track.get("metadata") or {})))

def upsert_global_track(global_id,object_type,vehicle_class=None,plate=None,metadata=None):
    t=now_iso(); ex=row("SELECT * FROM global_tracks WHERE global_track_id=?",(global_id,))
    if ex: execute("UPDATE global_tracks SET last_seen_at=?,vehicle_class=COALESCE(?,vehicle_class),number_plate=COALESCE(?,number_plate),metadata_json=? WHERE global_track_id=?",(t,vehicle_class,plate,json.dumps(metadata or {}),global_id))
    else: execute("INSERT INTO global_tracks(global_track_id,object_type,vehicle_class,number_plate,first_seen_at,last_seen_at,metadata_json) VALUES(?,?,?,?,?,?,?)",(global_id,object_type,vehicle_class,plate,t,t,json.dumps(metadata or {})))

def add_track_observation(global_id,camera_id,local_track_id,confidence,metadata=None):
    execute("INSERT INTO track_observations(global_track_id,camera_id,local_track_id,confidence,observed_at,metadata_json) VALUES(?,?,?,?,?,?)",(global_id,camera_id,local_track_id,confidence,now_iso(),json.dumps(metadata or {})))


def attach_video_to_alert(alert_id: str, video_ref: str):
    execute("UPDATE alerts SET post_event_video_ref=? WHERE alert_id=?", (video_ref, alert_id))
    execute("UPDATE incidents SET evidence_video_ref=? WHERE source_alert_id=?", (video_ref, alert_id))
    return get_alert(alert_id)

def global_candidates(object_type: str, limit: int = 50):
    out=rows("SELECT * FROM global_tracks WHERE object_type=? ORDER BY last_seen_at DESC LIMIT ?",(object_type,limit))
    for g in out: g["metadata"]=json_load(g.pop("metadata_json",None),{})
    return out

def list_tracks(limit=200):
    gs=rows("SELECT * FROM global_tracks ORDER BY last_seen_at DESC LIMIT ?",(limit,))
    for g in gs:
        g["metadata"]=json_load(g.pop("metadata_json",None),{})
        g["observations"]=rows("SELECT o.*,c.name camera_name,c.bop,c.district FROM track_observations o LEFT JOIN cameras c ON c.camera_id=o.camera_id WHERE global_track_id=? ORDER BY observed_at",(g["global_track_id"],))
        for o in g["observations"]: o["metadata"]=json_load(o.pop("metadata_json",None),{})
    return gs

