"""Shared frame analytics used by browser/USB cameras before edge deployment.

IP and RTSP cameras already run through ``CameraWorker``.  This processor uses
the same Detector, ByteTrack implementation and RuleEngine for frames received
from a browser camera, so alert rules behave consistently for every source.
"""
from __future__ import annotations

import time
from collections import Counter

import cv2
import numpy as np

from .ai.detector import Detector
from .ai.rules import RuleEngine
from .ai.tracker import ProductionByteTrack


class BrowserAnalyticsPipeline:
    def __init__(self, detector: Detector):
        self.detector = detector
        self.tracker = ProductionByteTrack()
        self.rules = RuleEngine()
        self.frame_no = 0

    @staticmethod
    def _enhance_low_light(frame: np.ndarray) -> np.ndarray:
        if float(np.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))) >= 95:
            return frame
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        light, a, b = cv2.split(lab)
        light = cv2.createCLAHE(clipLimit=2.8, tileGridSize=(8, 8)).apply(light)
        return cv2.convertScaleAbs(cv2.cvtColor(cv2.merge((light, a, b)), cv2.COLOR_LAB2BGR), alpha=1.16, beta=9)

    def analyse(self, frame: np.ndarray, rules: dict | None = None) -> dict:
        frame = self._enhance_low_light(frame)
        self.frame_no += 1
        rules = rules or {}
        brightness = float(np.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)))
        # Render's free CPU cannot run three YOLO models on every browser frame.
        # Use a responsive 320px general pass for live boxes; specialist weapon
        # and drone passes run once every ten frames.
        raw_detections = self.detector.detect(frame, image_size=320, include_specialists=self.frame_no % 10 == 0)
        tracks = self.tracker.update(raw_detections)
        confirmed = [track for track in tracks if track.confirmed and track.misses <= 2]

        # ANPR is deliberately conservative.  A plate is returned only after
        # two matching OCR observations for the same tracked vehicle.
        if self.frame_no % 4 == 0:
            for track in confirmed:
                if track.label != "vehicle":
                    continue
                x1, y1, x2, y2 = map(int, track.bbox)
                height, width = frame.shape[:2]
                crop = frame[max(0, y1):min(height, y2), max(0, x1):min(width, x2)]
                for plate_crop in self.detector.plate_candidates(crop):
                    plate = self.detector.read_plate(plate_crop)
                    if plate:
                        track.state.setdefault("plate_votes", Counter())[plate] += 1
                votes = track.state.get("plate_votes", Counter())
                if votes:
                    plate, count = votes.most_common(1)[0]
                    if count >= 2:
                        track.number_plate = plate

        events = self.rules.events(confirmed, rules, frame.shape, brightness)
        # Weapon/drone events are raised once per stable track.  Routine human
        # and vehicle detections remain visual telemetry, preventing alert spam.
        for track in confirmed:
            if track.label == "gun" and not track.state.get("weapon_alerted"):
                track.state["weapon_alerted"] = True
                events.append(("gun-detected", "CRITICAL", track, {"activity": "WEAPON DETECTED"}))
            if track.label == "drone" and not track.state.get("drone_alerted"):
                track.state["drone_alerted"] = True
                events.append(("drone-detected", "HIGH", track, {"activity": "DRONE DETECTED"}))
        height, width = frame.shape[:2]
        items = []
        # Boxes are drawn immediately for a valid track.  Rules and alerts use
        # only confirmed tracks, which keeps false alerts under control.
        for detection in raw_detections:
            x1, y1, x2, y2 = detection.bbox
            match = next((track for track in tracks if track.label == detection.label and track.misses <= 1), None)
            items.append({
                "label": detection.vehicle_class or detection.label,
                "confidence": round(float(detection.confidence), 2),
                "track_id": f"T-{match.id}" if match else "ACQUIRING",
                "confirmed": bool(match and match.confirmed),
                "number_plate": match.number_plate if match else None,
                "x": round(max(0, x1) / width, 4), "y": round(max(0, y1) / height, 4),
                "w": round(max(0, x2 - x1) / width, 4), "h": round(max(0, y2 - y1) / height, 4),
            })
        faces = self.detector.faces(frame)
        return {
            "detections": items,
            "faces": [{"x": round(x / width, 4), "y": round(y / height, 4), "w": round((x2-x) / width, 4), "h": round((y2-y) / height, 4)} for x, y, x2, y2 in faces],
            "events": [{"event_type": kind, "severity": severity, "track_id": f"T-{track.id}", "meta": meta} for kind, severity, track, meta in events],
            "brightness": round(brightness, 1),
            "updated_at": time.time(),
        }
