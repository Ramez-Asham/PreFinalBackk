from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework import status
from datetime import datetime

from ai_features.services.ai_service import describe_image, read_text_from_image
from ai_features.models import ObstacleLog

class DescribeImageView(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny] 

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "No image provided"}, status=400)
        
        image_bytes = request.FILES['image'].read()
        
        description = describe_image(image_bytes) 
        
        labels = ["chair", "table"] 
        conf_score = 0.94
        
        log_entry = ObstacleLog(
            user_id=request.user.id if request.user.is_authenticated else None,
            image_description=description,
            detected_labels=labels,
            confidence=conf_score,
            timestamp=datetime.utcnow(),
            log_type='describe'
        )
        log_entry.save() 

        return Response({
            "status": "success",
            "description": description,
            "logged": True
        }, status=status.HTTP_200_OK)
  
    
class ReadTextView(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny] 

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "No image provided"}, status=status.HTTP_400_BAD_REQUEST)
        
        image_file = request.FILES['image'].read()

        try:
            extracted_text = read_text_from_image(image_file)
            
            log_entry = ObstacleLog(
                user_id=request.user.id if request.user.is_authenticated else None,
                image_description=extracted_text, 
                detected_labels=["text_detected"], 
                confidence=1.0, 
                timestamp=datetime.utcnow(),
                log_type='ocr'
            )
            log_entry.save()

            return Response({
                "status": "success",
                "text": extracted_text,
                "logged": True
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "error": f"OCR failed: {str(e)}"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
