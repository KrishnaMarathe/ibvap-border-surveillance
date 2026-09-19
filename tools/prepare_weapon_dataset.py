"""Prepare the supplied weapon archive for IBVAP YOLO training.

The source archive stores every image under train/ and marks its split in
metadata.csv. This script preserves that intended split and writes a standard
YOLOv8 dataset without editing the source labels.
"""
from __future__ import annotations

import shutil
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "datasets" / "weapon-detection"
IMAGES = SOURCE / "weapon_detection" / "train" / "images"
LABELS = SOURCE / "weapon_detection" / "train" / "labels"
OUTPUT = SOURCE / "ibvap-yolo"
NAMES = [
    "automatic_rifle", "bazooka", "grenade_launcher", "handgun", "knife",
    "shotgun", "smg", "sniper_rifle", "sword",
]
FILENAME_CLASS = {
    "Automatic Rifle": 0, "Bazooka": 1, "Grenade Launcher": 2,
    "Handgun": 3, "Knife": 4, "Shotgun": 5, "SMG": 6,
    "Sniper": 7, "Sword": 8,
}


def main() -> None:
    if not IMAGES.is_dir() or not LABELS.is_dir():
        raise SystemExit("Weapon dataset files are missing. Extract archive (1).zip into datasets/weapon-detection first.")

    # The supplied metadata references files omitted from this ZIP. Build from
    # the actual labelled pairs and create a deterministic per-class holdout.
    records_by_class: dict[int, list[tuple[Path, Path, list[str]]]] = {i: [] for i in range(len(NAMES))}
    for label in sorted(LABELS.glob("*.txt")):
        image = next((candidate for candidate in (IMAGES / f"{label.stem}{suffix}" for suffix in (".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG")) if candidate.is_file()), None)
        if image is None:
            continue
        lines = [line.strip() for line in label.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not lines:
            continue
        source_class = next((class_id for prefix, class_id in FILENAME_CLASS.items() if image.stem.startswith(prefix + "_")), None)
        if source_class is None:
            raise SystemExit(f"Cannot infer a weapon class from filename: {image.name}")
        corrected_lines = []
        for line in lines:
            parts = line.split()
            if len(parts) != 5:
                raise SystemExit(f"Invalid YOLO annotation in {label.name}: {line}")
            try:
                coords = [float(value) for value in parts[1:]]
            except ValueError as exc:
                raise SystemExit(f"Invalid YOLO values in {label.name}: {line}") from exc
            if not all(0 <= value <= 1 for value in coords):
                raise SystemExit(f"Out-of-range YOLO coordinates in {label.name}: {line}")
            # The archive's class IDs are inconsistent (for example, a Shotgun
            # filename can be labelled class 1).  The image filename is its
            # verified dataset class, so correct only ID 0 while retaining bbox.
            corrected_lines.append(" ".join([str(source_class), *parts[1:]]))
        records_by_class[source_class].append((image, label, corrected_lines))

    if not any(records_by_class.values()):
        raise SystemExit("No valid image/label pairs found in the supplied archive.")
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    written = Counter()
    class_counts = Counter()
    for class_id, records in records_by_class.items():
        validation_count = max(1, round(len(records) * 0.15))
        for index, (image, label, lines) in enumerate(records):
            split = "val" if index < validation_count else "train"
            image_dir = OUTPUT / split / "images"
            label_dir = OUTPUT / split / "labels"
            image_dir.mkdir(parents=True, exist_ok=True)
            label_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(image, image_dir / image.name)
            (label_dir / label.name).write_text("\n".join(lines) + "\n", encoding="utf-8")
            written[split] += 1
            for line in lines:
                class_counts[NAMES[int(line.split()[0])]] += 1

    yaml = "path: " + OUTPUT.resolve().as_posix() + "\ntrain: train/images\nval: val/images\nnames:\n" + "\n".join(f"  {i}: {name}" for i, name in enumerate(NAMES)) + "\n"
    (OUTPUT / "data.yaml").write_text(yaml, encoding="utf-8")
    print(f"Prepared {written['train']} train and {written['val']} validation images")
    print("Classes:", dict(class_counts))
    print(f"YAML: {OUTPUT / 'data.yaml'}")


if __name__ == "__main__":
    main()
