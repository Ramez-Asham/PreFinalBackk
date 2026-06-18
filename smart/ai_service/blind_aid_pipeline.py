"""
BlindAid AI Service Pipeline
─────────────────────────────
Scene-summary based computer vision pipeline for blind pedestrian navigation.
Every ~3 seconds it builds a natural-language description of ALL detected
objects.  Truly critical threats (fast-approaching vehicle) interrupt immediately.

Input  : Raw BGR frame (numpy array, 640×480) from "newest-frame-only" buffer
Output : Optional JSON alert dict → WebSocket Alert Dispatcher → TTS

Model   : YOLOv8n (COCO, unmodified)
"""

import cv2
import numpy as np
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Tuple

from ultralytics import YOLO


# ══════════════════════════════════════════════════════════════════════════════
# COCO CLASS MAPS
# ══════════════════════════════════════════════════════════════════════════════

DYNAMIC_THREATS: Dict[int, str] = {
    0:  "person",
    1:  "bicycle",
    2:  "car",
    3:  "motorcycle",
    5:  "bus",
    6:  "train",
    7:  "truck",
    15: "cat",
    16: "dog",
    17: "horse",
}

STATIC_OBSTACLES: Dict[int, str] = {
    10: "fire hydrant",
    11: "stop sign",
    12: "parking meter",
    13: "bench",
    56: "chair",
    57: "couch",
    58: "potted plant",
    60: "dining table",
    61: "toilet",
    63: "laptop",
    66: "keyboard",
    75: "vase",
    79: "scissors",
}

TRAFFIC_LIGHT_CLS = 9

VEHICLE_CLASSES = {1, 2, 3, 5, 6, 7, 17}  # bicycle, car, motorcycle, bus, train, truck, horse

DANGER_WEIGHT: Dict[int, float] = {
    6:  10.0,   # train
    7:   9.0,   # truck
    5:   9.0,   # bus
    2:   8.0,   # car
    3:   7.0,   # motorcycle
    17:  6.0,   # horse
    1:   5.0,   # bicycle
    16:  5.0,   # dog
    0:   4.0,   # person
    15:  2.5,   # cat
}

MONITORED_CLASSES: List[int] = (
    list(DYNAMIC_THREATS.keys()) +
    list(STATIC_OBSTACLES.keys()) +
    [TRAFFIC_LIGHT_CLS]
)


# ══════════════════════════════════════════════════════════════════════════════
# PROXIMITY THRESHOLDS
# ══════════════════════════════════════════════════════════════════════════════

PROXIMITY_THRESHOLDS = {
    "CRITICAL": 0.15,
    "HIGH":     0.06,
    "MEDIUM":   0.022,
    "LOW":      0.008,
}

STATIC_MIN_AREA = 0.001

ALERT_COOLDOWN: Dict[str, float] = {
    "CRITICAL": 4.0,
    "HIGH":     6.0,
    "MEDIUM":   8.0,
    "LOW":      12.0,
    "TRAFFIC":  8.0,
}

FRAME_W, FRAME_H = 640, 480
FRAME_AREA = FRAME_W * FRAME_H

CONF_THRESHOLD = 0.25
IOU_THRESHOLD  = 0.45

# Scene summary window (seconds between full scene descriptions)
SCENE_WINDOW_SEC = 8.0

# Cooldown before allowing another critical interrupt
CRITICAL_COOLDOWN = 5.0

# Don't repeat "path clear" more often than this
PATH_CLEAR_COOLDOWN = 20

PERSON_MIN_SEEN_FRAMES = 60
PERSON_LOST_FRAMES = 8

_PROX_WORDS = {
    "CRITICAL": "very close",
    "HIGH":     "nearby",
    "MEDIUM":   "ahead",
    "LOW":      "in the distance",
}

_TL_MESSAGES = {
    "red":    "Traffic light red. Stop and wait.",
    "green":  "Traffic light green. Safe to cross.",
    "yellow": "Traffic light yellow. Prepare to stop.",
}


