import asyncio
import json
import os

import websockets


AI_SERVICE_WS_URL = os.getenv(
    "AI_SERVICE_WS_URL",
 #  "ws://192.168.1.107:8001/ws/ingest/",
    "ws://192.168.1.138:8001/ws/ingest/",
)


class AIServiceClient:
    """
    Persistent WebSocket client connecting Django -> AI service.

    - run_forever(): keeps connection alive
    - listen_loop(callback): receives AI responses and routes them to Django groups
    - send(data): sends frame JSON to AI service
    """

    def __init__(self, url: str = AI_SERVICE_WS_URL):
        self.url = url
        self.websocket = None
        self._connected = False
        self._connect_lock = asyncio.Lock()

    async def connect(self):
        async with self._connect_lock:
            if self._connected and self.websocket is not None:
                return

            try:
                self.websocket = await websockets.connect(
                    self.url,
                    max_size=8 * 1024 * 1024,
                    ping_interval=20,
                    ping_timeout=20,
                )
                self._connected = True
                print(f"[Django WS] Connected to AI service at {self.url}")
            except Exception as e:
                print(f"[Django WS] Connection failed: {e}")
                self._connected = False
                self.websocket = None

    async def run_forever(self):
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

    async def listen_loop(self, callback):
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
