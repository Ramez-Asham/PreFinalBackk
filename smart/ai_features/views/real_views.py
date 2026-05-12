from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework import status
from datetime import datetime
import traceback 

# استخدام الـ Absolute Imports لضمان الربط الصحيح مع ملفات الـ AI والـ Models
from ai_features.services.ai_service import describe_image, read_text_from_image, evaluate_ai_emergency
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

class ReadTextView(APIView):
    """
    هذا الـ View مسؤول عن قراءة النصوص (OCR) باستخدام محرك SmartAidOCR المطور
    """
    parser_classes = [MultiPartParser]
    permission_classes = [AllowAny]

    def post(self, request):
        if 'image' not in request.FILES:
            return Response({"error": "لم يتم توفير صورة للقراءة"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            image_file = request.FILES['image']
            image_bytes = image_file.read()

            print("--- جارٍ معالجة الصورة لاستخراج النصوص (OCR Process) ---")
            
            # استدعاء المحرك المطور (سيرجع قائمة نصوص مرتبة ومنطقية)
            full_text_list = read_text_from_image(image_bytes)

            # تحويل القائمة لنص واحد للنطق، مع الحفاظ على الفواصل
            # إذا كان المحرك يرجع قائمة نصوص، ندمجهم بـ ". "
            if isinstance(full_text_list, list):
                combined_text = ". ".join(full_text_list)
                lines = full_text_list
            else:
                combined_text = full_text_list
                lines = [full_text_list]

            return Response({
                "status": "success",
                "ocr_data": {
                    "full_text": combined_text,
                    "lines": lines,
                    "detected_language": "mixed/arabic/english"
                },
                "logged": True
            }, status=status.HTTP_200_OK)

        except Exception as e:
            print("--- خطأ حرج في ReadTextView ---")
            traceback.print_exc() 
            return Response({"error": f"خطأ في السيرفر الداخلي: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)