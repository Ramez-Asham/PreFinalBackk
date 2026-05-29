# # ai_service/main.py
# import base64
# import json

# import cv2
# import numpy as np
# from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
# from fastapi.responses import JSONResponse

# from inference import get_model
# from webrtc import router as webrtc_router

# app = FastAPI(title="YOLOv8 AI Service")

# model = get_model()
# app.include_router(webrtc_router)


# @app.get("/")
# def read_root():
#     return {"message": "AI Service is running!"}


# @app.websocket("/ws/ingest/")
# async def ingest(websocket: WebSocket):
#     await websocket.accept()
#     print("[Ingest] Django connected")

#     try:
#         while True:
#             raw = await websocket.receive_text()

#             try:
#                 data = json.loads(raw)
#             except json.JSONDecodeError as e:
#                 print(f"[Ingest] Invalid JSON: {e}")
#                 continue

#             if data.get("type") != "frame":
#                 continue

#             session_id = data.get("session_id")
#             image_b64 = data.get("image")

#             if not image_b64 or not session_id:
#                 print("[Ingest] Missing image or session_id — skipping")
#                 continue

#             # Decode base64 image
#             try:
#                 img_bytes = base64.b64decode(image_b64)
#                 img_np = np.frombuffer(img_bytes, dtype=np.uint8)
#                 img = cv2.imdecode(img_np, cv2.IMREAD_COLOR)
#             except Exception as e:
#                 print(f"[Ingest] Image decode error: {e}")
#                 continue

#             if img is None:
#                 print("[Ingest] Decoded image is None — skipping")
#                 continue

#             # Run YOLO inference
#             try:
#                 results = model(img)
#             except Exception as e:
#                 print(f"[Ingest] Inference error: {e}")
#                 continue

#             # Build alert message from detections above 30% confidence
#             detections = []
#             for result in results:
#                 for box in result.boxes:
#                     conf = float(box.conf[0])
#                     if conf >= 0.3:
#                         cls_name = model.names[int(box.cls[0])]
#                         detections.append(cls_name)

#             # message = "Detected: " + ", ".join(set(detections)) if detections else ""
#             # print(f"[Ingest] Responding — session: {session_id} — '{message}'")

#             # await websocket.send_text(json.dumps({
#             #     "type": "alert",
#             #     "session_id": session_id,
#             #     "message": message,
#             # }))
#             message = "Detected: " + ", ".join(set(detections)) if detections else "No objects detected"

#             if True:
#                 await websocket.send_text(json.dumps({
#                     "type": "alert",
#                     "session_id": session_id,
#                     "message": message,
#                 }))

#     except WebSocketDisconnect:
#         print("[Ingest] Django disconnected")
#     except Exception as e:
#         print(f"[Ingest] Unexpected error: {e}")


# @app.post("/predict")
# async def predict(file: UploadFile = File(...)):
#     try:
#         request_object_content = await file.read()
#         img_np = np.frombuffer(request_object_content, dtype=np.uint8)
#         img = cv2.imdecode(img_np, cv2.IMREAD_COLOR)
#         results = model(img)

#         detections = []
#         for result in results:
#             for box in result.boxes:
#                 detections.append({
#                     "bbox": box.xyxy[0].tolist(),
#                     "confidence": float(box.conf[0]),
#                     "class_id": int(box.cls[0]),
#                     "class_name": model.names[int(box.cls[0])],
#                 })

#         return JSONResponse(status_code=200, content={"detections": detections})

#     except Exception as e:
#         return JSONResponse(status_code=500, content={"error": str(e)})

# ai_service/main.py
import base64
import json

import cv2
import numpy as np
from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from inference import get_model
from webrtc import router as webrtc_router

app = FastAPI(title="YOLOv8 AI Service")

model = get_model()
app.include_router(webrtc_router)


@app.get("/")
def read_root():
    return {"message": "AI Service is running!"}


@app.websocket("/ws/ingest/")
async def ingest(websocket: WebSocket):
    await websocket.accept()
    print("[Ingest] Django connected")

    try:
        while True:
            raw = await websocket.receive_text()

            try:
                data = json.loads(raw)
            except json.JSONDecodeError as e:
                print(f"[Ingest] Invalid JSON: {e}")
                continue

            if data.get("type") != "frame":
                continue

            session_id = data.get("session_id")
            image_b64 = data.get("image")

            if not image_b64 or not session_id:
                print("[Ingest] Missing image or session_id — skipping")
                continue

            # Decode base64 image
            try:
                img_bytes = base64.b64decode(image_b64)
                img_np = np.frombuffer(img_bytes, dtype=np.uint8)
                img = cv2.imdecode(img_np, cv2.IMREAD_COLOR)
            except Exception as e:
                print(f"[Ingest] Image decode error: {e}")
                continue

            if img is None:
                print("[Ingest] Decoded image is None — skipping")
                continue

            # Run YOLO inference
            try:
                results = model(img)
            except Exception as e:
                print(f"[Ingest] Inference error: {e}")
                continue

            # DEBUG: print raw scores to confirm what YOLO sees.
            # Remove these lines once detections are confirmed working.
            for result in results:
                for box in result.boxes:
                    cls_name = model.names[int(box.cls[0])]
                    conf = float(box.conf[0])
                    print(f"[Ingest] Raw detection: {cls_name} @ {conf:.2f}")

            # Build alert message from detections above 35% confidence.
            # Threshold lowered from 0.5 — compressed JPEG frames (quality=0.6)
            # introduce artifacts that push genuine detections just below 0.5.
            detections = []
            for result in results:
                for box in result.boxes:
                    conf = float(box.conf[0])
                    if conf >= 0.35:
                        cls_name = model.names[int(box.cls[0])]
                        detections.append(cls_name)

            print(f"[Ingest] session: {session_id} — {detections if detections else 'no detections'}")

            # Don't send anything when nothing is detected — avoids a useless
            # round-trip since consumers.py silently drops empty messages anyway.
            if not detections:
                continue

            message = "Detected: " + ", ".join(set(detections))
            await websocket.send_text(json.dumps({
                "type": "alert",
                "session_id": session_id,
                "message": message,
            }))

    except WebSocketDisconnect:
        print("[Ingest] Django disconnected")
    except Exception as e:
        print(f"[Ingest] Unexpected error: {e}")


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    try:
        request_object_content = await file.read()
        img_np = np.frombuffer(request_object_content, dtype=np.uint8)
        img = cv2.imdecode(img_np, cv2.IMREAD_COLOR)
        results = model(img)

        detections = []
        for result in results:
            for box in result.boxes:
                detections.append({
                    "bbox": box.xyxy[0].tolist(),
                    "confidence": float(box.conf[0]),
                    "class_id": int(box.cls[0]),
                    "class_name": model.names[int(box.cls[0])],
                })

        return JSONResponse(status_code=200, content={"detections": detections})

    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})
