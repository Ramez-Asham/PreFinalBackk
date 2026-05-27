import json
import requests

EXPO_PUSH_API = 'https://exp.host/--/api/v2/push/send'


def send_expo_push(expo_push_token, data=None, title=None, body=None):
    """
    Sends a push notification via Expo Push API (NOT firebase-admin).
    expo_push_token: 'ExponentPushToken[xxxx]' from getExpoPushTokenAsync()
    data: dict with keys like type, call_id, channel_name, etc. (sent to app)
    title/body: notification text displayed in system tray
    Returns True on success, False on failure.
    """
    payload = {
        'to': expo_push_token,
        'sound': 'default',
        'priority': 'high',
    }
    if title:
        payload['title'] = title
    if body:
        payload['body'] = body
    if data:
        payload['data'] = data

    try:
        resp = requests.post(
            EXPO_PUSH_API,
            json=payload,
            timeout=10,
        )
        if not resp.ok:
            print(f"[EXPO] HTTP {resp.status_code}: {resp.text}")
            return False
        result = resp.json()
        print(f"[EXPO] Full response: {json.dumps(result, indent=2)[:500]}")
        tickets = result.get('data')
        # Expo Push API returns data as object (single) or array (batch)
        if isinstance(tickets, dict):
            tickets = [tickets]
        if not tickets or not isinstance(tickets, list) or len(tickets) == 0:
            errors = result.get('errors')
            print(f"[EXPO] No tickets returned. Errors: {errors or 'unknown'}")
            return False
        ticket = tickets[0]
        if ticket.get('status') == 'error':
            print(f"[EXPO] Push error: {ticket.get('message')} (details: {ticket})")
            return False
        print(f"[EXPO] Push sent successfully: {ticket.get('id')}")
        return True
    except requests.RequestException as e:
        print(f"[EXPO] Request failed: {e}")
        return False


def send_push_notification(parent_id, title, body, data=None):
    """
    Sends a push notification to a parent via FCM topic.
    Each parent is subscribed to the topic 'parent_{their_id}' from the mobile app.
    """
    # Get the parent user and their Expo push token
    from users.models import User
    parent = User.objects(id=parent_id).first()
    if not parent:
        print(f"[FCM] Parent {parent_id} not found")
        return None

    token = getattr(parent, 'fcm_token', None)
    if not token:
        print(f"[FCM] Parent {parent_id} has no push token")
        return None

    # Send via Expo Push API
    return send_expo_push(token, data=data, title=title, body=body)

import time
from django.conf import settings
from agora_token_builder import RtcTokenBuilder

def generate_agora_token(channel_name, uid=0):
    app_id = (settings.AGORA_APP_ID or '').strip()
    app_certificate = (settings.AGORA_APP_CERTIFICATE or '').strip()
    if not app_id or not app_certificate:
        raise ValueError("Agora credentials are not configured.")


    role = 1

    expiration_time_in_seconds = 3600
    current_timestamp = int(time.time())
    privilege_expired_ts = current_timestamp + expiration_time_in_seconds


    token = RtcTokenBuilder.buildTokenWithUid(
        app_id, app_certificate, channel_name, uid, role, privilege_expired_ts
    )
    return token
