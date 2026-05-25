# import os
# import cv2
# import numpy as np
# import logging
# from paddleocr import PaddleOCR
# from arabic_reshaper import reshape
# from bidi.algorithm import get_display

# # إصلاحات بايثون 3.12 والمحركات الحديثة
# os.environ["FLAGS_enable_pir_api"] = "0"
# os.environ["FLAGS_use_mkldnn"] = "0"
# logging.getLogger("ppocr").setLevel(logging.ERROR)

# class SmartAidOCR:
#     _instance = None  

#     def __new__(cls):
#         if cls._instance is None:
#             cls._instance = super(SmartAidOCR, cls).__new__(cls)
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
#             for i in range(1, len(raw_data)):
#                 if abs(raw_data[i]['y'] - raw_data[i-1]['y']) < 35:
#                     current_row.append(raw_data[i])
#                 else:
#                     final_rows.append(self._merge_row(current_row))
#                     current_row = [raw_data[i]]
#             final_rows.append(self._merge_row(current_row))
        
#         return final_rows

#     def _merge_row(self, row_items):
#         # الترتيب من اليمين للشمال لو السطر فيه عربي
#         is_rtl = any(item['is_ar'] for item in row_items)
#         row_items.sort(key=lambda r: r['x'], reverse=is_rtl)
#         return " ".join([item['text'].strip() for item in row_items])

import os
import logging

# ✅ Must be set BEFORE paddleocr import
os.environ["FLAGS_enable_pir_api"] = "0"
os.environ["FLAGS_use_mkldnn"] = "0"

import cv2
import numpy as np
from arabic_reshaper import reshape
from bidi.algorithm import get_display

logging.getLogger("ppocr").setLevel(logging.ERROR)


class SmartAidOCR:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        # ✅ Lazy import: PaddleOCR only imported when first instantiated,
        #    not at module load time — prevents double-init with Django reloader
        from paddleocr import PaddleOCR
        self.engine = PaddleOCR(
            use_angle_cls=True,
            lang='ar',
            det_db_unclip_ratio=3.0,
            ocr_version='PP-OCRv4',
            show_log=False,
        )
        self._initialized = True

    def process(self, img_path: str) -> list[str]:
        img = cv2.imread(img_path)
        if img is None:
            return ["Error: Image not found."]

        # ✅ Preprocess without hard binarization — CLAHE improves contrast
        #    on map/document backgrounds without destroying model input quality
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        # Convert back to BGR so PaddleOCR receives expected 3-channel input
        processed = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)

        result = self.engine.ocr(processed, cls=True)
        if not result or not result[0]:
            return ["No text detected."]

        raw_data = []
        for line in result[0]:
            coords, (text, conf) = line
            is_ar = any('\u0600' <= c <= '\u06FF' for c in text)
            clean_text = get_display(reshape(text)) if is_ar else text

            y_center = (coords[0][1] + coords[2][1]) / 2
            # ✅ Store right-edge x for RTL ordering (coords[1] = top-right corner)
            x_left  = coords[0][0]
            x_right = coords[1][0]

            raw_data.append({
                'text': clean_text,
                'y': y_center,
                'x_left': x_left,
                'x_right': x_right,
                'is_ar': is_ar,
            })

        raw_data.sort(key=lambda r: r['y'])

        final_rows = []
        if raw_data:
            current_row = [raw_data[0]]
            for item in raw_data[1:]:
                # ✅ Compare against the row's average y, not just previous item
                row_avg_y = sum(r['y'] for r in current_row) / len(current_row)
                if abs(item['y'] - row_avg_y) < 35:
                    current_row.append(item)
                else:
                    final_rows.append(self._merge_row(current_row))
                    current_row = [item]
            final_rows.append(self._merge_row(current_row))

        return final_rows

    def _merge_row(self, row_items: list[dict]) -> str:
        is_rtl = any(item['is_ar'] for item in row_items)
        # ✅ RTL: sort by right edge descending; LTR: sort by left edge ascending
        if is_rtl:
            row_items.sort(key=lambda r: r['x_right'], reverse=True)
        else:
            row_items.sort(key=lambda r: r['x_left'])
        return " ".join(item['text'].strip() for item in row_items)