import json
import uuid

from channels.generic.websocket import AsyncWebsocketConsumer

from .ws_client import ws_client


class AIIngestConsumer(AsyncWebsocketConsumer):
    """
    Alternative ingress: an external service (e.g. AI) can push results
    directly here.  Only broadcasts to the session group — no AI logic.
    """

    async def connect(self):
        await self.accept()

    async def disconnect(self, close_code):
        pass

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data)
        except (json.JSONDecodeError, TypeError):
            return

        session_id = data.get("session_id")
        if not session_id:
            return

        await self.channel_layer.group_send(
            f"session_{session_id}",
            {"type": "ai_result", "data": data},
        )


class AlertsConsumer(AsyncWebsocketConsumer):
    """
    Connected to by the React Native frontend at /ws/alerts/.

    Flow:
      1. Frontend connects → server assigns session_id
      2. Frontend sends {"type":"frame","image":"<base64>"}
      3. Server tags with session_id → ws_client.send() → AI service
      4. AI service responds → ws_client.listen_loop() →
         channel_layer.group_send(session_{id}) →
         AlertsConsumer.ai_result() → frontend
    """

    async def connect(self):
        self.session_id = str(uuid.uuid4())
        self.group_name = f"session_{self.session_id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        await self.send(json.dumps({
            "type": "session",
            "session_id": self.session_id,
        }))

        print(f"[AlertsConsumer] Frontend connected — session: {self.session_id}")

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)
        print(f"[AlertsConsumer] Frontend disconnected — session: {self.session_id}")

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data)
        except (json.JSONDecodeError, TypeError):
            return

        if data.get("type") != "frame":
            return

        data["session_id"] = self.session_id

        try:
            await ws_client.send(data)
        except ConnectionError:
            await self.send(json.dumps({
                "type": "error",
                "message": "AI service unavailable, retrying...",
            }))

    async def ai_result(self, event):
        """Called by channel layer when ws_client.listen_loop routes a result."""
        data = event.get("data", {})
        message = data.get("message", "")
        if not message:
            return
        await self.send(json.dumps({
            "type": "alert",
            "message": message,
        }))
