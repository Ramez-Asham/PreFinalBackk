# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework.parsers import MultiPartParser
# from rest_framework.permissions import AllowAny
# from rest_framework import status
# from datetime import datetime

# from ai_features.services.ai_service import describe_image, read_text_from_image, evaluate_ai_emergency
# from ai_features.models import ObstacleLog


# class DescribeImageView(APIView):
#     parser_classes = [MultiPartParser]
#     permission_classes = [AllowAny]

#     def post(self, request):
#         if 'image' not in request.FILES:
#             return Response({"error": "No image provided"}, status=400)

#         image_bytes = request.FILES['image'].read()

#         description, threat_level, labels = describe_image(image_bytes)

#         log_entry = ObstacleLog(
#             user_id=request.user.id if request.user.is_authenticated else None,
#             image_description=description,
#             detected_labels=labels,
#             confidence=0.94,
#             timestamp=datetime.utcnow(),
#             log_type='describe'
#         )
#         log_entry.save()

#         if threat_level in ('danger', 'critical') and request.user.is_authenticated:
#             alert = evaluate_ai_emergency(
#                 description, threat_level, request.user.id
#             )
#             if alert:
#                 return Response({
#                     "status": "danger_detected",
#                     "threat_level": threat_level,
#                     "description": description,
#                     "detected_objects": labels,
#                     "emergency_alert_created": True,
#                     "alert_id": str(alert.id),
#                 }, status=status.HTTP_201_CREATED)

#         return Response({
#             "status": "success",
#             "threat_level": threat_level,
#             "description": description,
#             "detected_objects": labels,
#             "logged": True
#         }, status=status.HTTP_200_OK)


# class ReadTextView(APIView):
#     parser_classes = [MultiPartParser]
#     permission_classes = [AllowAny]

#     def post(self, request):
#         if 'image' not in request.FILES:
#             return Response({"error": "No image provided"}, status=status.HTTP_400_BAD_REQUEST)

#         image_file = request.FILES['image'].read()

#         try:
#             extracted_text = read_text_from_image(image_file)

#             log_entry = ObstacleLog(
#                 user_id=request.user.id if request.user.is_authenticated else None,
#                 image_description=extracted_text,
#                 detected_labels=["text_detected"],
#                 confidence=1.0,
#                 timestamp=datetime.utcnow(),
#                 log_type='ocr'
#             )
#             log_entry.save()

#             return Response({
#                 "status": "success",
#                 "text": extracted_text,
#                 "logged": True
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response({
#                 "error": f"OCR failed: {str(e)}"
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
