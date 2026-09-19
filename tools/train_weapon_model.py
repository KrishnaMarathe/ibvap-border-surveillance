"""Fine-tune a YOLOv8 weapon detector for IBVAP from the supplied dataset."""
from __future__ import annotations

from pathlib import Path

from ultralytics import YOLO

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "datasets" / "weapon-detection" / "ibvap-yolo" / "data.yaml"
OUTPUT = PROJECT / "models"


def main() -> None:
    if not DATA.is_file():
        raise SystemExit("Prepared data.yaml not found. Run tools/prepare_weapon_dataset.py first.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    model = YOLO("yolov8n.pt")
    result = model.train(
        # CPU-friendly prototype run. Retrain at 640px on a GPU before field use.
        data=str(DATA), epochs=12, imgsz=320, batch=16,
        project=str(OUTPUT / "training"), name="ibvap_weapon", exist_ok=True,
        patience=10, pretrained=True, workers=0, verbose=True,
    )
    best = Path(result.save_dir) / "weights" / "best.pt"
    target = OUTPUT / "weapon_detector.pt"
    if not best.is_file():
        raise SystemExit(f"Training finished without best weights at {best}")
    shutil_copy(best, target)
    print(f"IBVAP weapon model saved: {target}")


def shutil_copy(source: Path, target: Path) -> None:
    import shutil
    shutil.copy2(source, target)


if __name__ == "__main__":
    main()
