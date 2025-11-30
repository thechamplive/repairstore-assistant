import sounddevice as sd
import numpy as np
from faster_whisper import WhisperModel
import queue
import threading
import json
from intent_extractor import extract_intent_with_context  # ← Changed from extract_intent
from conversation_manager import ConversationManager      # ← NEW import
import webrtcvad  # Make sure you installed: pip install webrtcvad
from response_generator import generate_response
from difflib import SequenceMatcher  # For similarity checking
from piper_tts_engine import speak_with_piper

# -------------------------
# 1️⃣ Load Whisper model
# -------------------------
print("Loading Whisper model...")
try:
    model = WhisperModel("small", device="cuda")
    print("✅ Whisper using GPU")
except:
    model = WhisperModel("small", device="cpu")
    print("⚠️ Whisper using CPU")

# -------------------------
# 2️⃣ Initialize VAD (Voice Activity Detection)
# -------------------------
vad = webrtcvad.Vad(2)  # Aggressiveness: 2 for better silence detection

# -------------------------
# 3️⃣ Audio config
# -------------------------
samplerate = 16000
blocksize = 480  # 30ms for VAD (must be 10ms, 20ms, or 30ms)
audio_queue = queue.Queue()

# -------------------------
# 4️⃣ Audio callback (runs in audio thread)
# -------------------------
def callback(indata, frames, time, status):
    """
    This runs every time audio is captured.
    Just save it to the queue - don't process here!
    """
    if status:
        print(f"⚠️ Audio status: {status}")
    
    # Copy the first channel (mono audio) to queue
    audio_queue.put(indata[:, 0].copy())

# -------------------------
# 5️⃣ Helper: Check text similarity
# -------------------------
def text_similarity(text1: str, text2: str) -> float:
    """Returns similarity ratio between 0.0 and 1.0"""
    return SequenceMatcher(None, text1.lower(), text2.lower()).ratio()

