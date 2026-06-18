import asyncio
import json
from typing import Set

from fastapi import WebSocket, WebSocketDisconnect


class AlertDispatcher:
    """Manages WebSocket connections for alert delivery to frontend clients."""

    def __init__(self):
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def register(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self._connections.add(ws)

    async def unregister(self, ws: WebSocket):
        async with self._lock:
            self._connections.discard(ws)

    async def broadcast(self, payload: dict):
        dead: list[WebSocket] = []
        async with self._lock:
            for ws in self._connections:
                try:
                    await ws.send_text(json.dumps(payload))
                except (WebSocketDisconnect, RuntimeError):
                    dead.append(ws)
            for ws in dead:
                self._connections.discard(ws)

    @property
    def client_count(self) -> int:
        return len(self._connections)
