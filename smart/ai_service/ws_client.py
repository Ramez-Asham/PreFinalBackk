# This file is intentionally empty.
#
# The AI service no longer connects to Django.
# Django now initiates the connection TO the AI service
# via smart/smart/ws_client.py (AIServiceClient).
#
# The AI service exposes a WebSocket server at /ws/ingest/ in main.py
# which accepts connections from Django's AIServiceClient.
