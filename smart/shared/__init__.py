# # Shared module
# from twilio.rest import Client

# TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
# TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')
# TWILIO_PHONE_NUMBER = os.getenv('TWILIO_PHONE_NUMBER')
# client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

# def make_emergency_call(parent_phone, child_name, location):
#     """Make an automated call to parent during emergency"""
#     try:
#         call = client.calls.create(
#             to=parent_phone,
#             from_=TWILIO_PHONE_NUMBER,
#             url='https://your-domain.com/api/emergency/call-twiml/'
#         )
#         print(f"[CALL] Emergency call initiated: {call.sid}")
#         return call.sid
#     except Exception as e:
#         print(f"[CALL] Error: {e}")
#         return None