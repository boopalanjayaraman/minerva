import asyncio
import signal
from typing import Optional

from session_manager import SessionManager
from wake_word_detector import WakeWordDetector
from mic_reader import MicReader
from audio_streamer import AudioStreamer
from audio_player import AudioPlayer
from camera_capture import capture_and_upload


async def main() -> None:
    loop = asyncio.get_running_loop()

    # Shared queues
    wake_event_queue: asyncio.Queue = asyncio.Queue()
    mic_audio_queue: asyncio.Queue  = asyncio.Queue(maxsize=100)
    playback_queue: asyncio.Queue   = asyncio.Queue(maxsize=100)

    # Components
    session_mgr = SessionManager()
    detector    = WakeWordDetector(wake_event_queue, loop)
    mic         = MicReader(mic_audio_queue, loop, session_mgr)
    player      = AudioPlayer(playback_queue, loop)

    # Start background threads
    detector.start()
    mic.start()
    player.start()

    print("[minerva] Ready. Say 'start session' to begin.")

    streamer: Optional[AudioStreamer] = None
    streamer_task: Optional[asyncio.Task] = None

    # ── Event handlers ──────────────────────────────────────────────

    async def handle_start() -> None:
        nonlocal streamer, streamer_task
        if session_mgr.is_active():
            return
        session_id = await session_mgr.start_session()
        if not session_id:
            return
        # Flush any stale mic audio queued before session started
        while not mic_audio_queue.empty():
            mic_audio_queue.get_nowait()
        streamer = AudioStreamer(session_id, mic_audio_queue, playback_queue)
        streamer_task = asyncio.create_task(streamer.run())

    async def handle_capture() -> None:
        if not session_mgr.is_active():
            return
        asyncio.create_task(capture_and_upload(session_mgr.get_session_id()))

    async def handle_end() -> None:
        nonlocal streamer, streamer_task
        if not session_mgr.is_active():
            return
        if streamer:
            await streamer.close()
        if streamer_task:
            streamer_task.cancel()
            try:
                await streamer_task
            except asyncio.CancelledError:
                pass
        await session_mgr.end_session()
        streamer = None
        streamer_task = None

    # ── Graceful shutdown ────────────────────────────────────────────

    shutdown = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, shutdown.set)

    # ── Main event dispatch loop ─────────────────────────────────────

    event_handlers = {
        "start":   handle_start,
        "capture": handle_capture,
        "end":     handle_end,
    }

    while not shutdown.is_set():
        try:
            event = await asyncio.wait_for(wake_event_queue.get(), timeout=0.5)
            handler = event_handlers.get(event)
            if handler:
                await handler()
        except asyncio.TimeoutError:
            continue

    # ── Clean shutdown ───────────────────────────────────────────────

    print("[minerva] Shutting down...")
    if session_mgr.is_active():
        await handle_end()
    detector.stop()
    mic.stop()
    player.stop()
    print("[minerva] Shutdown complete.")


if __name__ == "__main__":
    asyncio.run(main())
