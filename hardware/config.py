from dotenv import load_dotenv
import os

load_dotenv()

# Backend
BACKEND_HTTP_URL = os.getenv("BACKEND_HTTP_URL", "http://localhost:8000")
BACKEND_WS_URL   = os.getenv("BACKEND_WS_URL",   "ws://localhost:8000")
API_KEY          = os.getenv("API_KEY")             # raw device API key — required

# Audio
AUDIO_SAMPLE_RATE  = int(os.getenv("AUDIO_SAMPLE_RATE", "16000"))
AUDIO_CHANNELS     = int(os.getenv("AUDIO_CHANNELS", "1"))
AUDIO_CHUNK_FRAMES = int(os.getenv("AUDIO_CHUNK_FRAMES", "1024"))

# Wake words — clinical session
WAKE_WORD_START     = os.getenv("WAKE_WORD_START",   "start_session")
WAKE_WORD_CAPTURE   = os.getenv("WAKE_WORD_CAPTURE", "capture_photo")
WAKE_WORD_END       = os.getenv("WAKE_WORD_END",     "end_session")

# Wake words — quick consult
WAKE_WORD_NEW_QUESTION = os.getenv("WAKE_WORD_NEW_QUESTION", "new_question")
WAKE_WORD_END_QUESTION = os.getenv("WAKE_WORD_END_QUESTION", "end_question")

WAKE_WORD_THRESHOLD = float(os.getenv("WAKE_WORD_THRESHOLD", "0.7"))

# Camera
CAMERA_JPEG_QUALITY = int(os.getenv("CAMERA_JPEG_QUALITY", "85"))
CAMERA_RESOLUTION   = (
    int(os.getenv("CAMERA_WIDTH", "1920")),
    int(os.getenv("CAMERA_HEIGHT", "1080")),
)

# Video streaming (clinical sessions — frames sent to Gemini at this rate)
VIDEO_STREAM_FPS = float(os.getenv("VIDEO_STREAM_FPS", "1"))

# WebSocket reconnect
WS_RECONNECT_DELAY = float(os.getenv("WS_RECONNECT_DELAY", "3.0"))
WS_MAX_RECONNECTS  = int(os.getenv("WS_MAX_RECONNECTS", "5"))