# -------------------------
# 6️⃣ Transcription + Intent extraction (separate thread)
# -------------------------
def transcriber():
    """
    Runs in background with full context awareness:
    - Collects audio chunks
    - Uses VAD to detect when user stops speaking
    - Transcribes with Whisper
    - Merges sentence fragments
    - Extracts intent with conversation context
    - Accumulates customer information
    """
    buffer = []
    convo = ConversationManager()  # ← NEW: Create conversation manager
    
    # VAD settings - Improved for better detection
    SILENCE_THRESHOLD = 30  # 30 chunks = 900ms silence
    MIN_SPEECH_LENGTH = samplerate * 0.5  # Minimum 0.5 seconds of speech
    MAX_BUFFER_SIZE = samplerate * 15  # Maximum 15 seconds in buffer
    
    silence_count = 0
    is_speaking = False
    speech_frames = 0  # Count speech frames
    
    print("🎧 Transcription thread started with context awareness")
    print("\n" + "="*60)
    print("🤖 ASSISTANT: Thanks for calling Xpress Cellular Repair! How can I help you today?")
    print("="*60 + "\n")
    convo.greeting_shown = True
    
    while True:
        # Get audio from queue
        try:
            chunk = audio_queue.get(timeout=1)

            # AFTER (GOOD):
            # Only keep buffer if we're speaking or recently spoke
            if is_speaking or silence_count < SILENCE_THRESHOLD:
                buffer.append(chunk)
    
                # Check overflow ONLY if actively building buffer
                if len(buffer) > MAX_BUFFER_SIZE / blocksize:
                    # print("⚠️ Buffer overflow, clearing old audio...")
                    buffer = buffer[-(MAX_BUFFER_SIZE // blocksize):]
            else:
                # Clear buffer during long silence (not speaking)
                if buffer:
                    buffer = []
            
            # -------------------------
            # VAD: Check if this chunk contains speech
            # -------------------------
            audio_int16 = (chunk * 32768).astype(np.int16)
            try:
                is_speech = vad.is_speech(audio_int16.tobytes(), samplerate)
            except:
                is_speech = False
            
            # Update speech state
            if is_speech:
                silence_count = 0
                is_speaking = True
                speech_frames += 1
            else:
                if is_speaking:
                    silence_count += 1
            
            # -------------------------
            # Process when we detect end of speech (silence after speaking)
            # -------------------------
            if is_speaking and silence_count >= SILENCE_THRESHOLD:
                # Check if we have enough speech
                if speech_frames < (MIN_SPEECH_LENGTH / blocksize):
                    print("⏭️ Skipping - too short")
                    buffer = []
                    silence_count = 0
                    is_speaking = False
                    speech_frames = 0
                    continue
                
                total = np.concatenate(buffer)
                
                # Only process if we have at least 1 second of audio
                if len(total) >= samplerate:
                    try:
                        print("\n🔄 Processing speech segment...")
                        
                        # -------------------------
                        # STEP A: Transcribe audio
                        # -------------------------
                        segments, _ = model.transcribe(total, language="en")
                        text = " ".join(seg.text for seg in segments).strip()
                        
                        # Skip if empty
                        if not text:
                            print("⏭️ Skipping - empty transcription")
                            buffer = []
                            silence_count = 0
                            is_speaking = False
                            speech_frames = 0
                            continue
                        
                        # -------------------------
                        # CRITICAL: Check similarity with recent history
                        # -------------------------
                        skip_duplicate = False
                        if convo.history:
                            for recent in convo.history[-3:]:
                                recent_text = recent.get("text", "")
                                similarity = text_similarity(text, recent_text)
                                
                                if similarity > 0.7:
                                    print(f"⏭️ Skipping - {int(similarity*100)}% similar to recent")
                                    skip_duplicate = True
                                    break
                        
                        if skip_duplicate:
                            buffer = []
                            silence_count = 0
                            is_speaking = False
                            speech_frames = 0
                            continue
                        
                        if text:
                            # -------------------------
                            # STEP B: Check if this is a continuation
                            # -------------------------
                            is_continuation = convo.is_likely_continuation(text)
                            if is_continuation:
                                print(f"🔗 Detected continuation, merging with previous...")
                                full_text = convo.get_full_statement(text)
                                print(f"📝 Merged statement: {full_text}")
                                text = full_text
                            else:
                                text = convo.get_full_statement(text)
                            
                            print(f"\n{'='*60}")
                            # print(f"🎤 TRANSCRIBED: {text}")
                            
                            # -------------------------
                            # STEP C: Check if we should respond or wait for more
                            # -------------------------
                            if not convo.should_generate_response(text):
                                print(f"⏸️ Waiting for complete statement...")
                                convo.store_incomplete_fragment(text)
                                convo.add_transcript(text, {"intent": "incomplete"})
                                buffer = []
                                silence_count = 0
                                is_speaking = False
                                speech_frames = 0
                                continue
                            
                            # -------------------------
                            # STEP D: Get conversation context
                            # -------------------------
                            context = convo.get_context_summary()
                            
                            # -------------------------
                            # STEP E: Extract intent WITH full context
                            # -------------------------
                            intent = extract_intent_with_context(text, context)
                            
                            if intent:
                                print(f"\n🧠 EXTRACTED INTENT:")
                                print(json.dumps(intent, indent=2))
                                
                                # Track if this is small talk
                                if intent.get("intent") == "other" and convo.is_small_talk(text):
                                    convo.small_talk_count += 1
                                
                                # Check if we should ask for help after small talk
                                if convo.should_ask_for_help() and intent.get("intent") == "other":
                                    response = "What can I help you with today?"
                                    convo.small_talk_count = 0  # Reset after asking
                                else:
                                    response = generate_response(text, intent, convo.customer_info, context)
                                
                                # print(f"\n🤖 ASSISTANT REPLY:")
                                # print(response)
                            

                                # Then speak it
                                speak_with_piper(
                                    response,
                                    model_path="tts_models/piper/en_US-ryan-high.onnx",
                                    config_path="tts_models/piper/en_US-ryan-high.onnx.json",
                                )

                                # Store the response to prevent duplicates
                                convo.set_response(response)
                                
                                # -------------------------
                                # STEP F: Add to conversation history
                                # -------------------------
                                convo.add_transcript(text, intent)
                                
                                # -------------------------
                                # STEP G: Show accumulated customer information
                                # -------------------------
                                if any(convo.customer_info.values()):
                                    print(f"\n📋 ACCUMULATED CUSTOMER INFO:")
                                    print(json.dumps(convo.customer_info, indent=2))
                            else:
                                print("⚠️ Could not extract intent")
                            
                            print(f"{'='*60}\n")
                    
                    except Exception as e:
                        print(f"❌ Error processing audio: {e}")
                        # Print full traceback for debugging
                        import traceback
                        traceback.print_exc()
                
                # CRITICAL: Clear buffer and reset state immediately
                buffer = []
                silence_count = 0
                is_speaking = False
                speech_frames = 0
                
                # Clear audio queue to prevent old audio processing
                while not audio_queue.empty():
                    try:
                        audio_queue.get_nowait()
                    except:
                        break
        
        except queue.Empty:
            continue

# -------------------------
# 6️⃣ Main function - starts everything
# -------------------------
def main():
    """
    Starts the audio stream and transcription thread
    """
    print("\n" + "="*60)
    print("🔧 REPAIR SHOP VOICE ASSISTANT v3.0")
    print("="*60)
    print("\n✨ New Features:")
    print("  • Full conversation context")
    print("  • Sentence merging")
    print("  • Information accumulation")
    print("  • Smart continuation detection")
    print("\n📋 Listening for:")
    print("  • Appointment requests")
    print("  • Quote requests")
    print("  • Status checks")
    print("  • General questions")
    print("\n💬 Start speaking... (Press Ctrl+C to stop)\n")
    
    # Start transcription thread (daemon=True means it stops when main program stops)
    thread = threading.Thread(target=transcriber, daemon=True)
    thread.start()
    
    # Start audio stream
    try:
        with sd.InputStream(
            channels=1,
            samplerate=samplerate,
            blocksize=blocksize,
            callback=callback
        ):
            # Keep the program running
            while True:
                sd.sleep(1000)
    
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down gracefully...")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()

# -------------------------
# 7️⃣ Run the program
# -------------------------
if __name__ == "__main__":
    main()