# ══════════════════════════════════════════════════════════════════════════════
# DATA CLASSES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class Detection:
    class_id:       int
    label:          str
    confidence:     float
    bbox:           Tuple[int, int, int, int]
    center:         Tuple[float, float]
    area_ratio:     float
    zone:           str
    proximity:      str
    is_dynamic:     bool
    is_approaching: bool  = False
    approach_rate:  float = 0.0
    lateral_drift:  float = 0.0
    threat_score:   float = 0.0


@dataclass
class TrackedObject:
    class_id: int
    centroids: deque = field(default_factory=lambda: deque(maxlen=10))
    areas:     deque = field(default_factory=lambda: deque(maxlen=10))
    last_seen: float = field(default_factory=time.time)


@dataclass
class Alert:
    message:   str
    priority:  int
    label:     str
    zone:      str
    bbox:      Optional[Tuple[int, int, int, int]] = None
    confidence: float = 0.0


# ══════════════════════════════════════════════════════════════════════════════
# CENTROID TRACKER
# ══════════════════════════════════════════════════════════════════════════════

class CentroidTracker:
    def __init__(self, max_disappeared: int = 8, max_distance: float = 90.0):
        self.next_id = 0
        self.objects:     Dict[int, TrackedObject] = {}
        self.disappeared: Dict[int, int]           = {}
        self.max_disappeared = max_disappeared
        self.max_distance    = max_distance

    def _register(self, class_id: int, centroid: Tuple, area: float) -> None:
        obj = TrackedObject(class_id=class_id)
        obj.centroids.append(centroid)
        obj.areas.append(area)
        self.objects[self.next_id]     = obj
        self.disappeared[self.next_id] = 0
        self.next_id += 1

    def _deregister(self, obj_id: int) -> None:
        del self.objects[obj_id]
        del self.disappeared[obj_id]

    def update(self, detections: List[Detection]) -> None:
        for oid in list(self.disappeared):
            self.disappeared[oid] += 1
            if self.disappeared[oid] > self.max_disappeared:
                self._deregister(oid)

        if not detections:
            return

        if not self.objects:
            for d in detections:
                self._register(d.class_id, d.center, d.area_ratio)
            return

        obj_ids   = list(self.objects.keys())
        obj_cents = [list(self.objects[oid].centroids)[-1] for oid in obj_ids]
        det_cents = [d.center for d in detections]

        D = np.zeros((len(obj_cents), len(det_cents)), dtype=np.float32)
        for i, oc in enumerate(obj_cents):
            for j, dc in enumerate(det_cents):
                D[i, j] = np.hypot(oc[0] - dc[0], oc[1] - dc[1])

        used_rows: set = set()
        used_cols: set = set()
        for r in D.min(axis=1).argsort():
            c = int(D[r].argmin())
            if r in used_rows or c in used_cols:
                continue
            if D[r, c] > self.max_distance:
                continue
            if self.objects[obj_ids[r]].class_id != detections[c].class_id:
                continue
            oid = obj_ids[r]
            self.objects[oid].centroids.append(detections[c].center)
            self.objects[oid].areas.append(detections[c].area_ratio)
            self.objects[oid].last_seen = time.time()
            self.disappeared[oid] = 0
            used_rows.add(r)
            used_cols.add(c)

        for r in set(range(len(obj_cents))) - used_rows:
            oid = obj_ids[r]
            if self.disappeared[oid] > self.max_disappeared:
                self._deregister(oid)

        for c in set(range(len(detections))) - used_cols:
            d = detections[c]
            self._register(d.class_id, d.center, d.area_ratio)

        for det in detections:
            match_id = self._find_track(det)
            if match_id is None:
                continue
            approach, lateral = self._compute_velocity(match_id)
            det.approach_rate = approach
            det.lateral_drift = lateral
            if det.is_dynamic:
                det.is_approaching = approach > 0.07

    def _find_track(self, det: Detection) -> Optional[int]:
        best_id   = None
        best_dist = 60.0
        for oid, obj in self.objects.items():
            if obj.class_id != det.class_id:
                continue
            if not obj.centroids:
                continue
            c = obj.centroids[-1]
            d = np.hypot(c[0] - det.center[0], c[1] - det.center[1])
            if d < best_dist:
                best_dist = d
                best_id   = oid
        return best_id

    def _compute_velocity(self, obj_id: int) -> Tuple[float, float]:
        obj = self.objects.get(obj_id)
        if obj is None:
            return 0.0, 0.0
        areas = list(obj.areas)
        cents = list(obj.centroids)
        if len(areas) < 3:
            return 0.0, 0.0
        approach = (areas[-1] - areas[-3]) / max(areas[-3], 1e-4)
        lateral  = cents[-1][0] - cents[-3][0]
        return float(approach), float(lateral)


