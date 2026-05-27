from PIL import Image
import io
import os
from datetime import datetime
from .ocr_engine import SmartAidOCR 

object_model = None
ocr_engine = None

DANGER_KEYWORDS = {'stairs', 'fire', 'smoke', 'car', 'vehicle', 'traffic', 'bicycle', 'motorcycle', 'bus', 'truck', 'dog', 'cat', 'person', 'crowd'}
CRITICAL_KEYWORDS = {'fire', 'smoke'}

def _load_yolo_model():
    global object_model
    if object_model is None:
        from ultralytics import YOLO
        object_model = YOLO('yolov8n.pt')
    return object_model

def _load_ocr_engine():
    global ocr_engine
    if ocr_engine is None:
        ocr_engine = SmartAidOCR()
    return ocr_engine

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

def read_text_from_image(image_bytes):
    engine = _load_ocr_engine()
    temp_path = f"temp_ocr_{datetime.now().timestamp()}.jpg"
    
    with open(temp_path, "wb") as f:
        f.write(image_bytes)

    try:
        results = engine.process(temp_path)
        if os.path.exists(temp_path):
            os.remove(temp_path)
            
        if isinstance(results, list):
            # دمج الأسطر بنقطة لتسهيل القراءة على الـ Front-end
            return ". ".join(results)
        return str(results)

    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        print(f"--- [AI Error] OCR Failed: {e} ---")
        raise e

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
        from mongoengine import Q
        parents = User.objects(Q(linked_dependents=user.email) | Q(linked_parents=user.email))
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