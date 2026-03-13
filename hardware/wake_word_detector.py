import asyncio
import threading
import time
from typing import Optional

import numpy as np
import pyaudio
from openwakeword.model import Model

from config import (
    AUDIO_SAMPLE_RATE,
    AUDIO_CHUNK_FRAMES,
    WAKE_WORD_THRESHOLD,
)

# Map model filename stem → event name
MODEL_FILES = [
    "models/start_session.onnx",
    "models/capture_photo.onnx",
    "models/end_session.onnx",
    "models/new_question.onnx",
    "models/end_question.onnx",
]

EVENT_MAP = {
    "start_session": "start",          # "Minerva New Session"
    "capture_photo": "capture",        # "Minerva, Capture Photo"
    "end_session":   "end",            # "Minerva End Session"
    "new_question":  "new_question",   # "Minerva New Question"
    "end_question":  "end_question",   # "Minerva End Question"
}

SUPPRESSION_SECONDS = 3.0  # ignore wake words for this long after any detection


class WakeWordDetector:
    """
    Daemon thread.
    Continuously reads mic audio, runs OpenWakeWord inference.
    On detection, posts a string event into wake_event_queue (thread-safe).
    """

    def __init__(self, wake_event_queue: asyncio.Queue, loop: asyncio.AbstractEventLoop):
        self.wake_event_queue = wake_event_queue
        self.loop = loop
        self._stop = threading.Event()
        self._last_detection: float = 0.0

        self.model = Model(
            wakeword_models=MODEL_FILES,
            inference_framework="onnx",
        )

    def start(self) -> None:
        t = threading.Thread(target=self._run, daemon=True, name="wake-word-detector")
        t.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=AUDIO_SAMPLE_RATE,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=AUDIO_CHUNK_FRAMES,
        )
        print("[wake]    Detector started — listening for wake words.")
        try:
            while not self._stop.is_set():
                chunk = stream.read(AUDIO_CHUNK_FRAMES, exception_on_overflow=False)
                audio_array = np.frombuffer(chunk, dtype=np.int16)

                # Suppression window: ignore detections within SUPPRESSION_SECONDS of last one
                if time.monotonic() - self._last_detection < SUPPRESSION_SECONDS:
                    continue

                predictions = self.model.predict(audio_array)

                for model_name, score in predictions.items():
                    if score >= WAKE_WORD_THRESHOLD:
                        event = EVENT_MAP.get(model_name)
                        if event:
                            print(f"[wake]    Detected: {model_name} (score={score:.2f})")
                            self._last_detection = time.monotonic()
                            asyncio.run_coroutine_threadsafe(
                                self.wake_event_queue.put(event), self.loop
                            )
                            break  # one event per chunk
        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()
