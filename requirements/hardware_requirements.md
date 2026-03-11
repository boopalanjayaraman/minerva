# Minerva — Hardware Code Requirements (Raspberry Pi Zero 2W)

> Python client running on the Pi Zero 2W.
> Authenticates to the backend exclusively via API key (`X-API-Key` header).
> This document covers project structure, component design, concurrency model, all module specs, and device setup.

---

## 1. Hardware Components

| Component | Model | Interface |
|---|---|---|
| Main board | Raspberry Pi Zero 2W | — |
| Microphone | USB microphone or I2S MEMS (e.g. INMP441) | USB or I2S |
| Camera | Pi Camera Module v2 or HQ Camera | CSI ribbon |
| Audio output | USB audio adapter + earphone, or I2S DAC (e.g. MAX98357A) | USB or I2S |
| Power | USB power bank (5V, ≥2A) | USB-C/micro-USB |
| WiFi | Built-in (Pi Zero 2W) | — |

---

## 2. Python Version & OS

| Item | Value |
|---|---|
| OS | Raspberry Pi OS Lite (64-bit, Bookworm) |
| Python | 3.11 (installed via `deadsnakes` PPA or default on Bookworm) |
| Run mode | Single Python process, asyncio event loop + threads |

---

## 3. Project Structure

```
hardware/
├── main.py                  # Entry point — asyncio event loop, wires all components
├── config.py                # All configuration constants (read from .env)
├── session_manager.py       # Session state machine (idle → active → ended)
├── wake_word_detector.py    # OpenWakeWord detector — runs in a background thread
├── audio_streamer.py        # WebSocket audio streaming to/from backend
├── audio_player.py          # Speaker output — plays Gemini audio responses
├── camera_capture.py        # Pi Camera capture + HTTP POST to backend
├── requirements.txt
├── .env                     # Device config (not committed)
├── .env.example
└── minerva.service          # systemd unit for autostart
```

---

## 4. Configuration (`hardware/config.py`)

```python
from dotenv import load_dotenv
import os

load_dotenv()

# Backend
BACKEND_HTTP_URL = os.getenv("BACKEND_HTTP_URL", "https://your-backend.run.app")
BACKEND_WS_URL   = os.getenv("BACKEND_WS_URL",   "wss://your-backend.run.app")
API_KEY          = os.getenv("API_KEY")             # raw device API key — required

# Audio
AUDIO_SAMPLE_RATE  = int(os.getenv("AUDIO_SAMPLE_RATE", "16000"))   # Hz
AUDIO_CHANNELS     = int(os.getenv("AUDIO_CHANNELS", "1"))           # mono
AUDIO_CHUNK_FRAMES = int(os.getenv("AUDIO_CHUNK_FRAMES", "1024"))    # frames per chunk
AUDIO_FORMAT       = "paInt16"                                        # 16-bit PCM

# Wake words (must match model names available in OpenWakeWord)
WAKE_WORD_START   = os.getenv("WAKE_WORD_START",   "start_session")
WAKE_WORD_CAPTURE = os.getenv("WAKE_WORD_CAPTURE", "capture_photo")
WAKE_WORD_END     = os.getenv("WAKE_WORD_END",     "end_session")
WAKE_WORD_THRESHOLD = float(os.getenv("WAKE_WORD_THRESHOLD", "0.7"))

# Camera
CAMERA_JPEG_QUALITY = int(os.getenv("CAMERA_JPEG_QUALITY", "85"))
CAMERA_RESOLUTION   = (int(os.getenv("CAMERA_WIDTH", "1920")),
                        int(os.getenv("CAMERA_HEIGHT", "1080")))

# WebSocket reconnect
WS_RECONNECT_DELAY = float(os.getenv("WS_RECONNECT_DELAY", "3.0"))   # seconds
WS_MAX_RECONNECTS  = int(os.getenv("WS_MAX_RECONNECTS", "5"))
```

