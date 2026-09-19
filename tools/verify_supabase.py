"""Check the configured database target without exposing its credentials."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend import database as db
from backend.config import DATABASE_ENGINE, SUPABASE_URL, SUPABASE_STORAGE_BUCKET

if DATABASE_ENGINE != "postgresql":
    raise SystemExit("PostgreSQL is not configured. Add DATABASE_URL to backend/.env first.")
db.init_db()
print(f"Database engine: {DATABASE_ENGINE}")
print(f"Users: {len(db.list_users())}")
print(f"Cameras: {len(db.list_cameras())}")
print(f"Storage mirror: {'configured' if SUPABASE_URL else 'awaiting Supabase Storage credentials'}")
print(f"Storage bucket: {SUPABASE_STORAGE_BUCKET}")
