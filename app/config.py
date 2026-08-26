import os
from dotenv import load_dotenv

load_dotenv()

# ---- LLM (Groq — free tier, very fast Llama models) ----
# Get a free key at https://console.groq.com/keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

# ---- STT (faster-whisper — runs locally, 100% free, no API key) ----
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")  # tiny/base/small
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

# ---- TTS (edge-tts — free, uses Microsoft Edge's online voices, no key) ----
TTS_VOICE = os.getenv("TTS_VOICE", "en-US-AriaNeural")

# ---- Audio format expected by the ESP32 firmware ----
AUDIO_SAMPLE_RATE = 16000
AUDIO_CHANNELS = 1
AUDIO_SAMPLE_WIDTH = 2  # 16-bit PCM

# ---- Storage ----
AUDIO_CACHE_DIR = os.getenv("AUDIO_CACHE_DIR", "./audio_cache")
os.makedirs(AUDIO_CACHE_DIR, exist_ok=True)

# ---- Server ----
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", f"http://localhost:{PORT}")

# ---- Simple device auth (optional but recommended) ----
DEVICE_SHARED_SECRET = os.getenv("DEVICE_SHARED_SECRET", "")
