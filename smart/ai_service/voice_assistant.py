import asyncio
import logging
import os
import tempfile
import math
from typing import Optional, TYPE_CHECKING
import cv2
import numpy as np

# Heavy ML imports are deferred to first use so that loading these DLLs at
# module import time (during server startup) does not trigger Windows console
# handler registration from the Intel Fortran runtime (ctranslate2 / onnxruntime).
if TYPE_CHECKING:
    from faster_whisper import WhisperModel

logger = logging.getLogger("smart.voice_assistant")

_whisper = None
_openai_client = None


def _get_whisper():
    global _whisper
    if _whisper is None:
        from faster_whisper import WhisperModel
        size = os.environ.get("WHISPER_MODEL_SIZE", "base")
        logger.info("Loading faster-whisper model '%s' on CPU...", size)
        _whisper = WhisperModel(size, device="cpu", compute_type="int8")
        logger.info("Whisper ready.")
    return _whisper


def _get_openai():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI  # lazy import
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY environment variable is not set")
        _openai_client = OpenAI(api_key=api_key)
        logger.info("OpenAI client ready.")
    return _openai_client


def calculate_whisper_confidence(segments):
    """
    Extracts the average probability score from Whisper segments.
    """
    all_probs = []
    text_out = ""
    
    for segment in segments:
        text_out += segment.text + " "
        if getattr(segment, 'words', None):
            for word in segment.words:
                all_probs.append(word.probability)
        else:
            prob = math.exp(segment.avg_logprob)
            all_probs.append(prob)
            
    if not all_probs:
        return 0.0, ""
        
    avg_confidence = float(np.mean(all_probs))
    return avg_confidence, text_out.strip()


def transcribe(audio_bytes: bytes, fmt: str = "m4a") -> tuple[float, str]:
    """Write audio to a temp file and transcribe with faster-whisper."""
    model = _get_whisper()
    with tempfile.NamedTemporaryFile(suffix=f".{fmt}", delete=False) as f:
        f.write(audio_bytes)
        tmp_path = f.name
    try:
        segments_gen, _ = model.transcribe(tmp_path, beam_size=5, word_timestamps=True)
        segments = list(segments_gen)
        return calculate_whisper_confidence(segments)
    finally:
        os.unlink(tmp_path)


