import os
import base64
import io
import logging
from PIL import Image
from openai import OpenAI

# إعداد الـ Logger
logger = logging.getLogger(__name__)

class SmartAidOCR:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SmartAidOCR, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized: return
        print("--- [AI] Loading SmartAid Vision & Audio Engine (Optimized) ---")
        
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            print("[!] Warning: OPENAI_API_KEY is not set in your .env file!")

        self.client = OpenAI(api_key=api_key)
        self.vision_model = "gpt-4o-mini"
        self.tts_model = "tts-1"
        self.voice = "alloy"
        self._initialized = True

    def _resize_and_encode(self, image_bytes):
        """السر هنا: تصغير وضغط الصورة قبل ما تروح لـ OpenAI عشان نوفر 80% من التوكنز"""
        img = Image.open(io.BytesIO(image_bytes))
        
        # تحويل لصيغة RGB تجنباً لأي مشاكل في صيغ الصور
        if img.mode != 'RGB':
            img = img.convert('RGB')
            
        # تصغير الصورة بحيث أطول ضلع ميزيدش عن 1024 بيكسل
        img.thumbnail((1024, 1024))
        
        buffer = io.BytesIO()
        # ضغط الصورة بنسبة 85%
        img.save(buffer, format="JPEG", quality=85)
        
        return base64.b64encode(buffer.getvalue()).decode('utf-8')

    def describe_scene(self, image_bytes):
        """Describe the scene in an image using OpenAI Vision"""
        print("--- [AI] Describing scene (Optimized) ... ---")
        try:
            base64_image = self._resize_and_encode(image_bytes)

            prompt = """
            You are a mobility assistant for a blind user. Describe this scene to help them navigate safely.
            Focus strictly on: 
            1. The overall location (e.g., kitchen, street, office). 
            2. Key objects or people nearby. 
            3. Hazards, obstacles, or clear paths (e.g., stairs, open doors, chairs in the way).
            Use spatial directions (e.g., 'directly in front of you', 'on your left').
            Do NOT describe lighting, colors, or minor visual details. Keep it to 2-3 concise sentences.
            """

            vision_response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}",
                                    "detail": "high"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=300
            )

            description = vision_response.choices[0].message.content.strip()
            print(f"--- [AI Scene Description]:\n{description}\n-------------------")

            if not description:
                return {"status": "error", "error": "Could not describe the scene."}

            tts_response = self.client.audio.speech.create(
                model=self.tts_model,
                voice=self.voice,
                input=description
            )

            audio_base64 = base64.b64encode(tts_response.content).decode('utf-8')

            return {
                "status": "success",
                "description": description,
                "audio_base64": audio_base64
            }

        except Exception as e:
            error_msg = f"AI Engine Error: {str(e)}"
            print(f"[!] {error_msg}")
            return {"status": "error", "error": error_msg}

    def _analyze(self, image_bytes, prompt, log_label="Analysis"):
        """Generic: send image + prompt to OpenAI Vision, get description + TTS."""
        print(f"--- [AI] {log_label} ... ---")
        try:
            base64_image = self._resize_and_encode(image_bytes)
            vision_response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}",
                                    "detail": "high"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=300
            )
            description = vision_response.choices[0].message.content.strip()
            print(f"--- [AI {log_label}]:\n{description}\n-------------------")
            if not description:
                return {"status": "error", "error": f"Could not {log_label.lower()}."}
            tts_response = self.client.audio.speech.create(
                model=self.tts_model, voice=self.voice, input=description
            )
            audio_base64 = base64.b64encode(tts_response.content).decode('utf-8')
            return {
                "status": "success",
                "description": description,
                "audio_base64": audio_base64
            }
        except Exception as e:
            error_msg = f"AI Engine Error: {str(e)}"
            print(f"[!] {error_msg}")
            return {"status": "error", "error": error_msg}

    def analyze_cards(self, image_bytes):
        prompt = """
        You are an assistant for a blind user. Identify this card.
        Output ONLY the essential data clearly so it can be read aloud via TTS:
        1. Card Type & Issuer (e.g., National Bank Visa, Egyptian National ID, Student Card).
        2. Full Cardholder Name.
        3. Important Numbers (Credit card number, ID number).
        4. Expiry Date (if visible).
        Skip purely visual descriptions, background designs, or minor promotional text. Be direct and concise.
        If no cards are detected, output exactly: "No cards detected."
        """
        return self._analyze(image_bytes, prompt, "Cards Analysis")

    def analyze_products(self, image_bytes):
        prompt = """
        You are an assistant for a blind user. Identify this product.
        State ONLY the most crucial information:
        1. Brand and Exact Product Name.
        2. Type/Flavor/Variant and Size/Weight.
        3. Expiry date (if clearly visible).
        4. Crucial warnings (e.g., allergies) or main dosage instructions (if it's medicine).
        Do NOT read long ingredient lists, barcodes, or describe the visual packaging design. Keep it brief.
        If no products are detected, output exactly: "No products detected."
        """
        return self._analyze(image_bytes, prompt, "Products Analysis")

    def analyze_money(self, image_bytes):
        prompt = """
        You are an assistant for a blind user. Identify the currency in this image.
        State ONLY the total amount and currency name clearly.
        Examples: "20 Egyptian pounds", "Two 1 US dollar bills, totaling 2 dollars", "50 Euros".
        Do NOT describe the color, portraits, watermarks, or visual layout of the money. The user only needs the exact monetary value.
        If no currency is detected, output exactly: "No currency detected."
        """
        return self._analyze(image_bytes, prompt, "Money Analysis")

    def process_and_speak(self, image_bytes):
        print("--- [AI] Analyzing image (Optimized) ... ---")
        try:
            # 1. تشفير الصورة بعد ضغطها
            base64_image = self._resize_and_encode(image_bytes)
            
            # 2. أمر صارم جداً: اقرأ النص فقط بدون أي إضافات
            prompt = """
            Extract all readable text exactly as it appears. 
            Maintain the logical reading order (top to bottom, left to right).
            If there is a mix of Arabic and English, ensure the text is output properly without reversing characters.
            Output ONLY the text. Do not add conversational filler, markdown formatting, or visual descriptions.
            If there is no text, output exactly: "No text detected."
            """

            # 3. إرسال الصورة لاستخراج النص
            vision_response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}",
                                    "detail": "high" # هيفضل high عشان الدقة، بس التكلفة هتقل بسبب التصغير
                                }
                            }
                        ]
                    }
                ],
                max_tokens=300 # قللنا ده كمان عشان نوفر أكتر
            )

            extracted_text = vision_response.choices[0].message.content.strip()
            
            # ---> التعديل هنا: طباعة النص اللي رجع عشان نشوفه في الكونسول <---
            print(f"--- [AI Result]:\n{extracted_text}\n-------------------")
            
            if not extracted_text or "no text detected" in extracted_text.lower():
                return {"status": "error", "error": "لم يتم العثور على أي نص في الصورة."}

            # 4. تجهيز النص
            lines = [line.strip() for line in extracted_text.split('\n') if line.strip()]
            full_text = " ".join(lines)

            # 5. تحويل النص إلى صوت
            tts_response = self.client.audio.speech.create(
                model=self.tts_model,
                voice=self.voice,
                input=full_text
            )

            audio_base64 = base64.b64encode(tts_response.content).decode('utf-8')

            return {
                "status": "success",
                "full_text": full_text,
                "lines": lines,
                "audio_base64": audio_base64
            }

        except Exception as e:
            error_msg = f"AI Engine Error: {str(e)}"
            print(f"[!] {error_msg}")
            return {"status": "error", "error": error_msg}