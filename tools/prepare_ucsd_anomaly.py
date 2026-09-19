"""Create a manifest for the UCSD Ped1/Ped2 anomaly research dataset.

This data is for offline anomaly-model experiments only. It is not a gun/drone
training dataset and it must not be used to claim production border accuracy.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "datasets" / "ucsd-anomaly" / "UCSD_Anomaly_Dataset.v1p2"
OUTPUT = ROOT.parent / "ucsd_anomaly_manifest.json"
rows = []
for subset in ("UCSDped1", "UCSDped2"):
    for split in ("Train", "Test"):
        base = ROOT / subset / split
        if not base.exists():
            continue
        for sequence in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")):
            frames = sorted(str(p.relative_to(ROOT.parent)).replace("\\", "/") for p in sequence.glob("*.tif"))
            if frames:
                rows.append({
                    "dataset": subset,
                    "split": split.lower(),
                    "sequence": sequence.name,
                    "label": "normal" if split == "Train" else "contains_anomaly",
                    "frame_count": len(frames),
                    "frames": frames,
                })
summary = {
    "source": "UCSD Anomaly Detection Dataset v1p2",
    "purpose": "offline anomaly-detection research and evaluation",
    "not_for": ["gun detection", "drone detection", "number-plate training", "live production claims"],
    "sequence_count": len(rows),
    "train_normal_sequences": sum(r["split"] == "train" for r in rows),
    "test_sequences_with_anomaly": sum(r["split"] == "test" for r in rows),
    "sequences": rows,
}
OUTPUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(f"Wrote {OUTPUT}")
print(f"Normal training sequences: {summary['train_normal_sequences']}")
print(f"Test sequences containing anomalies: {summary['test_sequences_with_anomaly']}")
