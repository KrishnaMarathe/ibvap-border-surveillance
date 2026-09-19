"""UCSD-trained anomaly scorer used by the IBVAP analytics pipeline.

This is deliberately a scene-normality score, not an object detector.  It is
kept inside the backend AI package so the trained artifact can be evaluated by
the same camera worker that runs YOLO.  A score must be calibrated per real
camera before it can create operational alerts.
"""
from __future__ import annotations

from pathlib import Path
import cv2
import numpy as np


class UCSDAnomalyScorer:
    def __init__(self, model_path: Path):
        self.available = False
        self.threshold = None
        self.mean = None
        self.std = None
        try:
            data = np.load(model_path)
            self.mean = data["mean"].astype(np.float32)
            self.std = data["std"].astype(np.float32).clip(0.03, 1.0)
            self.threshold = float(data["threshold"])
            self.available = self.mean.ndim == 2 and self.std.shape == self.mean.shape
        except Exception:
            # The core video analytics must continue if this optional research
            # model is absent or has been replaced by an invalid file.
            self.available = False

    def score(self, frame: np.ndarray) -> dict | None:
        if not self.available or frame is None or frame.size == 0:
            return None
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        sample = cv2.resize(gray, (self.mean.shape[1], self.mean.shape[0]), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        value = float(np.mean(np.square((sample - self.mean) / self.std)))
        return {
            "score": round(value, 4),
            "threshold": round(self.threshold, 4),
            "above_threshold": value > self.threshold,
        }
