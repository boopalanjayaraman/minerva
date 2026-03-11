import asyncio
import threading
from typing import Optional

import pyaudio

from config import AUDIO_SAMPLE_RATE, AUDIO_CHANNELS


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

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True, name="audio-player").start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=AUDIO_SAMPLE_RATE,
            channels=AUDIO_CHANNELS,
            format=pyaudio.paInt16,
            output=True,
        )
        print("[player]  Audio player started.")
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

    async def _get_chunk(self) -> Optional[bytes]:
        try:
            return await asyncio.wait_for(self.queue.get(), timeout=0.5)
        except asyncio.TimeoutError:
            return None
