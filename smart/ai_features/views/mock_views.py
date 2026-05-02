from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework import status
import time


class MockDescribeImageView(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def get(self, request):
        return self.post(request)

    def post(self, request):
        time.sleep(1)
        return Response({
            "status": "mock",
            "detected_labels": ["chair", "table", "doorway"],
            "description": "I can see a wooden chair and a table near a doorway.",
            "confidence": 0.94
        }, status=status.HTTP_200_OK)


class MockReadTextView(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def get(self, request):
        return self.post(request)

    def post(self, request):
        time.sleep(1)
        return Response({
            "status": "mock",
            "text": "Caution: Wet Floor",
            "language": "en",
            "confidence": 0.98
        }, status=status.HTTP_200_OK)
