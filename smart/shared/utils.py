import firebase_admin
from firebase_admin import messaging

def send_push_notification(parent_id, title, body, data=None):
    """
    Sends a push notification to a parent via FCM topic.
    Each parent is subscribed to the topic 'parent_{their_id}' from the mobile app.
    """
    topic = f"parent_{parent_id}"

    message = messaging.Message(
        notification=messaging.Notification(title=title, body=body),
        data=data or {},
        topic=topic,
    )

    try:
        response = messaging.send(message)
        print(f"[FCM] Notification sent successfully: {response}")
        return response
    except Exception as e:
        print(f"[FCM] Error sending notification: {e}")
        return None
