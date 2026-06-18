import asyncio
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

# Load the shared .env from the parent smart/ directory
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from webrtc import router as webrtc_router, alert_dispatcher
from assistant_ws import assistant_endpoint

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
)
logging.getLogger("smart.webrtc").setLevel(logging.DEBUG)
logging.getLogger("aiortc").setLevel(logging.WARNING)

app = FastAPI(title="SmartAid AI Service - Split Transport")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(webrtc_router)


@app.on_event("startup")
async def startup():
    print("[Startup] SmartAid AI Service is ready.")


@app.get("/")
async def root():
    return {"message": "SmartAid AI Service (Split-Transport: WebRTC + WS Alerts)"}


@app.websocket("/ws/assistant/")
async def assistant_ws_route(ws: WebSocket):
    """Bidirectional voice-query channel: receives audio, returns Gemini answers."""
    await assistant_endpoint(ws)


@app.websocket("/ws/alerts/")
async def alerts_endpoint(ws: WebSocket):
    """Dedicated WebSocket for pushing JSON alert text downstream to the app."""
    await alert_dispatcher.register(ws)
    print(f"[Alerts] Client connected ({alert_dispatcher.client_count} total)")

    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await alert_dispatcher.unregister(ws)
        print(f"[Alerts] Client disconnected ({alert_dispatcher.client_count} total)")