# ══════════════════════════════════════════════════════════════════════════════
# TRAFFIC LIGHT ANALYZER
# ══════════════════════════════════════════════════════════════════════════════

class TrafficLightAnalyzer:
    _RED_LO1   = np.array([0,   120, 120], np.uint8)
    _RED_HI1   = np.array([10,  255, 255], np.uint8)
    _RED_LO2   = np.array([158, 120, 120], np.uint8)
    _RED_HI2   = np.array([180, 255, 255], np.uint8)
    _GRN_LO    = np.array([38,   60,  60], np.uint8)
    _GRN_HI    = np.array([92,  255, 255], np.uint8)
    _YLW_LO    = np.array([14,  100, 100], np.uint8)
    _YLW_HI    = np.array([36,  255, 255], np.uint8)
    _MIN_PIXELS = 25

    def classify(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> Optional[str]:
        x1, y1, x2, y2 = bbox
        x1 = max(0, x1);  y1 = max(0, y1)
        x2 = min(frame.shape[1], x2); y2 = min(frame.shape[0], y2)
        roi = frame[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        roi = cv2.resize(roi, (roi.shape[1] * 2, roi.shape[0] * 2), interpolation=cv2.INTER_LINEAR)
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        bright = cv2.inRange(hsv, np.array([0, 0, 170]), np.array([180, 255, 255]))
        scores = {
            "red":    cv2.countNonZero((cv2.inRange(hsv, self._RED_LO1, self._RED_HI1) | cv2.inRange(hsv, self._RED_LO2, self._RED_HI2)) & bright),
            "green":  cv2.countNonZero(cv2.inRange(hsv, self._GRN_LO, self._GRN_HI) & bright),
            "yellow": cv2.countNonZero(cv2.inRange(hsv, self._YLW_LO, self._YLW_HI) & bright),
        }
        winner, count = max(scores.items(), key=lambda kv: kv[1])
        return winner if count >= self._MIN_PIXELS else None


# ══════════════════════════════════════════════════════════════════════════════
# ALERT COOLDOWN MANAGER
# ══════════════════════════════════════════════════════════════════════════════

class AlertManager:
    def __init__(self):
        self._ts: Dict[tuple, float] = {}
        self._traffic_ts: float = 0.0

    def can_alert(self, class_id: int, zone: str, proximity: str) -> bool:
        key = (class_id, zone)
        now = time.time()
        cd  = ALERT_COOLDOWN.get(proximity, 6.0)
        if now - self._ts.get(key, 0) >= cd:
            self._ts[key] = now
            return True
        return False

    def can_alert_traffic(self) -> bool:
        now = time.time()
        if now - self._traffic_ts >= ALERT_COOLDOWN["TRAFFIC"]:
            self._traffic_ts = now
            return True
        return False

    def purge_stale(self, max_age: float = 20.0) -> None:
        now = time.time()
        self._ts = {k: v for k, v in self._ts.items() if now - v < max_age}


# ══════════════════════════════════════════════════════════════════════════════
# SPATIAL HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def classify_zone(cx: float) -> str:
    ratio = cx / FRAME_W
    if ratio < 0.40:
        return "left"
    if ratio > 0.60:
        return "right"
    return "center"


def classify_proximity(area_ratio: float) -> Optional[str]:
    if area_ratio >= PROXIMITY_THRESHOLDS["CRITICAL"]:
        return "CRITICAL"
    if area_ratio >= PROXIMITY_THRESHOLDS["HIGH"]:
        return "HIGH"
    if area_ratio >= PROXIMITY_THRESHOLDS["MEDIUM"]:
        return "MEDIUM"
    if area_ratio >= PROXIMITY_THRESHOLDS["LOW"]:
        return "LOW"
    return None


def compute_threat_score(det: Detection) -> float:
    base      = DANGER_WEIGHT.get(det.class_id, 1.0)
    prox_mult = min(det.area_ratio / PROXIMITY_THRESHOLDS["LOW"], 12.0)
    vel_boost = 1.0 + max(det.approach_rate * 4.0, 0.0)
    zone_mult = {"center": 1.4, "left": 1.0, "right": 1.0}.get(det.zone, 1.0)
    return base * prox_mult * vel_boost * zone_mult


# ══════════════════════════════════════════════════════════════════════════════
# MESSAGE BUILDERS
# ══════════════════════════════════════════════════════════════════════════════

def build_scene_message(detections: List[Detection]) -> str:
    """
    Build a concise scene summary from all current detections.
    Groups by zone, ordered by importance.
    """
    if not detections:
        return "Path is clear. Safe to walk forward."

    center = [d for d in detections if d.zone == "center"]
    left   = [d for d in detections if d.zone == "left"]
    right  = [d for d in detections if d.zone == "right"]

    parts = []

    if center:
        center.sort(key=lambda d: d.threat_score, reverse=True)
        parts.append(f"In front: {_describe_group(center)}")

    if left:
        left.sort(key=lambda d: d.threat_score, reverse=True)
        parts.append(f"On your left: {_describe_group(left)}")

    if right:
        right.sort(key=lambda d: d.threat_score, reverse=True)
        parts.append(f"On your right: {_describe_group(right)}")

    return ". ".join(parts) + "."


def _pluralize(word: str) -> str:
    irregular = {"person": "people", "chair": "chairs", "couch": "couches"}
    if word in irregular:
        return irregular[word]
    if word.endswith(("s", "sh", "ch", "x", "z")):
        return word + "es"
    return word + "s"


def _describe_group(dets: List[Detection]) -> str:
    from collections import Counter
    counts = Counter(d.label for d in dets)
    items = []
    for label, count in counts.items():
        same = [d for d in dets if d.label == label]
        closest = max(same, key=lambda d: d.area_ratio)
        if count > 1:
            text = f"{count} {_pluralize(label)}"
        else:
            text = label
        if closest.proximity == "CRITICAL":
            text += ", very close"
        elif closest.is_dynamic and closest.is_approaching:
            text += ", approaching"
        items.append(text)

    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def build_critical_message(det: Detection) -> str:
    direction = {"left": "from the left", "right": "from the right", "center": "straight ahead"}
    return f"Danger! {det.label} approaching {direction.get(det.zone, '')}! Stop!"


# ══════════════════════════════════════════════════════════════════════════════
# MAIN PIPELINE
# ══════════════════════════════════════════════════════════════════════════════

class BlindAidPipeline:

    def __init__(self, model_path: str = "yolov8n.pt", use_fp16: bool = False):
        print("[BlindAid] Loading YOLOv8n …")
        self.model    = YOLO(model_path)
        self.use_fp16 = use_fp16

        dummy = np.zeros((FRAME_H, FRAME_W, 3), np.uint8)
        self.model(dummy, verbose=False)

        self.tracker     = CentroidTracker()
        self.tl_analyzer = TrafficLightAnalyzer()
        self.alert_mgr   = AlertManager()
        self._frame_count = 0
        self._last_purge  = time.time()

        self._last_scene_ts        = time.time()
        self._last_critical_ts     = 0.0
        self._last_path_clear_ts   = 0.0
        self._last_detection_ts    = float('inf')

        self._person_seen_counter = 0
        self._person_lost_counter = 0
        self._last_lost_person_ts = 0.0

        print("[BlindAid] Ready.")

    # ── Pre-processing ────────────────────────────────────────────────────

    def _preprocess(self, frame: np.ndarray) -> np.ndarray:
        if frame.shape[:2] != (FRAME_H, FRAME_W):
            frame = cv2.resize(frame, (FRAME_W, FRAME_H), interpolation=cv2.INTER_LINEAR)
        return frame

    # ── Inference ─────────────────────────────────────────────────────────

    def _infer(self, frame: np.ndarray):
        return self.model(
            frame,
            conf=CONF_THRESHOLD,
            iou=IOU_THRESHOLD,
            classes=MONITORED_CLASSES,
            half=self.use_fp16,
            verbose=False,
        )[0]

    # ── Parse ─────────────────────────────────────────────────────────────

    def _parse(self, result) -> List[Detection]:
        detections: List[Detection] = []
        boxes = result.boxes
        if boxes is None:
            return detections

        for box in boxes:
            cls_id = int(box.cls[0])
            conf   = float(box.conf[0])
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            cx = (x1 + x2) / 2.0
            cy = (y1 + y2) / 2.0
            ar = ((x2 - x1) * (y2 - y1)) / FRAME_AREA
            zone = classify_zone(cx)
            proximity = classify_proximity(ar)
            is_dynamic = cls_id in DYNAMIC_THREATS

            if not is_dynamic and cls_id != TRAFFIC_LIGHT_CLS:
                if ar < STATIC_MIN_AREA:
                    continue

            label = (DYNAMIC_THREATS.get(cls_id) or
                     STATIC_OBSTACLES.get(cls_id) or
                     ("traffic light" if cls_id == TRAFFIC_LIGHT_CLS else "object"))

            detections.append(Detection(
                class_id=cls_id, label=label, confidence=conf,
                bbox=(x1, y1, x2, y2), center=(cx, cy),
                area_ratio=ar, zone=zone, proximity=proximity or "LOW",
                is_dynamic=is_dynamic,
            ))

        return detections

    # ── Track & Enrich ────────────────────────────────────────────────────

    def _enrich(self, detections: List[Detection]) -> List[Detection]:
        self.tracker.update(detections)
        for det in detections:
            det.threat_score = compute_threat_score(det)
        return detections

    # ── Traffic Light Handler ─────────────────────────────────────────────

    def _traffic_lights(self, frame: np.ndarray, detections: List[Detection]) -> Optional[Alert]:
        tl_dets = [d for d in detections if d.class_id == TRAFFIC_LIGHT_CLS]
        if not tl_dets:
            return None
        tl_dets.sort(key=lambda d: d.area_ratio, reverse=True)
        tl = tl_dets[0]
        color = self.tl_analyzer.classify(frame, tl.bbox)
        if color is None:
            return None
        if self.alert_mgr.can_alert_traffic():
            return Alert(
                message=_TL_MESSAGES.get(color, "Traffic light ahead."),
                priority=2, label="traffic light", zone=tl.zone,
                bbox=tl.bbox, confidence=tl.confidence,
            )
        return None

    # ── Critical Threat Interrupt ─────────────────────────────────────────

    def _critical_threat(self, detections: List[Detection]) -> Optional[Alert]:
        """Immediate interrupt for a fast-approaching vehicle coming straight at the user."""
        now = time.time()
        if now - self._last_critical_ts < CRITICAL_COOLDOWN:
            return None

        for det in detections:
            if (det.class_id in VEHICLE_CLASSES and det.zone == "center"
                    and det.proximity == "CRITICAL" and det.is_approaching):
                self._last_critical_ts = now
                return Alert(
                    message=build_critical_message(det),
                    priority=1, label=det.label, zone=det.zone,
                    bbox=det.bbox, confidence=det.confidence,
                )
        return None

    # ── Scene Summary Handler ─────────────────────────────────────────────

    def _build_scene_alert(self, detections: List[Detection]) -> Optional[Alert]:
        now = time.time()

        # Filter out traffic lights (handled separately in _traffic_lights)
        scene_dets = [d for d in detections if d.class_id != TRAFFIC_LIGHT_CLS]

        if not scene_dets:
            if now - self._last_detection_ts < 0.5:
                return None
            if now - self._last_path_clear_ts < PATH_CLEAR_COOLDOWN:
                return None
            self._last_path_clear_ts = now
            return Alert(
                message="Path is clear. Safe to walk forward.",
                priority=4, label="scene", zone="center",
            )

        message = build_scene_message(scene_dets)

        scene_dets.sort(key=lambda d: d.threat_score, reverse=True)
        top = scene_dets[0]

        return Alert(
            message=message, priority=4, label="scene",
            zone=top.zone, bbox=top.bbox, confidence=top.confidence,
        )

    # ── Lost Companion ────────────────────────────────────────────────────

    def _lost_companion(self, detections: List[Detection]) -> Optional[Alert]:
        person_in_frame = any(d.class_id == 0 for d in detections)

        if person_in_frame:
            self._person_seen_counter += 1
            self._person_lost_counter = 0
            return None

        if self._person_seen_counter >= PERSON_MIN_SEEN_FRAMES:
            self._person_lost_counter += 1
            if (self._person_lost_counter >= PERSON_LOST_FRAMES and
                    time.time() - self._last_lost_person_ts >= 20):
                self._last_lost_person_ts = time.time()
                self._person_seen_counter = 0
                self._person_lost_counter = 0
                return Alert(
                    message="Person left your side.",
                    priority=2, label="person", zone="center",
                )
        else:
            self._person_seen_counter = 0
            self._person_lost_counter = 0

        return None

    # ── Main Entry Point ──────────────────────────────────────────────────

    def process(self, frame: np.ndarray) -> Optional[dict]:
        """
        Process a single camera frame.

        Returns
        -------
        dict | None
            {
              "type":       "alert",
              "message":    "In front: person. On your right: chair.",
              "priority":   4,
              "object":     "scene",
              "zone":       "center",
              "bbox":       [x1, y1, x2, y2],
              "confidence": 0.87,
              "bboxes":     [{"bbox": [x1,y1,x2,y2], "label": "person", "confidence": 0.92}, ...],
              "latency_ms": 24.7
            }
        """
        t0 = time.monotonic()
        self._frame_count += 1

        frame = self._preprocess(frame)
        result = self._infer(frame)
        detections = self._parse(result)
        detections = self._enrich(detections)

        # Track when any non-traffic-light object was last seen
        if any(d.class_id != TRAFFIC_LIGHT_CLS for d in detections):
            self._last_detection_ts = time.time()

        all_alerts: List[Alert] = []

        # 1. Critical threats — immediate interrupt, resets scene timer
        crit = self._critical_threat(detections)
        if crit:
            self._last_scene_ts = time.time()
            all_alerts.append(crit)

        # 2. Traffic lights — immediate
        tl = self._traffic_lights(frame, detections)
        if tl:
            all_alerts.append(tl)

        # 3. Lost companion — immediate
        lp = self._lost_companion(detections)
        if lp:
            all_alerts.append(lp)

        # 4. Scene summary — every SCENE_WINDOW_SEC seconds
        now = time.time()
        if now - self._last_scene_ts >= SCENE_WINDOW_SEC:
            scene = self._build_scene_alert(detections)
            if scene:
                all_alerts.append(scene)
            self._last_scene_ts = now

        # Periodic maintenance
        if time.time() - self._last_purge > 30:
            self.alert_mgr.purge_stale()
            self._last_purge = time.time()

        if not all_alerts:
            return None

        all_alerts.sort(key=lambda a: a.priority)
        top = all_alerts[0]

        return {
            "type":       "alert",
            "message":    top.message,
            "priority":   top.priority,
            "object":     top.label,
            "zone":       top.zone,
            "bbox":       top.bbox,
            "confidence": round(top.confidence, 2),
            "bboxes": [
                {
                    "bbox":  list(d.bbox),
                    "label": d.label,
                    "confidence": round(d.confidence, 2),
                }
                for d in detections
            ],
            "latency_ms": round((time.monotonic() - t0) * 1000, 1),
        }
