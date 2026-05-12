# import pytesseract
# from PIL import Image
# from ultralytics import YOLO
# import io
# from datetime import datetime

# # Load YOLOv8n (Nano) - It's small (~6MB) and fast
# object_model = YOLO('yolov8n.pt')

# DANGER_KEYWORDS = {
#     'stairs', 'fire', 'smoke', 'car', 'vehicle', 'traffic',
#     'bicycle', 'motorcycle', 'bus', 'truck', 'dog', 'cat',
#     'person', 'crowd',
# }

# CRITICAL_KEYWORDS = {
#     'fire', 'smoke',
# }


# def describe_image(image_bytes):
#     img = Image.open(io.BytesIO(image_bytes))
#     results = object_model(img)

#     detected_objects = []
#     for r in results:
#         for c in r.boxes.cls:
#             detected_objects.append(object_model.names[int(c)])

#     if not detected_objects:
#         return "I couldn't identify any specific objects in this view.", 'safe', detected_objects

#     unique_objects = set(detected_objects)
#     description = f"I can see: {', '.join(unique_objects)}."

#     threat_level = 'critical' if unique_objects & CRITICAL_KEYWORDS else \
#                    'danger' if unique_objects & DANGER_KEYWORDS else 'safe'

#     return description, threat_level, list(unique_objects)


# def read_text_from_image(image_bytes):
#     img = Image.open(io.BytesIO(image_bytes))
#     text = pytesseract.image_to_string(img)
#     return text.strip() if text.strip() else "No readable text found."


# def evaluate_ai_emergency(description, threat_level, user_id):
#     """
#     Called after describe_image(). If threat_level is 'danger' or 'critical',
#     fetches the user's latest location from Atlas and creates an Incident.
#     """
#     if threat_level not in ('danger', 'critical'):
#         return None

#     from locations.models import LocationLog
#     from emergency.models import Incident
#     from users.models import User

#     latest_log = LocationLog.objects(user_id=user_id).order_by('-timestamp').first()

#     user = User.objects(id=user_id).first()
#     parent_id = None
#     if user:
#         parents = User.objects(linked_dependents=user.email)
#         parent_id = str(parents[0].id) if parents else None

#     if not latest_log or not parent_id:
#         print(f"[AI Emergency] Cannot create alert: location={latest_log}, parent={parent_id}")
#         return None

#     coords = latest_log.point.get('coordinates', [0, 0])

#     alert = Incident(
#         user_id=user_id,
#         parent_id=parent_id,
#         type='automatic',
#         ai_perception=description,
#         message=f"AI detected potential danger: {description}",
#         location=latest_log.point,
#         status='active',
#     )
#     alert.save()

#     from shared.utils import send_push_notification
#     send_push_notification(
#         parent_id=parent_id,
#         title="AI Emergency Alert",
#         body=f"AI detected: {description}",
#         data={
#             "alert_id": str(alert.id),
#             "type": "ai_emergency",
#             "lat": str(coords[1]),
#             "lon": str(coords[0]),
#         }
#     )

#     print(f"[AI Emergency] Incident created: {alert.id}")
#     return alert
