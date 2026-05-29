# # import os
# # import cv2
# # import numpy as np
# # import logging
# # from paddleocr import PaddleOCR
# # from arabic_reshaper import reshape
# # from bidi.algorithm import get_display

# # # إصلاحات بايثون 3.12 والمحركات الحديثة
# # os.environ["FLAGS_enable_pir_api"] = "0"
# # os.environ["FLAGS_use_mkldnn"] = "0"
# # logging.getLogger("ppocr").setLevel(logging.ERROR)

# # class SmartAidOCR:
# #     _instance = None  

# #     def __new__(cls):
# #         if cls._instance is None:
# #             cls._instance = super(SmartAidOCR, cls).__new__(cls)
# #             cls._instance._initialized = False
# #         return cls._instance

# #     def __init__(self):
# #         if self._initialized: return
# #         # استخدام V4 مع unclip_ratio عالي (3.0) لقط خط الإيد بدقة
# #         self.engine = PaddleOCR(use_angle_cls=True, lang='ar', det_db_unclip_ratio=3.0, ocr_version='PP-OCRv4', show_log=False)
# #         self._initialized = True

# #     def process(self, img_path):
# #         img = cv2.imread(img_path)
# #         if img is None: return ["Error: Image not found."]
        
# #         # --- تحسين الصورة (السر في دقة aa.jpg) ---
# #         # تحويل لرمادي ثم تحويل لأبيض وأسود صريح لعزل النص عن خلفية الخريطة
# #         gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
# #         processed = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)

# #         result = self.engine.ocr(processed, cls=True)
# #         if not result or not result[0]: return ["No text detected."]

# #         raw_data = []
# #         for line in result[0]:
# #             coords, (text, conf) = line
            
# #             # تصحيح العربي (سأتمسك وليس كسمتأس)
# #             is_ar = any('\u0600' <= c <= '\u06FF' for c in text)
# #             if is_ar:
# #                 clean_text = get_display(reshape(text))
# #             else:
# #                 clean_text = text

# #             y_center = (coords[0][1] + coords[2][1]) / 2 
# #             raw_data.append({'text': clean_text, 'y': y_center, 'x': coords[0][0], 'is_ar': is_ar})

# #         # ترتيب السطور (من فوق لتحت)
# #         raw_data.sort(key=lambda r: r['y'])
        
# #         final_rows = []
# #         if raw_data:
# #             current_row = [raw_data[0]]
# #             for i in range(1, len(raw_data)):
# #                 if abs(raw_data[i]['y'] - raw_data[i-1]['y']) < 35:
# #                     current_row.append(raw_data[i])
# #                 else:
# #                     final_rows.append(self._merge_row(current_row))
# #                     current_row = [raw_data[i]]
# #             final_rows.append(self._merge_row(current_row))
        
# #         return final_rows

# #     def _merge_row(self, row_items):
# #         # الترتيب من اليمين للشمال لو السطر فيه عربي
# #         is_rtl = any(item['is_ar'] for item in row_items)
# #         row_items.sort(key=lambda r: r['x'], reverse=is_rtl)
# #         return " ".join([item['text'].strip() for item in row_items])

# import os
# import logging

# # ✅ Must be set BEFORE paddleocr import
# os.environ["FLAGS_enable_pir_api"] = "0"
# os.environ["FLAGS_use_mkldnn"] = "0"

# import cv2
# import numpy as np
# import logging
# from paddleocr import PaddleOCR
# from arabic_reshaper import reshape
# from bidi.algorithm import get_display

# logging.getLogger("ppocr").setLevel(logging.ERROR)


# class SmartAidOCR:
#     _instance = None

#     def __new__(cls):
#         if cls._instance is None:
#             cls._instance = super().__new__(cls)
#             cls._instance._initialized = False
#         return cls._instance

#     def __init__(self):
#         if self._initialized: return
#         # استخدام V4 مع unclip_ratio عالي (3.0) لقط خط الإيد بدقة
#         self.engine = PaddleOCR(use_angle_cls=True, lang='ar', det_db_unclip_ratio=3.0, ocr_version='PP-OCRv4', show_log=False)
#         self._initialized = True

#     def process(self, img_path):
#         img = cv2.imread(img_path)
#         if img is None: return ["Error: Image not found."]
        
#         # --- تحسين الصورة (السر في دقة aa.jpg) ---
#         # تحويل لرمادي ثم تحويل لأبيض وأسود صريح لعزل النص عن خلفية الخريطة
#         gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#         processed = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)

#         result = self.engine.ocr(processed, cls=True)
#         if not result or not result[0]: return ["No text detected."]

#         raw_data = []
#         for line in result[0]:
#             coords, (text, conf) = line
            
#             # تصحيح العربي (سأتمسك وليس كسمتأس)
#             is_ar = any('\u0600' <= c <= '\u06FF' for c in text)
#             if is_ar:
#                 clean_text = get_display(reshape(text))
#             else:
#                 clean_text = text

#             y_center = (coords[0][1] + coords[2][1]) / 2 
#             raw_data.append({'text': clean_text, 'y': y_center, 'x': coords[0][0], 'is_ar': is_ar})