**`.env.example`:**
```
BACKEND_HTTP_URL=https://your-backend.run.app
BACKEND_WS_URL=wss://your-backend.run.app
API_KEY=your-raw-device-api-key

AUDIO_SAMPLE_RATE=16000
AUDIO_CHANNELS=1
AUDIO_CHUNK_FRAMES=1024

CAMERA_JPEG_QUALITY=85
CAMERA_WIDTH=1920
CAMERA_HEIGHT=1080

WAKE_WORD_THRESHOLD=0.7
WS_RECONNECT_DELAY=3.0
WS_MAX_RECONNECTS=5
```

---

## 5. Concurrency Model

The hardware client runs one asyncio event loop. Blocking I/O (microphone read, audio playback, wake word inference) runs in separate threads and communicates with the event loop via thread-safe queues.

```
Main thread (asyncio event loop)
│
├── audio_streamer          — asyncio coroutine: WebSocket send/receive loop
├── camera_capture          — asyncio coroutine: HTTP POST (on demand)
│
├── Thread: wake_word_detector
│     Reads mic audio chunks → infers wake word
│     On detection: puts event into asyncio.Queue (thread-safe)
│
├── Thread: mic_reader
│     Reads PyAudio stream → puts raw PCM chunks into asyncio.Queue
│     audio_streamer reads from this queue and sends over WebSocket
│
└── Thread: audio_player
      Reads Gemini audio bytes from asyncio.Queue
      Plays them via PyAudio output stream
```

**Queue types:**
- `wake_event_queue: asyncio.Queue` — wake word events (strings: `"start"`, `"capture"`, `"end"`)
- `mic_audio_queue: asyncio.Queue` — raw PCM bytes from microphone (populated while session active)
- `playback_queue: asyncio.Queue` — binary audio chunks from Gemini to play on speaker

---

## 6. Session State Machine (`hardware/session_manager.py`)

```
         ┌─────────────┐
         │    IDLE      │  ◀─── waiting for "start session" wake word
         └──────┬───────┘
                │ "start session" detected
                ▼
         ┌─────────────┐
         │   STARTING   │  POST /api/sessions/start → receive session_id
         └──────┬───────┘  Connect WebSocket
                │ WebSocket connected
                ▼
         ┌─────────────┐
         │   ACTIVE     │  streaming mic audio over WebSocket
         └──────┬───────┘  "capture photo" → camera_capture.capture()
                │          "Gemini, any comments?" → handled by Gemini Live (no local action)
                │ "end session" detected
                ▼
         ┌─────────────┐
         │   ENDING     │  Disconnect WebSocket
         └──────┬───────┘  POST /api/sessions/{id}/end
                │
                ▼
         ┌─────────────┐
         │    IDLE      │  session_id cleared, ready for next encounter
         └─────────────┘
```

### State fields

```python
class SessionState:
    status: str        # "idle" | "starting" | "active" | "ending"
    session_id: str | None
    ws_connected: bool
```

### Methods

```python
class SessionManager:
    async def start_session() -> str | None
        # POST /api/sessions/start
        # Returns session_id or None on failure

    async def end_session() -> bool
        # POST /api/sessions/{id}/end
        # Returns True on success

    def get_session_id() -> str | None
    def is_active() -> bool
    def set_status(status: str)
```

---

## 7. Wake Word Detector (`hardware/wake_word_detector.py`)

