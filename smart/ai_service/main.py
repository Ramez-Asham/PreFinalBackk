from fastapi import FastAPI, File, UploadFile
from PIL import Image
from fastapi.responses import JSONResponse
from ultralytics import YOLO
import cv2
import numpy as np
import io

app = FastAPI(title="YOLOv8 AI Service")

# تحميل النموذج بمجرد تشغيل الحاوية (موجود في نفس المجلد)
model = YOLO("yolov8n.pt")

@app.get("/")
def read_root():
    return {"message": "AI Service is running!"}

@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    try:
        # 1. قراءة محتوى الصورة القادمة من الطلب
        request_object_content = await file.read()
        
        # 2. تحويل البايتات إلى مصفوفة صور يفهمها OpenCV
        image = Image.open(io.BytesIO(request_object_content))
        img_np = np.frombuffer(request_object_content, dtype=np.uint8)
        img = cv2.imdecode(img_np, cv2.IMREAD_COLOR)
        
        # 3. تشغيل نموذج YOLOv8 على الصورة
        results = model(img)
        
        # 4. استخراج البيانات (الإحداثيات، الثقة، اسم الكائن)
        detections = []
        for result in results:
            boxes = result.boxes
            for box in boxes:
                # الحصول على الإحداثيات [x1, y1, x2, y2]
                xyxy = box.xyxy[0].tolist()
                # نسبة الثقة (Confidence)
                conf = float(box.conf[0])
                # رقم الفئة (Class ID) والاسم الخاص بها
                cls_id = int(box.cls[0])
                cls_name = model.names[cls_id]
                
                detections.append({
                    "bbox": xyxy,
                    "confidence": conf,
                    "class_id": cls_id,
                    "class_name": cls_name
                })
        
        # إرجاع النتائج لـ Django
        return JSONResponse(status_code=200, content={"detections": detections})
        
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})