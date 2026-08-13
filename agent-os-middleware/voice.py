import os
import io
import requests
import asyncio
import tempfile

try:
    import edge_tts
except ImportError:
    edge_tts = None
    print("Warning: edge_tts not installed. TTS will be disabled.")

try:
    import sounddevice as sd
    import soundfile as sf
    import numpy as np
except ImportError:
    sd = None
    print("Warning: sounddevice/soundfile not installed. Voice recording will be disabled.")

from dotenv import load_dotenv

# Load env from parent jarvis-native directory
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
load_dotenv(env_path)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
TTS_VOICE = os.getenv("TTS_VOICE", "en-US-GuyNeural")

# Temp file for TTS audio (avoid cluttering the project directory)
TTS_AUDIO_PATH = os.path.join(tempfile.gettempdir(), "jarvis_response.mp3")


def record_audio(duration=5, fs=16000):
    """Records audio from the microphone. Returns an in-memory WAV BytesIO."""
    if not sd:
        print("Voice recording unavailable. sounddevice not installed.")
        return None

    print("🎤 Listening...")
    recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='float32')
    sd.wait()
    print("✅ Got it.")

    wav_io = io.BytesIO()
    sf.write(wav_io, recording, fs, format='WAV')
    wav_io.seek(0)
    return wav_io


def transcribe_audio(wav_io):
    """Transcribes audio using Groq's Whisper API (free tier)."""
    if not GROQ_API_KEY:
        print("GROQ_API_KEY not set. Cannot transcribe.")
        return ""

    url = "https://api.groq.com/openai/v1/audio/transcriptions"
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
    files = {"file": ("audio.wav", wav_io.read(), "audio/wav")}
    data = {"model": "whisper-large-v3"}

    try:
        response = requests.post(url, headers=headers, files=files, data=data)
        response.raise_for_status()
        text = response.json().get("text", "")
        return text.strip()
    except Exception as e:
        print(f"STT Error: {e}")
        return ""


async def _speak_async(text, voice=None):
    """Internal async TTS using edge_tts."""
    voice = voice or TTS_VOICE
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(TTS_AUDIO_PATH)
    os.system(f"afplay {TTS_AUDIO_PATH}")


def speak(text):
    """Speaks text aloud using edge_tts (free, no API key needed)."""
    if not edge_tts:
        print(f"[TTS disabled] {text}")
        return

    try:
        asyncio.run(_speak_async(text))
    except Exception as e:
        print(f"TTS Error: {e}")
        print(f"[TTS fallback] {text}")


def listen_and_transcribe(duration=5) -> str:
    """Records audio and returns the transcribed text."""
    wav_io = record_audio(duration)
    if not wav_io:
        return ""
    return transcribe_audio(wav_io)


if __name__ == "__main__":
    # Quick test
    speak("Hello! I am AgentOS, ready for action.")
    print("\nNow testing microphone...")
    text = listen_and_transcribe(3)
    print(f"You said: '{text}'")
