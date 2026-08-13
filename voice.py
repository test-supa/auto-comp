import os
import io
import requests
import asyncio
import edge_tts
from dotenv import load_dotenv

try:
    import sounddevice as sd
    import soundfile as sf
    import numpy as np
except ImportError:
    print("Please install sounddevice, soundfile, and numpy for voice support.")

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

def record_audio(duration=5, fs=16000):
    """Records audio from the microphone for a given duration."""
    print("Listening...")
    recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='float32')
    sd.wait()
    print("Done listening.")
    
    # Save to in-memory WAV file
    wav_io = io.BytesIO()
    sf.write(wav_io, recording, fs, format='WAV')
    wav_io.seek(0)
    return wav_io

def transcribe_audio_groq(wav_io):
    """Transcribes audio using Groq's Whisper API."""
    if not GROQ_API_KEY:
        return "GROQ API KEY not set."
        
    url = "https://api.groq.com/openai/v1/audio/transcriptions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}"
    }
    files = {
        "file": ("audio.wav", wav_io.read(), "audio/wav")
    }
    data = {
        "model": "whisper-large-v3"
    }
    
    try:
        response = requests.post(url, headers=headers, files=files, data=data)
        response.raise_for_status()
        return response.json().get("text", "")
    except Exception as e:
        print(f"STT Error: {e}")
        return ""

async def speak_text(text, voice="en-US-GuyNeural"):
    """Speaks text using edge-tts."""
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save("response.mp3")
    
    # Play using afplay on macOS
    os.system("afplay response.mp3")
    
def speak_text_sync(text):
    asyncio.run(speak_text(text))

if __name__ == "__main__":
    # Test STT
    # audio = record_audio(3)
    # text = transcribe_audio_groq(audio)
    # print(f"You said: {text}")
    
    # Test TTS
    speak_text_sync("Hello! I am Jarvis Native, ready for action.")