### Library
[OpenWakeWord](https://github.com/dscripka/openWakeWord) — runs fully on-device, no cloud call.

### Custom wake word models
OpenWakeWord ships with pre-trained models for common phrases. For `"start session"`, `"capture photo"`, `"end session"`, custom models must be trained using OpenWakeWord's training pipeline (Google Colab notebook provided in the repo) and saved as `.onnx` files.

**Model files location:** `hardware/models/`
```
hardware/models/
├── start_session.onnx
├── capture_photo.onnx
└── end_session.onnx
```

### Implementation

```python
import threading
import pyaudio
import numpy as np
from openwakeword.model import Model
import asyncio
from config import (AUDIO_SAMPLE_RATE, AUDIO_CHUNK_FRAMES,
                    WAKE_WORD_START, WAKE_WORD_CAPTURE, WAKE_WORD_END,
                    WAKE_WORD_THRESHOLD)

class WakeWordDetector:
    """
    Runs in a daemon thread.
    Continuously reads mic audio and runs OpenWakeWord inference.
    On detection, puts a string event into wake_event_queue.
    Does NOT stream audio to backend — that is handled by audio_streamer.
    """

    def __init__(self, wake_event_queue: asyncio.Queue, loop: asyncio.AbstractEventLoop):
        self.wake_event_queue = wake_event_queue
        self.loop = loop
        self._stop = threading.Event()

        self.model = Model(
            wakeword_models=[
                "models/start_session.onnx",
                "models/capture_photo.onnx",
                "models/end_session.onnx",
            ],
            inference_framework="onnx",
        )

    def start(self):
        t = threading.Thread(target=self._run, daemon=True)
        t.start()

    def stop(self):
        self._stop.set()

    def _run(self):
        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=AUDIO_SAMPLE_RATE,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=AUDIO_CHUNK_FRAMES,
        )
        try:
            while not self._stop.is_set():
                chunk = stream.read(AUDIO_CHUNK_FRAMES, exception_on_overflow=False)
                audio_array = np.frombuffer(chunk, dtype=np.int16)

                predictions = self.model.predict(audio_array)

                for model_name, score in predictions.items():
                    if score >= WAKE_WORD_THRESHOLD:
                        event = self._map_model_to_event(model_name)
                        if event:
                            # Thread-safe: post into asyncio event loop
                            asyncio.run_coroutine_threadsafe(
                                self.wake_event_queue.put(event), self.loop
                            )
        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()

    @staticmethod
    def _map_model_to_event(model_name: str) -> str | None:
        mapping = {
            "start_session": "start",
            "capture_photo": "capture",
            "end_session":   "end",
        }
        return mapping.get(model_name)
```

### Behaviour rules
- Wake word detector runs **always** — even when a session is active — so "end session" and "capture photo" can be detected during streaming.
- After detecting `"start"`, the model is temporarily suppressed for 3 seconds to avoid double-firing.
- The wake word detector does **not** consume audio from the mic streamer queue. It has its own PyAudio stream on the same device. Both can read from the same USB microphone simultaneously using separate PyAudio input streams (PyAudio allows this).
- If the session is already `ACTIVE` and `"start"` is detected again, the event is ignored.
- If the session is `IDLE` and `"end"` or `"capture"` is detected, the events are ignored.

---

## 8. Mic Reader Thread

A separate thread reads raw PCM from the microphone and populates `mic_audio_queue`. This queue is consumed by `audio_streamer` to send audio over WebSocket.

```python
class MicReader:
    """
    Reads raw PCM from microphone into mic_audio_queue.
    Only runs (produces data) when session is ACTIVE.
    """

    def __init__(self, mic_audio_queue: asyncio.Queue,
                 loop: asyncio.AbstractEventLoop,
                 session_manager: SessionManager):
        self.queue = mic_audio_queue
        self.loop = loop
        self.session_manager = session_manager
        self._stop = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self._stop.set()

    def _run(self):
        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=AUDIO_SAMPLE_RATE,
            channels=AUDIO_CHANNELS,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=AUDIO_CHUNK_FRAMES,
        )
        try:
            while not self._stop.is_set():
                chunk = stream.read(AUDIO_CHUNK_FRAMES, exception_on_overflow=False)
                if self.session_manager.is_active():
                    asyncio.run_coroutine_threadsafe(
                        self.queue.put(chunk), self.loop
                    )
        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()
```

---

## 9. Audio Streamer (`hardware/audio_streamer.py`)

Manages the WebSocket connection to the backend. Sends microphone PCM and receives Gemini audio responses.

### Connection

```python
import websockets
from config import BACKEND_WS_URL, API_KEY, WS_RECONNECT_DELAY, WS_MAX_RECONNECTS

WS_URL_TEMPLATE = f"{BACKEND_WS_URL}/ws/session/{{session_id}}?api_key={API_KEY}"
```

The API key is passed as a query parameter — the backend WebSocket endpoint accepts `?api_key=<raw_key>` because standard WebSocket handshakes cannot include custom headers from browser clients. The Python `websockets` library on the Pi can send headers, but using query params keeps the auth mechanism consistent between Pi and browser clients.

### Behaviour

```python
class AudioStreamer:
    """
    Maintains a WebSocket connection for the duration of an active session.
    - Sends task: reads from mic_audio_queue → sends binary PCM frames over WebSocket.
    - Receive task: receives binary audio from backend → puts into playback_queue.
    - On disconnect: attempts reconnect up to WS_MAX_RECONNECTS times.
    - On session end: gracefully closes WebSocket.
    """

    def __init__(self,
                 session_id: str,
                 mic_audio_queue: asyncio.Queue,
                 playback_queue: asyncio.Queue):
        self.session_id = session_id
        self.mic_audio_queue = mic_audio_queue
        self.playback_queue = playback_queue
        self._ws = None
        self._stop = asyncio.Event()

    async def run(self):
        url = WS_URL_TEMPLATE.format(session_id=self.session_id)
        reconnect_count = 0

        while not self._stop.is_set() and reconnect_count <= WS_MAX_RECONNECTS:
            try:
                async with websockets.connect(url) as ws:
                    self._ws = ws
                    reconnect_count = 0
                    await asyncio.gather(
                        self._send_loop(ws),
                        self._receive_loop(ws),
                    )
            except (websockets.ConnectionClosed, OSError):
                if self._stop.is_set():
                    break
                reconnect_count += 1
                await asyncio.sleep(WS_RECONNECT_DELAY)

        self._ws = None

    async def _send_loop(self, ws):
        """Drain mic_audio_queue and send binary PCM frames."""
        while not self._stop.is_set():
            try:
                chunk = await asyncio.wait_for(self.mic_audio_queue.get(), timeout=0.5)
                await ws.send(chunk)
            except asyncio.TimeoutError:
                continue

    async def _receive_loop(self, ws):
        """Receive binary audio from backend and queue for playback."""
        async for message in ws:
            if isinstance(message, bytes):
                await self.playback_queue.put(message)
            # Text messages (transcript updates) are informational — log only
            elif isinstance(message, str):
                print(f"[transcript] {message}")

    async def close(self):
        self._stop.set()
        if self._ws:
            await self._ws.close()
```

---

## 10. Audio Player (`hardware/audio_player.py`)

Plays Gemini audio responses through the speaker. Runs in a thread consuming `playback_queue`.

```python
class AudioPlayer:
    """
    Daemon thread.
    Reads binary PCM audio from playback_queue and plays via PyAudio output stream.
    Audio format matches backend output: PCM 16kHz, 16-bit, mono.
    """

    def __init__(self, playback_queue: asyncio.Queue, loop: asyncio.AbstractEventLoop):
        self.queue = playback_queue
        self.loop = loop
        self._stop = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self._stop.set()

    def _run(self):
        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=AUDIO_SAMPLE_RATE,
            channels=AUDIO_CHANNELS,
            format=pyaudio.paInt16,
            output=True,
        )
        try:
            while not self._stop.is_set():
                future = asyncio.run_coroutine_threadsafe(
                    self._get_chunk(), self.loop
                )
                try:
                    chunk = future.result(timeout=1.0)
                    if chunk:
                        stream.write(chunk)
                except Exception:
                    continue
        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()

    async def _get_chunk(self) -> bytes | None:
        try:
            return await asyncio.wait_for(self.queue.get(), timeout=0.5)
        except asyncio.TimeoutError:
            return None
```

---

## 11. Camera Capture (`hardware/camera_capture.py`)

Captures a JPEG from the Pi Camera and POSTs it to the backend as `multipart/form-data`.

```python
import httpx
from picamera2 import Picamera2
from datetime import datetime
from config import BACKEND_HTTP_URL, API_KEY, CAMERA_JPEG_QUALITY, CAMERA_RESOLUTION

ATTACH_URL = f"{BACKEND_HTTP_URL}/api/sessions/{{session_id}}/attachments"

async def capture_and_upload(session_id: str) -> bool:
    """
    Capture a JPEG frame from Pi Camera and upload to backend.
    Returns True on success, False on failure.
    Auth: X-API-Key header.
    """
    jpeg_bytes = _capture_jpeg()
    if not jpeg_bytes:
        print("[camera] Capture failed — no bytes returned")
        return False

    url = ATTACH_URL.format(session_id=session_id)
    filename = f"capture_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.jpg"

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            url,
            headers={"X-API-Key": API_KEY},
            files={"file": (filename, jpeg_bytes, "image/jpeg")},
            data={"source": "hardware"},
        )

    if response.status_code == 200:
        print(f"[camera] Photo uploaded: {response.json().get('attachment_id')}")
        return True
    else:
        print(f"[camera] Upload failed: {response.status_code} {response.text}")
        return False


def _capture_jpeg() -> bytes | None:
    """Synchronous Pi Camera capture. Returns JPEG bytes."""
    try:
        cam = Picamera2()
        config = cam.create_still_configuration(
            main={"size": CAMERA_RESOLUTION, "format": "RGB888"}
        )
        cam.configure(config)
        cam.start()

        import time
        time.sleep(0.5)          # allow auto-exposure to settle

        jpeg_bytes = cam.capture_array()
        cam.stop()
        cam.close()

        # Convert numpy array to JPEG bytes
        import io
        from PIL import Image
        img = Image.fromarray(jpeg_bytes)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=CAMERA_JPEG_QUALITY)
        return buf.getvalue()

    except Exception as e:
        print(f"[camera] Error: {e}")
        return None
```

**Notes:**
- `Picamera2` is the modern Pi Camera library (replaces deprecated `picamera`). Works with Pi Camera v2 and HQ Camera on Bookworm OS.
- Camera is opened, captures one frame, then immediately closed. Not held open between captures to avoid resource lock.
- `PIL`/`Pillow` converts the numpy RGB array to JPEG with configurable quality.

---

## 12. Session Manager (`hardware/session_manager.py`)

Handles HTTP calls to start and end sessions. Owns the state machine.

```python
import httpx
from config import BACKEND_HTTP_URL, API_KEY

START_URL = f"{BACKEND_HTTP_URL}/api/sessions/start"
END_URL   = f"{BACKEND_HTTP_URL}/api/sessions/{{session_id}}/end"

HEADERS = {"X-API-Key": API_KEY, "Content-Type": "application/json"}

class SessionManager:
    def __init__(self):
        self.status = "idle"
        self.session_id: str | None = None

    def is_active(self) -> bool:
        return self.status == "active"

    def get_session_id(self) -> str | None:
        return self.session_id

    def set_status(self, status: str):
        self.status = status
        print(f"[session] Status → {status}")

    async def start_session(self) -> str | None:
        """POST /api/sessions/start. Returns session_id or None on failure."""
        self.set_status("starting")
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.post(START_URL, headers=HEADERS)
            r.raise_for_status()
            data = r.json()
            self.session_id = data["session_id"]
            self.set_status("active")
            print(f"[session] Started: {self.session_id}")
            return self.session_id
        except Exception as e:
            print(f"[session] Start failed: {e}")
            self.set_status("idle")
            return None

    async def end_session(self) -> bool:
        """POST /api/sessions/{id}/end. Returns True on success."""
        if not self.session_id:
            return False
        self.set_status("ending")
        try:
            url = END_URL.format(session_id=self.session_id)
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.post(url, headers=HEADERS)
            r.raise_for_status()
            print(f"[session] Ended: {self.session_id}")
            return True
        except Exception as e:
            print(f"[session] End failed: {e}")
            return False
        finally:
            self.session_id = None
            self.set_status("idle")
```

---

## 13. Main Entry Point (`hardware/main.py`)

Wires all components and runs the asyncio event loop.

```python
import asyncio
import signal
from session_manager import SessionManager
from wake_word_detector import WakeWordDetector
from mic_reader import MicReader
from audio_streamer import AudioStreamer
from audio_player import AudioPlayer
from camera_capture import capture_and_upload

async def main():
    loop = asyncio.get_running_loop()

    # Shared queues
    wake_event_queue = asyncio.Queue()
    mic_audio_queue  = asyncio.Queue(maxsize=100)   # bounded to avoid memory growth
    playback_queue   = asyncio.Queue(maxsize=100)

    # Components
    session_mgr = SessionManager()

    detector = WakeWordDetector(wake_event_queue, loop)
    mic      = MicReader(mic_audio_queue, loop, session_mgr)
    player   = AudioPlayer(playback_queue, loop)

    # Start background threads
    detector.start()
    mic.start()
    player.start()

    print("[minerva] Ready. Say 'start session' to begin.")

    streamer: AudioStreamer | None = None
    streamer_task: asyncio.Task | None = None

    async def handle_start():
        nonlocal streamer, streamer_task
        if session_mgr.is_active():
            return
        session_id = await session_mgr.start_session()
        if not session_id:
            return
        # Clear stale audio
        while not mic_audio_queue.empty():
            mic_audio_queue.get_nowait()
        streamer = AudioStreamer(session_id, mic_audio_queue, playback_queue)
        streamer_task = asyncio.create_task(streamer.run())

    async def handle_capture():
        if not session_mgr.is_active():
            return
        asyncio.create_task(capture_and_upload(session_mgr.get_session_id()))

    async def handle_end():
        nonlocal streamer, streamer_task
        if not session_mgr.is_active():
            return
        if streamer:
            await streamer.close()
        if streamer_task:
            streamer_task.cancel()
        await session_mgr.end_session()
        streamer = None
        streamer_task = None

    # Wake event dispatch loop
    event_handlers = {
        "start":   handle_start,
        "capture": handle_capture,
        "end":     handle_end,
    }

    # Graceful shutdown on SIGINT / SIGTERM
    shutdown = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, shutdown.set)

    while not shutdown.is_set():
        try:
            event = await asyncio.wait_for(wake_event_queue.get(), timeout=0.5)
            handler = event_handlers.get(event)
            if handler:
                await handler()
        except asyncio.TimeoutError:
            continue

    # Clean shutdown
    if session_mgr.is_active():
        await handle_end()
    detector.stop()
    mic.stop()
    player.stop()
    print("[minerva] Shutdown complete.")


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 14. `requirements.txt`

```
pyaudio>=0.2.14
websockets>=12.0
httpx>=0.27.0
openwakeword>=0.6.0
numpy>=1.26.0
picamera2>=0.3.19
Pillow>=10.0.0
python-dotenv>=1.0.0

# onnxruntime — Pi Zero 2W (ARM64) requires the aarch64 wheel
# Install separately if pip fails:
# pip install onnxruntime (or onnxruntime-lite for lower memory)
onnxruntime>=1.17.0
```

**Notes on Pi Zero 2W installation:**
- `pyaudio` requires `portaudio19-dev`: `sudo apt install portaudio19-dev`
- `picamera2` comes pre-installed on Raspberry Pi OS Bookworm; otherwise: `sudo apt install python3-picamera2`
- `onnxruntime` on ARM64: use `pip install onnxruntime` — the official wheel supports aarch64 from v1.16+
- `openwakeword` custom models (`.onnx`) must be trained separately via the OpenWakeWord training repo

---

## 15. Device Setup Guide

### 15.1 Raspberry Pi OS Setup

```bash
# Flash Raspberry Pi OS Lite (64-bit, Bookworm) to SD card using Raspberry Pi Imager
# Enable SSH and WiFi in Imager settings before flashing

# SSH into Pi
ssh pi@<pi-ip-address>

# Update
sudo apt update && sudo apt upgrade -y

# System dependencies
sudo apt install -y \
    python3.11 python3.11-venv python3-pip \
    portaudio19-dev \
    libcamera-dev \
    git

# Enable Pi Camera (if not already enabled)
sudo raspi-config
# → Interface Options → Camera → Enable

# Clone the monorepo (hardware folder only needed)
git clone https://github.com/your-org/minerva.git
cd minerva/hardware
```

### 15.2 Python Environment

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Copy and fill config
cp .env.example .env
nano .env     # set BACKEND_HTTP_URL, BACKEND_WS_URL, API_KEY
```

### 15.3 Wake Word Models

```bash
# Download or copy trained .onnx model files
mkdir -p models
# Place start_session.onnx, capture_photo.onnx, end_session.onnx here
# Training guide: https://github.com/dscripka/openWakeWord/tree/main/docs
```

### 15.4 Verify Audio Devices

```bash
# List audio input devices
python3 -c "import pyaudio; pa = pyaudio.PyAudio(); [print(pa.get_device_info_by_index(i)) for i in range(pa.get_device_count())]"

# Test microphone recording (5 seconds)
arecord -d 5 -r 16000 -c 1 -f S16_LE test.wav && aplay test.wav

# Test speaker output
speaker-test -t sine -f 440 -c 1
```

### 15.5 Run Manually

```bash
cd minerva/hardware
source .venv/bin/activate
python main.py
```

---

## 16. systemd Autostart (`hardware/minerva.service`)

Install so the client starts automatically on boot and restarts on crash.

```ini
[Unit]
Description=Minerva Hardware Client
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/minerva/hardware
EnvironmentFile=/home/pi/minerva/hardware/.env
ExecStart=/home/pi/minerva/hardware/.venv/bin/python main.py
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

**Install the service:**
```bash
sudo cp minerva.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable minerva
sudo systemctl start minerva

# View logs
journalctl -u minerva -f
```

---

## 17. API Calls Summary

All HTTP and WebSocket calls use `X-API-Key: <raw_key>` header (or `?api_key=<key>` for WebSocket).

| Call | Method | Auth | When |
|---|---|---|---|
| Start session | `POST /api/sessions/start` | `X-API-Key` header | "start session" wake word |
| Connect audio stream | `WS /ws/session/{id}?api_key=<key>` | Query param | After start session succeeds |
| Upload photo | `POST /api/sessions/{id}/attachments` | `X-API-Key` header | "capture photo" wake word |
| End session | `POST /api/sessions/{id}/end` | `X-API-Key` header | "end session" wake word |

No other backend endpoints are called by the hardware client.

---

## 18. Error Handling

| Failure | Behaviour |
|---|---|
| `start_session` HTTP fails | Log error, remain IDLE, announce via speaker if TTS available |
| WebSocket connection fails | Retry up to `WS_MAX_RECONNECTS` times with `WS_RECONNECT_DELAY` |
| WebSocket drops mid-session | Auto-reconnect with same `session_id` (session remains open on backend) |
| Photo upload fails | Log error, continue session (non-fatal) |
| `end_session` HTTP fails | Log error, reset to IDLE anyway — session can be ended manually from web UI |
| Camera not found | Log error, skip capture, continue session |
| Mic overflow | `exception_on_overflow=False` in PyAudio — silently drops overflow frames |
| Wake word double-fire | 3-second suppression window after any wake word detection |

---

## 19. Console Output Conventions

Prefix all log output with the component name in brackets for easy `journalctl` filtering:

```
[minerva] Ready. Say 'start session' to begin.
[wake]    Detected: start_session (score=0.92)
[session] Status → starting
[session] Started: 7d44b88c-4199-4bad-97dc-d78268e01398
[ws]      Connected to wss://backend.run.app/ws/session/7d44b88c-...
[mic]     Streaming audio...
[wake]    Detected: capture_photo (score=0.88)
[camera]  Photo uploaded: a3f8c12d-...
[wake]    Detected: end_session (score=0.95)
[ws]      Closed
[session] Ended: 7d44b88c-...
[session] Status → idle
[minerva] Ready. Say 'start session' to begin.
```

---

*Document version: 1.0 — Hardware client implementation spec for Minerva Pi Zero 2W*
