import asyncio
import json
import os

import websockets

AI_SERVICE_WS_URL = os.getenv(
    "AI_SERVICE_WS_URL",
    "ws://127.0.0.1:8001/ws/ingest/",
)


class AIServiceClient:
    """
    Persistent WebSocket client that connects FROM Django TO the AI service.

    - run_forever()  → background task: keeps the connection alive
    - listen_loop()  → background task: receives AI responses and routes them
                       via the provided callback into channel_layer groups
    - send()         → sends a frame to the AI service for inference
    """

    def __init__(self, url: str = AI_SERVICE_WS_URL):
        self.url = url
        self.websocket = None
        self._connected = False

    # ── connection management ──────────────────────────────────────────

    async def connect(self):
        try:
            self.websocket = await websockets.connect(self.url)
            self._connected = True
            print(f"[Django WS] Connected to AI service at {self.url}")
        except Exception as e:
            print(f"[Django WS] Connection failed: {e}")
            self._connected = False
            self.websocket = None

    async def run_forever(self):
        """Loop: reconnect on failure, sleep 5 s between attempts."""
        while True:
            if not self._connected:
                print("[Django WS] Attempting to connect to AI service...")
                await self.connect()
            await asyncio.sleep(5)

    async def close(self):
        self._connected = False
        if self.websocket:
            try:
                await self.websocket.close()
            except Exception:
                pass
            self.websocket = None
        print("[Django WS] Connection closed")

    # ── send frames → AI service ──────────────────────────────────────

    async def send(self, data: dict):
        if not self._connected or self.websocket is None:
            raise ConnectionError("[Django WS] Not connected to AI service")
        try:
            await self.websocket.send(json.dumps(data))
        except Exception as e:
            print(f"[Django WS] Send failed: {e}")
            self._connected = False
            self.websocket = None
            raise

    # ── receive responses ← AI service ─────────────────────────────────

    async def listen_loop(self, callback):
        """
        Background task: receives every message from the AI service
        and hands it to *callback* (a callable that accepts the parsed dict).

        The callback is provided by asgi.py and pushes into channel-layer
        groups by session_id.
        """
        while True:
            if not self._connected or self.websocket is None:
                await asyncio.sleep(1)
                continue
            try:
                raw = await self.websocket.recv()
                data = json.loads(raw)
                await callback(data)
            except websockets.ConnectionClosed:
                print("[Django WS] Connection closed by AI service")
                self._connected = False
                self.websocket = None
            except json.JSONDecodeError as e:
                print(f"[Django WS] Invalid JSON: {e}")
            except Exception as e:
                print(f"[Django WS] Listen error: {e}")
                self._connected = False
                self.websocket = None


ws_client = AIServiceClient()
