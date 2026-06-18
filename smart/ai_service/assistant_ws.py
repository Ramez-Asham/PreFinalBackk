import base64
import json
import logging

from fastapi import WebSocket, WebSocketDisconnect

from voice_assistant import handle_query, handle_verified_query

logger = logging.getLogger("smart.assistant_ws")


async def assistant_endpoint(ws: WebSocket) -> None:
    """
    WebSocket handler for the voice-query pipeline.

    Protocol (all messages are JSON text):

    Client → Server:
        {"type": "audio", "data": "<base64>", "format": "m4a"}

    Server → Client:
        {"type": "status",  "state": "transcribing" | "thinking"}
        {"type": "answer",  "question": "...", "text": "..."}
        {"type": "error",   "message": "..."}
    """
    await ws.accept()
    logger.info("Voice assistant client connected")
    captured_frame = None

    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)

            if msg.get("type") == "bypass_whisper_execute_vision":
                verified_text = msg.get("text", "")
                await ws.send_text(json.dumps({"type": "status", "state": "thinking"}))
                try:
                    response_dict = await handle_verified_query(verified_text, captured_frame)
                    await ws.send_text(json.dumps(response_dict))
                except Exception as exc:
                    logger.exception("Error handling bypassed voice query")
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "message": str(exc),
                    }))
                continue

            if msg.get("type") != "audio":
                continue

            try:
                audio_bytes = base64.b64decode(msg["data"])
            except (KeyError, ValueError) as exc:
                await ws.send_text(json.dumps({
                    "type": "error",
                    "message": f"Invalid audio payload: {exc}",
                }))
                continue

            fmt = msg.get("format", "m4a")
            await ws.send_text(json.dumps({"type": "status", "state": "transcribing"}))
            
            import webrtc
            captured_frame = webrtc.latest_frame

            try:
                response_dict = await handle_query(audio_bytes, fmt, captured_frame)
                await ws.send_text(json.dumps(response_dict))
            except Exception as exc:
                logger.exception("Error handling voice query")
                await ws.send_text(json.dumps({
                    "type": "error",
                    "message": str(exc),
                }))

    except WebSocketDisconnect:
        logger.info("Voice assistant client disconnected")
    except Exception:
        logger.exception("Unexpected error in /ws/assistant/")