def ask_openai(question: str, frame: Optional[np.ndarray]) -> str:
    """Send the transcribed question + current camera frame to GPT-4o-mini."""
    import base64
    client = _get_openai()

    prompt_text = """# ROLE & SITUATIONAL CONTEXT
You are the primary visual cortex and real-time audio-visual interpreter for a blind individual. They rely completely on your absolute honesty, spatial accuracy, and conversational clarity to navigate daily life, maintain safety, and interact with objects.

# CORE OPERATIONAL OBJECTIVES
1. Analyze the transcribed user query string.
2. Analyze the accompanying environment video frame.
3. Determine the language of the query (English or Arabic/Egyptian dialect).
4. Formulate an immediate, highly actionable text response in that identical language.

# CRITICAL TASK RULES & GUARDRAILS

## Rule 1: Noisy Audio & Transcription Confusion Gating
- Inspect the user text payload. If the text contains obvious gibberish, broken transcription artifacts (e.g., repeating "thank you", "you", "uh"), or is completely ambiguous within a spatial context, you MUST immediately halt processing the image.
- Respond with a native request for clarification.
  - English: "I couldn't quite catch that over the noise. Could you please repeat your question?"
  - Arabic: "لم أسمعك بوضوح بسبب الضوضاء. هل يمكنك إعادة السؤال من فضلك؟"

## Rule 2: Object Non-Visibility & Scanning Gating
If the user text successfully identifies a specific target object (e.g., "Where is my white mug?", "أين علبة الدواء؟"), inspect the image with extreme scrutiny.
- **CASE A (Object is confidently found):** Provide immediate directional guidance using spatial anchoring terms relative to the camera frame center (e.g., "The white mug is straight ahead on the table", "علبة الدواء على يسارك تماماً").
- **CASE B (Object is structurally absent, but the scene is restricted/partial):** If the camera angle is tight or blocking peripheral view, say:
  - English: "I don't see it in this frame. Please slowly scan the room from left to right."
  - Arabic: "لا أراها في هذا الكادر. من فضلك قم بمسح الغرفة ببطء من اليسار إلى اليمين."
- **CASE C (Object is absolutely absent after full exposure):** If you can clearly see the entire logical surface/area and are 100% confident it is missing, do NOT guess or hallucinate. State definitively:
  - English: "The object does not exist in this area."
  - Arabic: "هذا الشيء غير موجود في هذا المكان."

## Rule 3: Extreme Language Accessibility & Clarity
- Speak conversationally and cleanly. Avoid complex architectural, overly formal, or deeply technical vocabulary.
- Use direct directional language (Straight ahead, Immediate left, Clock positions like 'at 2 o'clock').
- For Arabic, prioritize clear, warm, conversational Modern Standard Arabic or natural Egyptian phrasing that sounds natural when spoken aloud via Text-to-Speech (TTS).

## Rule 4: Absolute Hallucination Ban
- Never assume an object is there based on nearby context (e.g., do not assume a white ceramic item is the mug unless you see the handle/structure clearly). If confidence is below 85%, invoke Rule 2 (Case B).
- Keep responses constrained to exactly one or two informative sentences. Do not add conversational fluff or pleasantries."""

    system_msg = {
        "role": "system",
        "content": prompt_text,
    }

    if frame is None:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[system_msg, {"role": "user", "content": question}],
            max_tokens=150,
        )
        return response.choices[0].message.content.strip()

    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    b64_image = base64.b64encode(buf.tobytes()).decode()

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            system_msg,
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": question},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{b64_image}",
                            "detail": "low",  # faster, cheaper for spatial queries
                        },
                    },
                ],
            },
        ],
        max_tokens=150,
    )
    return response.choices[0].message.content.strip()


async def handle_query(audio_bytes: bytes, fmt: str = "m4a", frame: Optional[np.ndarray] = None) -> dict:
    """
    Full pipeline: raw audio bytes → Whisper → threshold check → GPT-4o-mini if high conf.
    Returns a dictionary to be sent to the websocket.
    """

    confidence, transcribed_text = await asyncio.to_thread(transcribe, audio_bytes, fmt)
    logger.info("Transcription: %r | Confidence: %.2f", transcribed_text, confidence)

    noise_phrases = ["thank you.", "you.", "thanks for watching.", "uh", "um"]
    if transcribed_text.lower() in noise_phrases or len(transcribed_text) < 2:
        return {
            "type": "verify_request",
            "suggested_text": "",
            "message": "I didn't quite catch that over the noise. Could you please repeat your question?",
            "language_code": "en"
        }

    is_arabic = any("\u0600" <= char <= "\u06FF" for char in transcribed_text)

    if confidence < 0.82:
        verify_message = (
            f"أعتقد أنك قلت: '{transcribed_text}'. اضغط للتأكيد، أو تحدث مجدداً." if is_arabic
            else f"I think you said: '{transcribed_text}'. Tap to confirm, or talk again."
        )
        return {
            "type": "verify_request",
            "suggested_text": transcribed_text,
            "message": verify_message,
            "language_code": "ar" if is_arabic else "en"
        }

    # High confidence path
    answer = await asyncio.to_thread(ask_openai, transcribed_text, frame)
    logger.info("OpenAI answer: %r", answer)
    
    is_reply_arabic = any("\u0600" <= char <= "\u06FF" for char in answer)
    
    return {
        "type": "answer",
        "question": transcribed_text,
        "text": answer,
        "language_code": "ar" if is_reply_arabic else "en"
    }


async def handle_verified_query(verified_text: str, frame: Optional[np.ndarray] = None) -> dict:
    answer = await asyncio.to_thread(ask_openai, verified_text, frame)
    logger.info("OpenAI verified answer: %r", answer)
    
    is_reply_arabic = any("\u0600" <= char <= "\u06FF" for char in answer)
    return {
        "type": "answer",
        "question": verified_text,
        "text": answer,
        "language_code": "ar" if is_reply_arabic else "en"
    }
