from PIL import Image
import io
import os
from datetime import datetime

object_model = None

DANGER_KEYWORDS = {'stairs', 'fire', 'smoke', 'car', 'vehicle', 'traffic', 'bicycle', 'motorcycle', 'bus', 'truck', 'dog', 'cat', 'person', 'crowd'}
CRITICAL_KEYWORDS = {'fire', 'smoke'}

def _load_yolo_model():
    global object_model
    if object_model is None:
        from ultralytics import YOLO
        object_model = YOLO('yolov8n.pt')
    return object_model

def describe_image(image_bytes):
    model = _load_yolo_model()
    img = Image.open(io.BytesIO(image_bytes))
    results = model(img)
    
    detected_objects = []
    for r in results:
        for c in r.boxes.cls:
            detected_objects.append(model.names[int(c)])
            
    if not detected_objects:
        return "I couldn't identify any specific objects.", 'safe', []

    unique_objects = set(detected_objects)
    description = f"I can see: {', '.join(unique_objects)}."
    threat_level = 'critical' if unique_objects & CRITICAL_KEYWORDS else 'danger' if unique_objects & DANGER_KEYWORDS else 'safe'
                   
    return description, threat_level, list(unique_objects)


def analyze_communication_cues(image_bytes):
    """Analyze if someone is trying to communicate with the user"""
    model = _load_yolo_model()
    img = Image.open(io.BytesIO(image_bytes))
    results = model(img)

    person_boxes = []
    phone_boxes = []

    for r in results:
        for box, cls in zip(r.boxes.xyxy, r.boxes.cls):
            cls_id = int(cls)
            if cls_id == 0:
                person_boxes.append(box.tolist())
            elif cls_id == 67:
                phone_boxes.append(box.tolist())

    img_w, img_h = img.size

    if not person_boxes:
        return {
            "person_count": 0,
            "person_nearby": False,
            "person_position": None,
            "person_holding_phone": False,
            "description": "No one is nearby."
        }

    # Analyze the closest/largest person in frame
    closest = max(person_boxes, key=lambda b: (b[2]-b[0])*(b[3]-b[1]))
    x1, y1, x2, y2 = closest
    p_center_x = (x1 + x2) / 2
    p_width = x2 - x1
    p_height = y2 - y1

    rel_x = p_center_x / img_w
    if rel_x < 0.33:
        position = "on your left"
    elif rel_x > 0.67:
        position = "on your right"
    else:
        position = "in front of you"

    box_area = p_width * p_height
    img_area = img_w * img_h
    area_ratio = box_area / img_area

    if area_ratio > 0.15:
        proximity = "close"
        person_nearby = True
    elif area_ratio > 0.05:
        proximity = "a few meters away"
        person_nearby = True
    else:
        proximity = "far"
        person_nearby = False

    person_holding_phone = False
    for phone_box in phone_boxes:
        px1, py1, px2, py2 = phone_box
        if (px1 < x2 and px2 > x1 and py1 < y2 and py2 > y1):
            person_holding_phone = True
            break

    total_people = len(person_boxes)

    parts = []
    if total_people == 1:
        parts.append(f"There is one person {position}, {proximity}.")
    elif total_people == 2:
        parts.append(f"There are two people. One is {position}, {proximity}.")
    else:
        other_count = total_people - 1
        parts.append(f"There are {total_people} people. One is {position}, {proximity}, and {other_count} others.")

    if person_holding_phone:
        parts.append("They are holding a phone.")

    description = " ".join(parts)

    return {
        "person_count": total_people,
        "person_nearby": person_nearby,
        "person_position": position,
        "person_holding_phone": person_holding_phone,
        "description": description
    }

def analyze_nearest_object(image_bytes):
    """Find the closest/largest object in frame and describe it."""
    model = _load_yolo_model()
    img = Image.open(io.BytesIO(image_bytes))
    results = model(img)

    all_boxes = []
    for r in results:
        for box, cls in zip(r.boxes.xyxy, r.boxes.cls):
            cls_id = int(cls)
            label = model.names[cls_id]
            x1, y1, x2, y2 = box.tolist()
            area = (x2 - x1) * (y2 - y1)
            cx = (x1 + x2) / 2
            all_boxes.append((area, label, cls_id, x1, y1, x2, y2, cx))

    if not all_boxes:
        return {
            "object": None,
            "description": "No objects detected in frame.",
        }

    # Largest (closest) object wins
    all_boxes.sort(key=lambda b: b[0], reverse=True)
    area, label, cls_id, x1, y1, x2, y2, cx = all_boxes[0]

    img_w, img_h = img.size
    rel_x = cx / img_w
    if rel_x < 0.33:
        zone = "left"
    elif rel_x > 0.67:
        zone = "right"
    else:
        zone = "center"

    area_ratio = area / (img_w * img_h)
    if area_ratio > 0.15:
        prox = "very close"
        meters = "1-2"
    elif area_ratio > 0.05:
        prox = "a few meters away"
        meters = "3-5"
    else:
        prox = "in the distance"
        meters = "6+"

    dynamic = cls_id in {0, 1, 2, 3, 5, 6, 7, 15, 16, 17}

    parts = [f"{label}, {zone}, {prox}."]
    if dynamic:
        parts.append("Moving object.")
    description = " ".join(parts)

    return {
        "object": label,
        "zone": zone,
        "proximity": prox,
        "distance_m": meters,
        "is_dynamic": dynamic,
        "description": description,
    }


def evaluate_ai_emergency(description, threat_level, user_id):
    if threat_level not in ('danger', 'critical'):
        return None
        
    from locations.models import LocationLog
    from emergency.models import Incident
    from users.models import User
    
    latest_log = LocationLog.objects(user_id=user_id).order_by('-timestamp').first()
    user = User.objects(id=user_id).first()
    parent_id = None
    
    if user:
        parents = User.objects(linked_dependents=user.email)
        parent_id = str(parents[0].id) if parents else None

    if not latest_log or not parent_id:
        return None

    alert = Incident(
        user_id=user_id,
        parent_id=parent_id,
        type='automatic',
        ai_perception=description,
        message=f"AI detected potential danger: {description}",
        location=latest_log.point,
        status='active',
    )
    alert.save()
    return alert