from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import AllowAny
from rest_framework import status
import time
import uuid
from datetime import datetime
import uuid
from datetime import datetime

class MockDescribeImageView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    def post(self, request):
        # 1. Check if the 'image' key exists in the request
        uploaded_file = request.FILES.get('image')
        
        if not uploaded_file:
            return Response(
                {"error": "No image provided. Make sure to send a file with the key 'image'."}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        # 2. Simulate AI processing time
        time.sleep(1.2) 

        # 3. Return structured data for the frontend to render
        # 1. Check if the 'image' key exists in the request
        uploaded_file = request.FILES.get('image')
        
        if not uploaded_file:
            return Response(
                {"error": "No image provided. Make sure to send a file with the key 'image'."}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        # 2. Simulate AI processing time
        time.sleep(1.2) 

        # 3. Return structured data for the frontend to render
        return Response({
            "id": str(uuid.uuid4()),
            "status": "success",
            "filename": uploaded_file.name, # Confirms back to front that file was received
            "analysis": {
                "description": "A wooden chair and a table near a doorway.",
                "detected_objects": [
                    {"label": "chair", "confidence": 0.98, "bbox": [120, 45, 300, 400]},
                    {"label": "table", "confidence": 0.92, "bbox": [50, 150, 500, 600]}
                ]
            }
            "id": str(uuid.uuid4()),
            "status": "success",
            "filename": uploaded_file.name, # Confirms back to front that file was received
            "analysis": {
                "description": "A wooden chair and a table near a doorway.",
                "detected_objects": [
                    {"label": "chair", "confidence": 0.98, "bbox": [120, 45, 300, 400]},
                    {"label": "table", "confidence": 0.92, "bbox": [50, 150, 500, 600]}
                ]
            }
        }, status=status.HTTP_200_OK)

class MockReadTextView(APIView):
    """
    Simulates an OCR (Optical Character Recognition) endpoint 
    returning extracted text and positioning.
    """
    parser_classes = [MultiPartParser, FormParser]
    """
    Simulates an OCR (Optical Character Recognition) endpoint 
    returning extracted text and positioning.
    """
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    def post(self, request):
        time.sleep(0.8)
        
        time.sleep(0.8)
        
        return Response({
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "status": "success",
            "ocr_data": {
                "full_text": "Caution: Wet Floor",
                "lines": [
                    {
                        "text": "Caution:", 
                        "confidence": 0.99, 
                        "coordinates": {"x": 100, "y": 50}
                    },
                    {
                        "text": "Wet Floor", 
                        "confidence": 0.97, 
                        "coordinates": {"x": 100, "y": 120}
                    }
                ],
                "detected_language": "en"
            },
            "processing_time_ms": 750
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "status": "success",
            "ocr_data": {
                "full_text": "Here is  bassom wil doo all lala tasks in all projects and will do it very well",
                "lines": [
                    {
                        "text": "Caution:", 
                        "confidence": 0.99, 
                        "coordinates": {"x": 100, "y": 50}
                    },
                    {
                        "text": "Wet Floor", 
                        "confidence": 0.97, 
                        "coordinates": {"x": 100, "y": 120}
                    }
                ],
                "detected_language": "en"
            },
            "processing_time_ms": 750
        }, status=status.HTTP_200_OK)