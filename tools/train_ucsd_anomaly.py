"""Train a lightweight normal-scene anomaly baseline from UCSD normal CCTV frames.

It learns normal low-resolution frame appearance using only Train clips. It is a
research baseline: it cannot recognise guns/drones and is not enabled in live
IBVAP because UCSD pedestrian scenes do not represent real border cameras.
"""
from __future__ import annotations
import json
from pathlib import Path
import cv2
import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "datasets" / "ucsd-anomaly" / "UCSD_Anomaly_Dataset.v1p2"
OUTPUT = PROJECT / "models" / "ucsd_anomaly_baseline.npz"
SIZE = (64, 64)
SAMPLE_EVERY = 10

frames = []
for subset in ("UCSDped1", "UCSDped2"):
    folder = DATA / subset / "Train"
    for sequence in sorted(folder.glob("Train*")):
        for index, path in enumerate(sorted(sequence.glob("*.tif"))):
            if index % SAMPLE_EVERY:
                continue
            image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if image is None:
                continue
            frames.append(cv2.resize(image, SIZE, interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0)
if not frames:
    raise SystemExit("No UCSD normal training frames found. Extract archive.zip first.")
array = np.stack(frames)
mean = array.mean(axis=0)
std = array.std(axis=0).clip(0.03, 1.0)
# Training scores establish a conservative normal-scene threshold.
scores = np.mean(np.square((array - mean) / std), axis=(1, 2))
threshold = float(np.percentile(scores, 99.0))
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
np.savez_compressed(OUTPUT, mean=mean.astype(np.float32), std=std.astype(np.float32), threshold=np.float32(threshold))
metadata = {
    "model": "UCSD normal-scene appearance baseline",
    "dataset": "UCSD Anomaly Detection Dataset v1p2",
    "sampled_normal_frames": int(array.shape[0]),
    "frame_size": list(SIZE),
    "threshold": threshold,
    "warning": "Research baseline only. It is trained on pedestrian scenes and must be recalibrated with authorised border-camera footage before live use.",
}
OUTPUT.with_suffix(".json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
print(f"Trained baseline with {array.shape[0]} normal frames")
print(f"Saved {OUTPUT}")
print(f"Normal-scene threshold: {threshold:.4f}")
