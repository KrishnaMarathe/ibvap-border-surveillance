from __future__ import annotations

import time
import numpy as np
from collections import deque
from dataclasses import dataclass, field


@dataclass
class Track:
    id: int
    label: str
    bbox: tuple
    confidence: float
    vehicle_class: str | None = None
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    hits: int = 1
    misses: int = 0
    confirmed: bool = False
    global_track_id: str | None = None
    number_plate: str | None = None
    centers: deque = field(default_factory=lambda: deque(maxlen=30))
    state: dict = field(default_factory=dict)

    def __post_init__(self):
        self.centers.append(self.center)
        if self.vehicle_class:
            self.state["vehicle_class_votes"] = {self.vehicle_class: 1}

    @property
    def center(self):
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def update(self, detection):
        self.bbox = detection.bbox
        self.confidence = (self.confidence * (self.hits - 1) + detection.confidence) / self.hits
        if detection.vehicle_class:
            votes = self.state.setdefault("vehicle_class_votes", {})
            votes[detection.vehicle_class] = votes.get(detection.vehicle_class, 0) + 1
            self.vehicle_class = max(votes, key=votes.get)
        self.last_seen = time.time()
        self.hits += 1
        self.misses = 0
        self.centers.append(self.center)
        self.confirmed = self.confirmed or self.hits >= 4


def iou(a: tuple, b: tuple) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    left, top, right, bottom = max(ax1, bx1), max(ay1, by1), min(ax2, bx2), min(ay2, by2)
    overlap = max(0, right - left) * max(0, bottom - top)
    if not overlap:
        return 0.0
    area_a = max(1, ax2 - ax1) * max(1, ay2 - ay1)
    area_b = max(1, bx2 - bx1) * max(1, by2 - by1)
    return overlap / max(1, area_a + area_b - overlap)


class ByteTrackLite:
    """Two-stage IoU association based on the ByteTrack tracking strategy.

    High-confidence detections create and confirm tracks. Lower-confidence
    detections may preserve an existing track but never create a new alert.
    """

    def __init__(self, high_confidence: float = 0.50, low_confidence: float = 0.25, min_iou: float = 0.20, max_misses: int = 12):
        self.high_confidence = high_confidence
        self.low_confidence = low_confidence
        self.min_iou = min_iou
        self.max_misses = max_misses
        self.next_id = 1
        self.tracks: dict[int, Track] = {}
        self.expired: list[Track] = []

    def _associate(self, track_ids: set[int], detections: list):
        pairs = []
        for track_id in track_ids:
            track = self.tracks[track_id]
            for index, detection in enumerate(detections):
                if track.label != detection.label:
                    continue
                score = iou(track.bbox, detection.bbox)
                if score >= self.min_iou:
                    pairs.append((score, track_id, index))
        pairs.sort(reverse=True)
        used_tracks, used_detections, matches = set(), set(), []
        for _, track_id, index in pairs:
            if track_id in used_tracks or index in used_detections:
                continue
            used_tracks.add(track_id)
            used_detections.add(index)
            matches.append((track_id, index))
        return matches, track_ids - used_tracks, set(range(len(detections))) - used_detections

    def update(self, detections):
        self.expired = []
        high = [d for d in detections if d.confidence >= self.high_confidence]
        low = [d for d in detections if self.low_confidence <= d.confidence < self.high_confidence]
        high_matches, unmatched_tracks, unmatched_high = self._associate(set(self.tracks), high)
        for track_id, index in high_matches:
            self.tracks[track_id].update(high[index])
        low_matches, unmatched_tracks, _ = self._associate(unmatched_tracks, low)
        for track_id, index in low_matches:
            self.tracks[track_id].update(low[index])
        for track_id in list(unmatched_tracks):
            track = self.tracks[track_id]
            track.misses += 1
            if track.misses > self.max_misses:
                self.expired.append(track)
                del self.tracks[track_id]
        for index in unmatched_high:
            detection = high[index]
            self.tracks[self.next_id] = Track(self.next_id, detection.label, detection.bbox, detection.confidence, detection.vehicle_class)
            self.next_id += 1
        return list(self.tracks.values())


# Existing imports remain valid during the migration.
CentroidTracker = ByteTrackLite


class ProductionByteTrack:
    """Official Supervision ByteTrack when installed, with a safe local fallback.

    The fallback keeps the camera pipeline operational on offline BOP machines;
    it is never reported as the official tracker mode.
    """

    def __init__(self):
        self.tracks: dict[int, Track] = {}
        self.expired: list[Track] = []
        self.max_misses = 12
        self.fallback = None
        try:
            import supervision as sv
            self.sv = sv
            self.backend = sv.ByteTrack(
                track_activation_threshold=0.50,
                lost_track_buffer=30,
                minimum_matching_threshold=0.80,
            )
            self.mode = "supervision-bytetrack"
        except Exception:
            self.fallback = ByteTrackLite()
            self.mode = "bytetrack-compatible-fallback"

    def update(self, detections):
        if self.fallback:
            self.expired = self.fallback.expired
            output = self.fallback.update(detections)
            self.tracks = self.fallback.tracks
            return output
        self.expired = []
        if not detections:
            for track_id in list(self.tracks):
                self.tracks[track_id].misses += 1
                if self.tracks[track_id].misses > self.max_misses:
                    self.expired.append(self.tracks.pop(track_id))
            empty = self.sv.Detections.empty()
            self.backend.update_with_detections(empty)
            return list(self.tracks.values())
        label_ids = {"person": 0, "vehicle": 1, "animal": 2, "gun": 3, "drone": 4}
        source = self.sv.Detections(
            xyxy=np.asarray([d.bbox for d in detections], dtype=np.float32),
            confidence=np.asarray([d.confidence for d in detections], dtype=np.float32),
            class_id=np.asarray([label_ids[d.label] for d in detections], dtype=int),
        )
        tracked = self.backend.update_with_detections(source)
        seen, used = set(), set()
        tracker_ids = tracked.tracker_id if tracked.tracker_id is not None else []
        for index, track_id in enumerate(tracker_ids):
            box = tuple(float(x) for x in tracked.xyxy[index])
            class_id = int(tracked.class_id[index])
            label = {0:"person",1:"vehicle",2:"animal",3:"gun",4:"drone"}.get(class_id,"person")
            candidate = None
            best = 0.0
            for original_index, detection in enumerate(detections):
                if original_index in used or detection.label != label:
                    continue
                score = iou(box, detection.bbox)
                if score > best:
                    best, candidate = score, original_index
            if candidate is None:
                continue
            used.add(candidate)
            detection = detections[candidate]
            numeric_id = int(track_id)
            if numeric_id not in self.tracks:
                self.tracks[numeric_id] = Track(numeric_id, detection.label, detection.bbox, detection.confidence, detection.vehicle_class)
            else:
                self.tracks[numeric_id].update(detection)
            seen.add(numeric_id)
        for track_id in list(self.tracks):
            if track_id in seen:
                continue
            self.tracks[track_id].misses += 1
            if self.tracks[track_id].misses > self.max_misses:
                self.expired.append(self.tracks.pop(track_id))
        return list(self.tracks.values())
