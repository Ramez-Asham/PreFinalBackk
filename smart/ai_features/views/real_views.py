from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework import status
from datetime import datetime
import traceback 

# استخدام الـ Absolute Imports من فولدر services
from ai_features.services.ai_service import describe_image, evaluate_ai_emergency, analyze_communication_cues, analyze_nearest_object
from ai_features.services.ocr_engine import SmartAidOCR 
from ai_features.models import ObstacleLog

class DescribeImageView(APIView):
    """
    هذا الـ View مسؤول عن وصف الصورة واكتشاف التهديدات (AI Description)
    """
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "لم يتم إرسال صورة في الـ FormData"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()

            # استدعاء خدمة وصف الصورة
            description, threat_level, labels = describe_image(image_bytes)

            # محاولة حفظ العملية في السجل (Logging)
            try:
                log_entry = ObstacleLog(
                    user_id=str(request.user.id) if request.user.is_authenticated else None,
                    image_description=description,
                    detected_labels=labels,
                    confidence=0.94,
                    timestamp=datetime.utcnow(),
                    log_type='describe'
                )
                log_entry.save()
            except Exception as db_err:
                print(f"⚠️ خطأ أثناء الحفظ في قاعدة البيانات: {db_err}")

            # فحص التهديدات الحرجة وإطلاق إنذار طوارئ إذا لزم الأمر
            if threat_level in ('danger', 'critical') and request.user.is_authenticated:
                alert = evaluate_ai_emergency(description, threat_level, request.user.id)
                if alert:
                    return Response({
                        "status": "danger_detected",
                        "threat_level": threat_level,
                        "description": description,
                        "detected_objects": labels,
                        "emergency_alert_created": True,
                        "alert_id": str(alert.id),
                    }, status=status.HTTP_201_CREATED)

            # الرد العادي في حالة النجاح وعدم وجود خطر حرج
            return Response({
                "status": "success",
                "threat_level": threat_level,
                "description": description,
                "detected_objects": labels,
                "logged": True
            }, status=status.HTTP_200_OK)

        except Exception as e:
            print("--- خطأ حرج في DescribeImageView ---")
            traceback.print_exc() 
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class AskImageView(APIView):
    """
    مسؤول عن وصف المشهد في الصورة باستخدام OpenAI (Ask feature)
    """
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "لم يتم إرسال صورة"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()

            ocr_engine = SmartAidOCR()
            result = ocr_engine.describe_scene(image_bytes)

            if result.get("status") == "error":
                return Response({"error": result.get("error")}, status=status.HTTP_400_BAD_REQUEST)

            return Response({
                "status": "success",
                "description": result.get("description"),
                "audio_base64": result.get("audio_base64")
            }, status=status.HTTP_200_OK)

        except Exception as e:
            traceback.print_exc()
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CommunicateView(APIView):
    """
    يحلل إذا كان هناك شخص يحاول التواصل مع المستخدم (Communication Cues)
    """
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "لم يتم إرسال صورة"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()

            cues = analyze_communication_cues(image_bytes)

            return Response({
                "status": "success",
                "cues": cues,
                "description": cues.get("description", ""),
            }, status=status.HTTP_200_OK)

        except Exception as e:
            traceback.print_exc()
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class NearestObjectView(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "No image provided"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()
            result = analyze_nearest_object(image_bytes)
            return Response({
                "status": "success",
                **result,
            }, status=status.HTTP_200_OK)
        except Exception as e:
            traceback.print_exc()
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CardsView(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "No image provided"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()
            ocr_engine = SmartAidOCR()
            result = ocr_engine.analyze_cards(image_bytes)
            if result.get("status") == "error":
                return Response({"error": result.get("error")}, status=status.HTTP_400_BAD_REQUEST)
            return Response({
                "status": "success",
                "description": result.get("description"),
                "audio_base64": result.get("audio_base64")
            }, status=status.HTTP_200_OK)
        except Exception as e:
            traceback.print_exc()
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ProductsView(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "No image provided"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()
            ocr_engine = SmartAidOCR()
            result = ocr_engine.analyze_products(image_bytes)
            if result.get("status") == "error":
                return Response({"error": result.get("error")}, status=status.HTTP_400_BAD_REQUEST)
            return Response({
                "status": "success",
                "description": result.get("description"),
                "audio_base64": result.get("audio_base64")
            }, status=status.HTTP_200_OK)
        except Exception as e:
            traceback.print_exc()
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class MoneyView(APIView):
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "No image provided"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()
            ocr_engine = SmartAidOCR()
            result = ocr_engine.analyze_money(image_bytes)
            if result.get("status") == "error":
                return Response({"error": result.get("error")}, status=status.HTTP_400_BAD_REQUEST)
            return Response({
                "status": "success",
                "description": result.get("description"),
                "audio_base64": result.get("audio_base64")
            }, status=status.HTTP_200_OK)
        except Exception as e:
            traceback.print_exc()
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ReadTextView(APIView):
    """
    هذا الـ View مسؤول عن قراءة النصوص (OCR) وتحويلها لصوت (TTS) باستخدام محرك SmartAidOCR
    """
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "لم يتم توفير صورة للقراءة"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()

            print("--- جارٍ معالجة الصورة لاستخراج النصوص والصوت (OCR + TTS) ---")
            
            # 1. استدعاء المحرك الذكي
            ocr_engine = SmartAidOCR()
            
            # 2. تمرير الـ Bytes مباشرة للمحرك
            result = ocr_engine.process_and_speak(image_bytes)

            # 3. معالجة الأخطاء اللي ممكن ترجع من الذكاء الاصطناعي
            if result.get("status") == "error":
                # ---> التعديل هنا: غيرنا الـ status لـ HTTP_400_BAD_REQUEST عشان السيرفر ميضربش <---
                return Response({"error": result.get("error")}, status=status.HTTP_400_BAD_REQUEST)

            # 4. الرد العادي في حالة النجاح (نرسل النص والصوت الجاهز)
            return Response({
                "status": "success",
                "ocr_data": {
                    "full_text": result.get("full_text"),
                    "lines": result.get("lines"),
                    "detected_language": "mixed/arabic/english",
                    "audio_base64": result.get("audio_base64")
                },
                "logged": True
            }, status=status.HTTP_200_OK)

        except Exception as e:
            print("--- خطأ حرج في ReadTextView ---")
            traceback.print_exc() 
            return Response({"error": f"خطأ في السيرفر الداخلي: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)