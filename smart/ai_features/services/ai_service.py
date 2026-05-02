import pytesseract
from PIL import Image
from ultralytics import YOLO
import io

# Load YOLOv8n (Nano) - It's small (~6MB) and fast
# It will download automatically on the first run
object_model = YOLO('yolov8n.pt')

def describe_image(image_bytes):
    img = Image.open(io.BytesIO(image_bytes))
    results = object_model(img)
    
    # Extract labels and build a simple description
    detected_objects = []
    for r in results:
        for c in r.boxes.cls:
            detected_objects.append(object_model.names[int(c)])
    
    if not detected_objects:
        return "I couldn't identify any specific objects in this view."
    
    unique_objects = set(detected_objects)
    return f"I can see: {', '.join(unique_objects)}."

def read_text_from_image(image_bytes):
    img = Image.open(io.BytesIO(image_bytes))
    # Basic OCR call
    text = pytesseract.image_to_string(img)
    return text.strip() if text.strip() else "No readable text found."
