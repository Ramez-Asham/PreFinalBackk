# ai_service/webrtc.py
import uuid

from fastapi import APIRouter
from pydantic import BaseModel
from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack

from inference import get_model

router = APIRouter()
pcs = set()
FRAME_SKIP = 3


class OfferPayload(BaseModel):
    sdp: str
    type: str
    session_id: str = ""


@router.post("/offer")
async def offer(payload: OfferPayload):
    pc = RTCPeerConnection()
    pc_id = str(uuid.uuid4())
    session_id = payload.session_id or pc_id
    pcs.add(pc)

    @pc.on("track")
    async def on_track(track: MediaStreamTrack):
        if track.kind != "video":
            return

        model = get_model()
        frame_count = 0

        while True:
            try:
                frame = await track.recv()
                frame_count += 1
                if frame_count % FRAME_SKIP != 0:
                    continue

                img = frame.to_ndarray(format="bgr24")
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

                print(f"[WebRTC] Detections for {session_id}: {detections}")

            except Exception as e:
                print(f"[WebRTC] Frame processing error: {e}")
                break

    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        print(f"[WebRTC] {pc_id} state: {pc.connectionState}")
        if pc.connectionState in ("failed", "closed", "disconnected"):
            pcs.discard(pc)

    await pc.setRemoteDescription(
        RTCSessionDescription(sdp=payload.sdp, type=payload.type)
    )

    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return {
        "sdp": pc.localDescription.sdp,
        "type": pc.localDescription.type,
        "pc_id": pc_id,
        "session_id": session_id,
    }