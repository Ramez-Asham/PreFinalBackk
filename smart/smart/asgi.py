import os
import asyncio
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart.settings')
django.setup()

from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from channels.layers import get_channel_layer
from .routing import websocket_urlpatterns
from .ws_client import ws_client

django_asgi_app = get_asgi_application()


class LifespanApp:
    """
    Wraps the ProtocolTypeRouter to hook into the ASGI lifespan events.

    On startup:
      - ws_client.run_forever()   → persistent connection to AI service
      - ws_client.listen_loop()   → receives AI responses and routes them
                                     to the correct channel-layer group
    """

    def __init__(self, app):
        self.app = app
        self._startup_done = False

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await self._on_startup()
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == "lifespan.shutdown":
                    await ws_client.close()
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        else:
            if not self._startup_done:
                await self._on_startup()
            await self.app(scope, receive, send)

    async def _on_startup(self):
        if self._startup_done:
            return
        self._startup_done = True

        channel_layer = get_channel_layer()

        async def _route_ai_result(data):
            """
            Callback invoked by ws_client.listen_loop() for every
            message received from the AI service.
            """
            session_id = data.get("session_id")
            if not session_id:
                print(f"[route_ai_result] Dropping message without session_id")
                return
            if channel_layer is None:
                print("[route_ai_result] channel_layer is None — cannot route")
                return
            await channel_layer.group_send(
                f"session_{session_id}",
                {"type": "ai_result", "data": data},
            )

        print("[ASGI] Starting AI service background tasks...")
        asyncio.ensure_future(ws_client.run_forever())
        asyncio.ensure_future(ws_client.listen_loop(_route_ai_result))
        print("[ASGI] ws_client background tasks scheduled")


_inner = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AuthMiddlewareStack(
        URLRouter(websocket_urlpatterns)
    ),
})

application = LifespanApp(_inner)