#         # ترتيب السطور (من فوق لتحت)
#         raw_data.sort(key=lambda r: r['y'])
        
#         final_rows = []
#         if raw_data:
#             current_row = [raw_data[0]]
#             for item in raw_data[1:]:
#                 # ✅ Compare against the row's average y, not just previous item
#                 row_avg_y = sum(r['y'] for r in current_row) / len(current_row)
#                 if abs(item['y'] - row_avg_y) < 35:
#                     current_row.append(item)
#                 else:
#                     final_rows.append(self._merge_row(current_row))
#                     current_row = [item]
#             final_rows.append(self._merge_row(current_row))

#         return final_rows

#     def _merge_row(self, row_items):
#         # الترتيب من اليمين للشمال لو السطر فيه عربي
#         is_rtl = any(item['is_ar'] for item in row_items)
#         # ✅ RTL: sort by right edge descending; LTR: sort by left edge ascending
#         if is_rtl:
#             row_items.sort(key=lambda r: r['x_right'], reverse=True)
#         else:
#             row_items.sort(key=lambda r: r['x_left'])
#         return " ".join(item['text'].strip() for item in row_items)

import os
import cv2
import numpy as np
import logging

# إعدادات البيئة المستقرة
os.environ["FLAGS_enable_pir_api"] = "0"
os.environ["FLAGS_use_mkldnn"] = "0"
os.environ["KMP_DUPLICATE_LIB_OK"] = "True"
os.environ["OMP_NUM_THREADS"] = "1"

from paddleocr import PaddleOCR
from arabic_reshaper import reshape
from bidi.algorithm import get_display

logging.getLogger("ppocr").setLevel(logging.ERROR)

class SmartAidOCR:
    _instance = None  

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SmartAidOCR, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized: return
        print("--- [AI] Upgrading to SmartAid Server-Side OCR (V4 Pro) ---")
        
        # التعديل هنا: استخدام موديلات السيرفر لأقصى دقة
        self.engine = PaddleOCR(
            use_angle_cls=True, 
            lang='ar', 
            ocr_version='PP-OCRv4',
            # استخدام الموديلات الأكبر (Server) لو متاحة، أو تحسين الـ Mobile
            det_db_thresh=0.3,
            det_db_box_thresh=0.6,
            show_log=False,
            ir_optim=False,
            use_mkldnn=False
        )
        self._initialized = True

    def _enhance_for_ocr(self, img):
        """تحسين جودة الصورة للموديل (Sharpening & Contrast)"""
        # 1. تحويل لـ LAB لتحسين الإضاءة بدون التأثير على الألوان
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
        cl = clahe.apply(l)
        enhanced_img = cv2.merge((cl, a, b))
        enhanced_img = cv2.cvtColor(enhanced_img, cv2.COLOR_LAB2BGR)
        
        # 2. تقليل التشويش (Denoising)
        denoised = cv2.fastNlMeansDenoisingColored(enhanced_img, None, 10, 10, 7, 21)
        
        # 3. سن الحروف (Sharpening)
        kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
        sharpened = cv2.filter2D(denoised, -1, kernel)
        
        return sharpened

    def process(self, img_path):
        img = cv2.imread(img_path)
        if img is None: return ["Error: Image not found."]
        
        # تحسين الصورة قبل البدء
        img = self._enhance_for_ocr(img)
        
        # إضافة إطار أبيض
        img = cv2.copyMakeBorder(img, 50, 50, 50, 50, cv2.BORDER_CONSTANT, value=[255, 255, 255])
        
        # القراءة
        result = self.engine.ocr(img, cls=True)

        if not result or not result[0]:
            return ["No text detected."]

        raw_data = []
        for line in result[0]:
            coords, (text, conf) = line
            
            # الفلترة بناءً على الثقة (Confidence)
            if conf < 0.45: continue # تجاهل الكلام اللي الموديل شاكك فيه
            
            is_ar = any('\u0600' <= c <= '\u06FF' for c in text)
            clean_text = get_display(reshape(text)) if is_ar else text
            y_center = (coords[0][1] + coords[2][1]) / 2 
            raw_data.append({'text': clean_text, 'y': y_center, 'x': coords[0][0], 'is_ar': is_ar})

        # ترتيب السطور (نفس منطقك)
        raw_data.sort(key=lambda r: r['y'])
        final_rows = []
        if raw_data:
            current_row = [raw_data[0]]
            for i in range(1, len(raw_data)):
                if abs(raw_data[i]['y'] - raw_data[i-1]['y']) < 35:
                    current_row.append(raw_data[i])
                else:
                    final_rows.append(self._merge_row(current_row))
                    current_row = [raw_data[i]]
            final_rows.append(self._merge_row(current_row))
        
        return final_rows

    def _merge_row(self, row_items):
        is_rtl = any(item['is_ar'] for item in row_items)
        row_items.sort(key=lambda r: r['x'], reverse=is_rtl)
        return " ".join([item['text'].strip() for item in row_items])