"""Safe operational-data retention. Critical evidence is never automatically removed."""
from datetime import datetime, timedelta, timezone
from . import database as db
from .config import HEALTH_RETENTION_DAYS, DETECTION_RETENTION_DAYS, AUDIT_RETENTION_DAYS

def cleanup_operational_history():
    now = datetime.now(timezone.utc)
    rules = (("camera_health", "checked_at", HEALTH_RETENTION_DAYS), ("detections", "last_seen_at", DETECTION_RETENTION_DAYS), ("track_observations", "observed_at", DETECTION_RETENTION_DAYS), ("audit_log", "created_at", AUDIT_RETENTION_DAYS))
    result = {}
    for table, column, days in rules:
        cutoff = (now - timedelta(days=days)).isoformat()
        result[table] = db.execute(f"DELETE FROM {table} WHERE {column} < ?", (cutoff,)) or 0
    return result
