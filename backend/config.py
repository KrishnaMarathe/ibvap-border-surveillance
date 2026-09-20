from pathlib import Path
import os

def _load_env_file(path: Path):
    if not path.is_file(): return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line=raw.strip()
        if not line or line.startswith("#") or "=" not in line: continue
        key,value=line.split("=",1)
        os.environ.setdefault(key.strip(),value.strip().strip('"').strip("'"))

ROOT = Path(__file__).resolve().parents[1]
_load_env_file(ROOT / ".env")
_load_env_file(ROOT / "backend" / ".env")
FRONTEND = Path(os.getenv("SIH_FRONTEND_DIR", str(ROOT / "frontend")))
DATABASE_DIR = ROOT / "database"
DATABASE_PATH = Path(os.getenv("SIH_DATABASE", str(DATABASE_DIR / "sih26187.db")))
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DATABASE_ENGINE = "postgresql" if DATABASE_URL.startswith(("postgresql://", "postgresql+psycopg://", "postgres://")) else "sqlite"
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
SUPABASE_STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "ibvap-evidence").strip()
STORAGE_ROOT = Path(os.getenv("SIH_STORAGE_DIR", str(ROOT / "backend" / "storage")))
EVIDENCE_DIR = STORAGE_ROOT / "evidence"
CLIPS_DIR = STORAGE_ROOT / "clips"
HOST = os.getenv("SIH_HOST", "127.0.0.1")
PORT = int(os.getenv("SIH_PORT", "8000"))
SESSION_SECRET = os.getenv("SIH_SESSION_SECRET", "change-this-development-session-secret-before-deployment")
SESSION_HTTPS_ONLY = os.getenv("SIH_HTTPS_ONLY", "0") == "1"
SESSION_SAME_SITE = os.getenv("SIH_SESSION_SAME_SITE", "lax").strip().lower()
if SESSION_SAME_SITE not in {"lax", "strict", "none"}:
    SESSION_SAME_SITE = "lax"
EVALUATION_SEED = os.getenv("SIH_EVALUATION_SEED", "0") == "1"
DETECT_EVERY_N = max(1, int(os.getenv("SIH_DETECT_EVERY_N", "5")))
CONFIDENCE = float(os.getenv("SIH_CONFIDENCE", "0.45"))
PERSON_CONFIDENCE = float(os.getenv("SIH_PERSON_CONFIDENCE", str(CONFIDENCE)))
VEHICLE_CONFIDENCE = float(os.getenv("SIH_VEHICLE_CONFIDENCE", str(CONFIDENCE)))
ANIMAL_CONFIDENCE = float(os.getenv("SIH_ANIMAL_CONFIDENCE", "0.55"))
GUN_CONFIDENCE = float(os.getenv("SIH_GUN_CONFIDENCE", "0.65"))
DRONE_CONFIDENCE = float(os.getenv("SIH_DRONE_CONFIDENCE", "0.60"))
YOLO_IMAGE_SIZE = max(320, int(os.getenv("SIH_YOLO_IMAGE_SIZE", "640")))
ENABLE_FACE_DETECTION = os.getenv("SIH_ENABLE_FACE_DETECTION", "0") == "1"
STREAM_JPEG_QUALITY = min(95,max(55,int(os.getenv("SIH_STREAM_JPEG_QUALITY", "74"))))
YOLO_MODEL = os.getenv("SIH_YOLO_MODEL", "yolov8n.pt")
# Specialist models are optional.  The general COCO YOLO model cannot detect
# weapons or drones, so those classes are only emitted when their dedicated
# trained weights are present and enabled.
WEAPON_MODEL = Path(os.getenv("SIH_WEAPON_MODEL", str(ROOT / "models" / "weapon_detector.pt")))
DRONE_MODEL = Path(os.getenv("SIH_DRONE_MODEL", str(ROOT / "models" / "drone_detector.pt")))
ENABLE_WEAPON_DETECTION = os.getenv("SIH_ENABLE_WEAPON_DETECTION", "1") == "1"
ENABLE_DRONE_DETECTION = os.getenv("SIH_ENABLE_DRONE_DETECTION", "1") == "1"
PLATE_MODEL = Path(os.getenv("SIH_PLATE_MODEL", str(ROOT / "models" / "license_plate_detector.pt")))
UCSD_ANOMALY_MODEL = Path(os.getenv("SIH_UCSD_ANOMALY_MODEL", str(ROOT / "models" / "ucsd_anomaly_baseline.npz")))
ENABLE_UCSD_ANOMALY_SCORING = os.getenv("SIH_ENABLE_UCSD_ANOMALY_SCORING", "0") == "1"
PLATE_CONFIDENCE = float(os.getenv("SIH_PLATE_CONFIDENCE", "0.45"))
ENABLE_ANPR = os.getenv("SIH_ENABLE_ANPR", "1") == "1"
ENABLE_PADDLE_OCR = os.getenv("SIH_ENABLE_PADDLE_OCR", "1") == "1"
TESSERACT_PATH = os.getenv("SIH_TESSERACT_PATH", r"C:\Program Files\Tesseract-OCR\tesseract.exe")
HEALTH_RETENTION_DAYS = max(7, int(os.getenv("SIH_HEALTH_RETENTION_DAYS", "30")))
DETECTION_RETENTION_DAYS = max(30, int(os.getenv("SIH_DETECTION_RETENTION_DAYS", "90")))
AUDIT_RETENTION_DAYS = max(30, int(os.getenv("SIH_AUDIT_RETENTION_DAYS", "180")))
for p in (DATABASE_DIR, EVIDENCE_DIR, CLIPS_DIR, PLATE_MODEL.parent):
    p.mkdir(parents=True, exist_ok=True)

