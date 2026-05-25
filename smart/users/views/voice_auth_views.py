import os
import tempfile
import whisper
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

# Load the whisper model globally to avoid loading it on every request
model = whisper.load_model("small")

@csrf_exempt
def process_voice_login(request):
    """
    Accepts an audio file, transcribes it using Whisper,
    formats it as an email address (lowercase, no spaces),
    and returns the result as JSON.
    """
    if request.method == 'POST':
        audio_file = request.FILES.get('audio')
        
        if not audio_file:
            return JsonResponse({'error': 'No audio file provided in the request.'}, status=400)

        # Determine the file extension, fallback to .wav if not provided
        ext = os.path.splitext(audio_file.name)[1] if audio_file.name else '.wav'
        
        # Save the audio file temporarily
        fd, temp_path = tempfile.mkstemp(suffix=ext)
        try:
            with os.fdopen(fd, 'wb+') as dest:
                for chunk in audio_file.chunks():
                    dest.write(chunk)
            
            # Pass the saved temporary audio file to the Whisper model for transcription.
            # We use `initial_prompt` to contextualize Whisper so it expects email formatting
            # (including symbols like '@' and extensions like '.com', '.org', '.eg').
            result = model.transcribe(
                temp_path, 
                language='en',
                initial_prompt="Email addresses in lowercase, e.g., bassam@gmail.com, ff@gmail.com, info@company.eg, contact@yahoo.com, test@outlook.com"
            )
            transcribed_text = result.get('text', '')

            # Convert to lowercase and strip outer whitespaces/punctuation
            cleaned = transcribed_text.lower().strip()
            
            # Remove any trailing periods or spaces that Whisper often appends
            cleaned = cleaned.rstrip('.?! ,')

            # Replace verbalized email symbols
            cleaned = cleaned.replace(" at ", "@")
            cleaned = cleaned.replace(" ad ", "@")
            cleaned = cleaned.replace("[at]", "@")
            cleaned = cleaned.replace("(at)", "@")
            cleaned = cleaned.replace("[ad]", "@")
            cleaned = cleaned.replace("(ad)", "@")
            cleaned = cleaned.replace(" @ ", "@")
            
            # Handle "ad" directly adjacent to known email domains (no separator space)
            for domain in ["gmail", "yahoo", "hotmail", "outlook", "icloud", "mail", "company"]:
                cleaned = cleaned.replace(f"ad{domain}", f"@{domain}")
            
            cleaned = cleaned.replace(" dot ", ".")
            cleaned = cleaned.replace("[dot]", ".")
            cleaned = cleaned.replace("(dot)", ".")
            cleaned = cleaned.replace(" . ", ".")

            # Correct common spoken typos for email domains
            cleaned = cleaned.replace("gnail", "gmail")
            cleaned = cleaned.replace("g-mail", "gmail")
            cleaned = cleaned.replace("g mail", "gmail")
            cleaned = cleaned.replace("hot-mail", "hotmail")
            cleaned = cleaned.replace("hot mail", "hotmail")

            # Remove all spaces
            cleaned_email = cleaned.replace(" ", "")

            # Smart Fallback Recovery: If Whisper somehow misses the '@' symbol entirely,
            # but we see a common email domain, automatically insert the '@' right before it.
            if "@" not in cleaned_email:
                for domain in ["gmail", "yahoo", "hotmail", "outlook", "icloud", "mail", "company"]:
                    if domain in cleaned_email:
                        parts = cleaned_email.split(domain, 1)
                        prefix = parts[0]
                        if prefix and not prefix.endswith("@"):
                            cleaned_email = f"{prefix}@{domain}{parts[1]}"
                            break

            # Guarantee there is a dot before common top-level domains if missing
            for tld in [".com", ".eg", ".org", ".net", ".edu"]:
                # If they said "gmail com" it becomes "gmailcom" -> fix to "gmail.com"
                tld_no_dot = tld.replace(".", "")
                if cleaned_email.endswith(tld_no_dot) and not cleaned_email.endswith(tld):
                    cleaned_email = cleaned_email[:-len(tld_no_dot)] + tld
                    break

            # Remove invalid adjacent punctuation directly next to the '@' symbol
            # (e.g. '.@' or '@.' which are invalid email formats), using a loop for multiple occurrences
            while ".@" in cleaned_email:
                cleaned_email = cleaned_email.replace(".@", "@")
            while "@." in cleaned_email:
                cleaned_email = cleaned_email.replace("@.", "@")

            return JsonResponse({'email': cleaned_email})
            
        except Exception as e:
            return JsonResponse({'error': f'An error occurred during transcription: {str(e)}'}, status=500)
            
        finally:
            # Immediately after transcription, delete the temporary audio file
            if os.path.exists(temp_path):
                os.remove(temp_path)

    return JsonResponse({'error': 'Method not allowed. Use POST.'}, status=405)


@csrf_exempt
def process_voice_text(request):
    """
    Accepts an audio file via multipart/form-data under the 'audio' key,
    saves it temporarily, transcribes it using Whisper's 'base' model,
    deletes the temporary file, and returns the raw text in JSON format.
    """
    if request.method == 'POST':
        # Extract audio file with robust error handling
        audio_file = request.FILES.get('audio')
        if not audio_file:
            return JsonResponse({'error': 'No audio file provided under the key "audio".'}, status=400)

        # Securely save the audio file temporarily using local disk
        ext = os.path.splitext(audio_file.name)[1] if audio_file.name else '.wav'
        fd, temp_path = tempfile.mkstemp(suffix=ext)
        try:
            with os.fdopen(fd, 'wb+') as dest:
                for chunk in audio_file.chunks():
                    dest.write(chunk)
            
            # Pass the saved temporary audio file to the Whisper model to transcribe it.
            # The initial_prompt helps Whisper understand this is conversational speech
            # (names, answers, etc.) rather than email addresses.
            result = model.transcribe(
                temp_path,
                language='en',
                initial_prompt="Extract the spoken words. The user is saying a person's name, answering yes or no, or speaking a phone number."
            )
            transcribed_text = result.get('text', '').strip()
            
            # Normalize common fill words / artifacts
            cleaned = transcribed_text.lower().strip()
            cleaned = cleaned.replace(" ad ", " ")
            cleaned = cleaned.replace(" at ", " ")
            cleaned = cleaned.replace(" dot ", " ")
            
            return JsonResponse({'text': cleaned})
            
        except Exception as e:
            return JsonResponse({'error': f'Transcription failed: {str(e)}'}, status=500)
            
        finally:
            # Immediately delete the temporary file from the server
            if os.path.exists(temp_path):
                os.remove(temp_path)

    return JsonResponse({'error': 'Method not allowed. Use POST.'}, status=405)
