-- IBVAP PostgreSQL / Supabase schema. Run this in Supabase SQL Editor.
-- No operational rows are seeded by this file.

CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY, officer_id TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('force-hq','frontier-hq','state-command','bop')),
  display_name TEXT NOT NULL, frontier TEXT, state TEXT, district TEXT, bop_id TEXT,
  active BOOLEAN NOT NULL DEFAULT TRUE, approval_status TEXT NOT NULL DEFAULT 'APPROVED',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS cameras (
  id BIGSERIAL PRIMARY KEY, camera_id TEXT UNIQUE NOT NULL, name TEXT, state TEXT, district TEXT,
  frontier TEXT, bop TEXT, source_type TEXT, source_uri TEXT, latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION, note TEXT, rules_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS alerts (
  id BIGSERIAL PRIMARY KEY, alert_id TEXT UNIQUE NOT NULL, camera_id TEXT NOT NULL REFERENCES cameras(camera_id),
  event_type TEXT NOT NULL, severity TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'OPEN', reviewed_by TEXT,
  reviewed_at TIMESTAMPTZ, review_reason TEXT, object_type TEXT, track_id TEXT, global_track_id TEXT,
  vehicle_class TEXT, number_plate TEXT, direction TEXT, snapshot_ref TEXT, pre_event_video_ref TEXT,
  post_event_video_ref TEXT, event_time TIMESTAMPTZ NOT NULL DEFAULT NOW(), metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE TABLE IF NOT EXISTS incidents (
  id BIGSERIAL PRIMARY KEY, incident_id TEXT UNIQUE NOT NULL, source_alert_id TEXT REFERENCES alerts(alert_id),
  camera_id TEXT NOT NULL REFERENCES cameras(camera_id), incident_type TEXT NOT NULL, severity TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'OPEN', officer_name TEXT, assigned_officer TEXT, acknowledged_at TIMESTAMPTZ,
  resolution_reason TEXT, escalation_level TEXT, escalated_at TIMESTAMPTZ, escalated_by TEXT,
  escalation_reason TEXT, investigation_notes TEXT, opened_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  resolved_at TIMESTAMPTZ, evidence_snapshot_ref TEXT, evidence_video_ref TEXT, metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE TABLE IF NOT EXISTS incident_notes (id BIGSERIAL PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE, officer_name TEXT, note TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE IF NOT EXISTS incident_timeline (id BIGSERIAL PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE, event_type TEXT NOT NULL, actor TEXT, details TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE IF NOT EXISTS incident_dispatches (id BIGSERIAL PRIMARY KEY, dispatch_id TEXT UNIQUE NOT NULL, incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE, assigned_to TEXT NOT NULL, resource_type TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'DISPATCHED', eta_minutes INTEGER, notes TEXT, dispatched_by TEXT NOT NULL, dispatched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), acknowledged_at TIMESTAMPTZ, en_route_at TIMESTAMPTZ, on_site_at TIMESTAMPTZ, completed_at TIMESTAMPTZ, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE IF NOT EXISTS camera_health (id BIGSERIAL PRIMARY KEY, camera_id TEXT NOT NULL REFERENCES cameras(camera_id), feed_status TEXT, ai_status TEXT, issue_type TEXT, checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb);
CREATE TABLE IF NOT EXISTS detections (id BIGSERIAL PRIMARY KEY, camera_id TEXT NOT NULL REFERENCES cameras(camera_id), local_track_id TEXT, global_track_id TEXT, object_type TEXT NOT NULL, vehicle_class TEXT, number_plate TEXT, confidence DOUBLE PRECISION, first_seen_at TIMESTAMPTZ, last_seen_at TIMESTAMPTZ, metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb);
CREATE TABLE IF NOT EXISTS global_tracks (id BIGSERIAL PRIMARY KEY, global_track_id TEXT UNIQUE NOT NULL, object_type TEXT NOT NULL, vehicle_class TEXT, number_plate TEXT, first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb);
CREATE TABLE IF NOT EXISTS track_observations (id BIGSERIAL PRIMARY KEY, global_track_id TEXT NOT NULL REFERENCES global_tracks(global_track_id), camera_id TEXT NOT NULL REFERENCES cameras(camera_id), local_track_id TEXT, confidence DOUBLE PRECISION, observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb);
CREATE TABLE IF NOT EXISTS audit_log (id BIGSERIAL PRIMARY KEY, officer_id TEXT, action TEXT NOT NULL, resource_type TEXT, resource_id TEXT, details_json JSONB NOT NULL DEFAULT '{}'::jsonb, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE IF NOT EXISTS announcements (id BIGSERIAL PRIMARY KEY, announcement_id TEXT UNIQUE NOT NULL, title TEXT NOT NULL, message TEXT NOT NULL, priority TEXT NOT NULL DEFAULT 'INFORMATION', target_role TEXT, target_frontier TEXT, target_state TEXT, target_bop TEXT, acknowledgement_required BOOLEAN NOT NULL DEFAULT FALSE, created_by TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), expires_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS announcement_reads (id BIGSERIAL PRIMARY KEY, announcement_id TEXT NOT NULL REFERENCES announcements(announcement_id) ON DELETE CASCADE, officer_id TEXT NOT NULL, read_at TIMESTAMPTZ, acknowledged_at TIMESTAMPTZ, UNIQUE(announcement_id,officer_id));
CREATE INDEX IF NOT EXISTS idx_alerts_camera_time ON alerts(camera_id,event_time DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_severity_time ON alerts(severity,event_time DESC);
CREATE INDEX IF NOT EXISTS idx_incidents_status_opened ON incidents(status,opened_at DESC);
CREATE INDEX IF NOT EXISTS idx_health_camera_checked ON camera_health(camera_id,checked_at DESC);
CREATE INDEX IF NOT EXISTS idx_detections_camera_time ON detections(camera_id,last_seen_at DESC);

-- Evidence bucket: create a private bucket named ibvap-evidence in Storage.
-- Access must be performed only by FastAPI with the service key; never expose the key in React.
