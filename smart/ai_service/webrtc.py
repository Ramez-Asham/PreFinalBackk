import asyncio
import json
import logging
import time
import uuid
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, UploadFile, File
from pydantic import BaseModel
from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack

from ws_dispatcher import AlertDispatcher
from blind_aid_pipeline import BlindAidPipeline

logger = logging.getLogger("smart.webrtc")

router = APIRouter()
pcs: set[RTCPeerConnection] = set()
alert_dispatcher = AlertDispatcher()

# Shared snapshot — updated on every incoming WebRTC frame so the voice
# assistant can grab it without touching the per-session consumer queue.
latest_frame: Optional[np.ndarray] = None

# Initialize the new pipeline globally
# use_fp16=False for general compatibility on CPUs.
pipeline = BlindAidPipeline(model_path="yolov8n.pt", use_fp16=False)


class OfferPayload(BaseModel):
    sdp: str
    type: str


class FrameConsumer:
    def __init__(self):
        self._latest: Optional[np.ndarray] = None
        self._event = asyncio.Event()
        self._lock = asyncio.Lock()

    async def push(self, frame: np.ndarray):
        async with self._lock:
            self._latest = frame
            self._event.set()

    async def pop(self) -> np.ndarray:
        while True:
            await self._event.wait()
            async with self._lock:
                frame = self._latest
                self._latest = None
                self._event.clear()
            if frame is not None:
                return frame


async def ai_processing_loop(
    consumer: FrameConsumer,
    session_id: str,
):
    while True:
        try:
            frame = await consumer.pop()
            
            # Run the entire pipeline in a background thread
            alert_json = await asyncio.to_thread(pipeline.process, frame)
            
            if alert_json:
                logger.info(
                    "ALERT dispatched: priority=%s object=%s zone=%s msg=%s",
                    alert_json.get("priority"),
                    alert_json.get("object"),
                    alert_json.get("zone"),
                    alert_json.get("message"),
                )
                await alert_dispatcher.broadcast(alert_json)

        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.exception("AI Loop error")


@router.post("/offer")
async def offer(payload: OfferPayload):
    pc = RTCPeerConnection()
    pc_id = str(uuid.uuid4())
    session_id = pc_id
    pcs.add(pc)

    consumer = FrameConsumer()

    @pc.on("track")
    async def on_track(track: MediaStreamTrack):
        if track.kind != "video":
            return

        logger.info("Video track received (pc=%s)", pc_id)

        loop_task = asyncio.create_task(
            ai_processing_loop(consumer, session_id)
        )

        while True:
            try:
                av_frame = await track.recv()
                img = av_frame.to_ndarray(format="bgr24")
                global latest_frame
                latest_frame = img
                await consumer.push(img)
            except Exception:
                break

        loop_task.cancel()
        logger.info("Video track ended (pc=%s)", pc_id)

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


@router.post("/detect")
async def detect(file: UploadFile = File(...)):
    """Debug endpoint — upload an image, get pipeline output back as JSON."""
    contents = await file.read()
    buf = np.frombuffer(contents, dtype=np.uint8)
    frame = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if frame is None:
        return {"error": "Could not decode image"}

    alert_json = await asyncio.to_thread(pipeline.process, frame)
    
    if alert_json:
        return {"alerts": [alert_json]}
    else:
        return {"alerts": []}


@router.get("/health")
async def health():
    return {
        "status": "ok",
        "active_connections": len(pcs),
        "alert_clients": alert_dispatcher.client_count,
    }
