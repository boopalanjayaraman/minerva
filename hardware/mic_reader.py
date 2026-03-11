import asyncio
import threading

import pyaudio

from config import AUDIO_SAMPLE_RATE, AUDIO_CHANNELS, AUDIO_CHUNK_FRAMES


class MicReader:
    """
    Daemon thread.
    Reads raw PCM from microphone into mic_audio_queue.
    Only enqueues chunks when session is ACTIVE to avoid flooding the queue.
    """

    def __init__(self, mic_audio_queue: asyncio.Queue, loop: asyncio.AbstractEventLoop, session_manager):
        self.queue = mic_audio_queue
        self.loop = loop
        self.session_manager = session_manager
        self._stop = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True, name="mic-reader").start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=AUDIO_SAMPLE_RATE,
            channels=AUDIO_CHANNELS,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=AUDIO_CHUNK_FRAMES,
        )
        print("[mic]     Reader started.")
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
