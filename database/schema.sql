-- SIH26187 Python database schema.
-- Schema only: NO seeded/dummy operational data.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    officer_id TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('force-hq','frontier-hq','state-command','bop')),
    display_name TEXT NOT NULL,
    frontier TEXT,
    state TEXT,
    district TEXT,
    bop_id TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    approval_status TEXT NOT NULL DEFAULT 'APPROVED',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS announcements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    announcement_id TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'INFORMATION',
    target_role TEXT,
    target_frontier TEXT,
    target_state TEXT,
    target_bop TEXT,
    acknowledgement_required INTEGER NOT NULL DEFAULT 0,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT
);

CREATE TABLE IF NOT EXISTS announcement_reads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    announcement_id TEXT NOT NULL,
    officer_id TEXT NOT NULL,
    read_at TEXT,
    acknowledged_at TEXT,
    UNIQUE(announcement_id, officer_id),
    FOREIGN KEY(announcement_id) REFERENCES announcements(announcement_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    officer_id TEXT,
    action TEXT NOT NULL,
    resource_type TEXT,
    resource_id TEXT,
    details_json TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cameras (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id TEXT NOT NULL UNIQUE,
    name TEXT,
    state TEXT,
    district TEXT,
    frontier TEXT,
    bop TEXT,
    source_type TEXT,
    source_uri TEXT,
    latitude REAL,
    longitude REAL,
    note TEXT,
    rules_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT NOT NULL UNIQUE,
    camera_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN',
    reviewed_by TEXT,
    reviewed_at TEXT,
    review_reason TEXT,
    object_type TEXT,
    track_id TEXT,
    global_track_id TEXT,
    vehicle_class TEXT,
    number_plate TEXT,
    direction TEXT,
    snapshot_ref TEXT,
    pre_event_video_ref TEXT,
    post_event_video_ref TEXT,
    event_time TEXT NOT NULL,
    metadata_json TEXT,
    FOREIGN KEY(camera_id) REFERENCES cameras(camera_id)
);

CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id TEXT NOT NULL UNIQUE,
    source_alert_id TEXT,
    camera_id TEXT NOT NULL,
    incident_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN',
    officer_name TEXT,
    assigned_officer TEXT,
    acknowledged_at TEXT,
    resolution_reason TEXT,
    escalation_level TEXT,
    escalated_at TEXT,
    escalated_by TEXT,
    escalation_reason TEXT,
    investigation_notes TEXT,
    opened_at TEXT NOT NULL,
    resolved_at TEXT,
    evidence_snapshot_ref TEXT,
    evidence_video_ref TEXT,
    metadata_json TEXT,
    FOREIGN KEY(source_alert_id) REFERENCES alerts(alert_id),
    FOREIGN KEY(camera_id) REFERENCES cameras(camera_id)
);

CREATE TABLE IF NOT EXISTS incident_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id TEXT NOT NULL,
    officer_name TEXT,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(incident_id) REFERENCES incidents(incident_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS incident_timeline (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    actor TEXT,
    details TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY(incident_id) REFERENCES incidents(incident_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS incident_dispatches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dispatch_id TEXT NOT NULL UNIQUE,
    incident_id TEXT NOT NULL,
    assigned_to TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DISPATCHED',
    eta_minutes INTEGER,
    notes TEXT,
    dispatched_by TEXT NOT NULL,
    dispatched_at TEXT NOT NULL,
    acknowledged_at TEXT,
    en_route_at TEXT,
    on_site_at TEXT,
    completed_at TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(incident_id) REFERENCES incidents(incident_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS camera_health (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id TEXT NOT NULL,
    feed_status TEXT,
    ai_status TEXT,
    issue_type TEXT,
    checked_at TEXT NOT NULL,
    metadata_json TEXT,
    FOREIGN KEY(camera_id) REFERENCES cameras(camera_id)
);

CREATE TABLE IF NOT EXISTS detections (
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
);

CREATE TABLE IF NOT EXISTS global_tracks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    global_track_id TEXT NOT NULL UNIQUE,
    object_type TEXT NOT NULL,
    vehicle_class TEXT,
    number_plate TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    metadata_json TEXT
);

CREATE TABLE IF NOT EXISTS track_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    global_track_id TEXT NOT NULL,
    camera_id TEXT NOT NULL,
    local_track_id TEXT,
    confidence REAL,
    observed_at TEXT NOT NULL,
    metadata_json TEXT,
    FOREIGN KEY(global_track_id) REFERENCES global_tracks(global_track_id),
    FOREIGN KEY(camera_id) REFERENCES cameras(camera_id)
);

CREATE INDEX IF NOT EXISTS idx_alerts_camera_time ON alerts(camera_id, event_time);
CREATE INDEX IF NOT EXISTS idx_alerts_type_time ON alerts(event_type, event_time);
CREATE INDEX IF NOT EXISTS idx_incidents_camera_opened ON incidents(camera_id, opened_at);
CREATE INDEX IF NOT EXISTS idx_detection_camera_time ON detections(camera_id, last_seen_at);
CREATE INDEX IF NOT EXISTS idx_track_obs_global_time ON track_observations(global_track_id, observed_at);
