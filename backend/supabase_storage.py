"""Optional Supabase Storage mirror for protected evidence files."""
from __future__ import annotations
import mimetypes, threading
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from .config import SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_STORAGE_BUCKET

def configured() -> bool:
    return bool(SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY and SUPABASE_STORAGE_BUCKET)

def _upload(path: Path, category: str):
    if not configured() or not path.is_file(): return
    object_name=quote(f"{category}/{path.name}")
    endpoint=f"{SUPABASE_URL.rstrip('/')}/storage/v1/object/{SUPABASE_STORAGE_BUCKET}/{object_name}"
    request=Request(endpoint,data=path.read_bytes(),method="POST",headers={
        "apikey":SUPABASE_SERVICE_ROLE_KEY,
        "Authorization":f"Bearer {SUPABASE_SERVICE_ROLE_KEY}",
        "Content-Type":mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        "x-upsert":"true",
    })
    try:
        with urlopen(request,timeout=20): pass
    except Exception:
        # Evidence remains on protected local storage when a remote mirror is unreachable.
        return

def mirror(path: Path, category: str):
    """Upload in the background so camera inference is never blocked by network latency."""
    if configured(): threading.Thread(target=_upload,args=(path,category),daemon=True).start()
