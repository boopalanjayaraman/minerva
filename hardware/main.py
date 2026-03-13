import asyncio
import signal
from typing import Optional

from session_manager import SessionManager
from wake_word_detector import WakeWordDetector
from mic_reader import MicReader
from audio_streamer import AudioStreamer
from audio_player import AudioPlayer
from camera_capture import capture_and_upload
from video_streamer import run_video_capture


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

    print("[minerva] Ready. Listening for wake words...")

    streamer: Optional[AudioStreamer] = None
    streamer_task: Optional[asyncio.Task] = None
    video_stop_event: Optional[asyncio.Event] = None
    video_task: Optional[asyncio.Task] = None

    # ── Helpers ────────────────────────────────────────────────────────

    def _flush_mic_queue() -> None:
        """Clear stale mic audio queued before a session started."""
        while not mic_audio_queue.empty():
            mic_audio_queue.get_nowait()

    async def _teardown_session() -> None:
        """Shared cleanup: stop video, streamer, end session."""
        nonlocal streamer, streamer_task, video_stop_event, video_task

        # Stop video capture if running
        if video_stop_event:
            video_stop_event.set()
        if video_task:
            try:
                await video_task
            except asyncio.CancelledError:
                pass

        # Stop audio streamer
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
        video_stop_event = None
        video_task = None

    # ── Event handlers ─────────────────────────────────────────────────

    async def handle_start() -> None:
        """Start a clinical session with audio + video streaming."""
        nonlocal streamer, streamer_task, video_stop_event, video_task
        if session_mgr.is_active():
            return
        session_id = await session_mgr.start_session(session_type="clinical")
        if not session_id:
            return
        _flush_mic_queue()

        # Video capture → queue → WebSocket
        video_frame_queue: asyncio.Queue = asyncio.Queue(maxsize=30)
        video_stop_event = asyncio.Event()
        video_task = asyncio.create_task(
            run_video_capture(video_frame_queue, video_stop_event)
        )

        streamer = AudioStreamer(
            session_id, mic_audio_queue, playback_queue,
            video_frame_queue=video_frame_queue,
        )
        streamer_task = asyncio.create_task(streamer.run())

    async def handle_new_question() -> None:
        """Start a quick consult session — audio only, no video."""
        nonlocal streamer, streamer_task
        if session_mgr.is_active():
            return
        session_id = await session_mgr.start_session(session_type="quick_consult")
        if not session_id:
            return
        _flush_mic_queue()

        streamer = AudioStreamer(session_id, mic_audio_queue, playback_queue)
        streamer_task = asyncio.create_task(streamer.run())

    async def handle_capture() -> None:
        """Capture photo — clinical sessions only."""
        if not session_mgr.is_active() or not session_mgr.is_clinical():
            return
        asyncio.create_task(capture_and_upload(session_mgr.get_session_id()))

    async def handle_end() -> None:
        """End a clinical session."""
        if not session_mgr.is_active() or not session_mgr.is_clinical():
            return
        await _teardown_session()

    async def handle_end_question() -> None:
        """End a quick consult session."""
        if not session_mgr.is_active() or not session_mgr.is_quick_consult():
            return
        await _teardown_session()

    # ── Graceful shutdown ──────────────────────────────────────────────

    shutdown = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, shutdown.set)

    # ── Main event dispatch loop ───────────────────────────────────────

    event_handlers = {
        "start":        handle_start,
        "capture":      handle_capture,
        "end":          handle_end,
        "new_question": handle_new_question,
        "end_question": handle_end_question,
    }

    while not shutdown.is_set():
        try:
            event = await asyncio.wait_for(wake_event_queue.get(), timeout=0.5)
            handler = event_handlers.get(event)
            if handler:
                await handler()
        except asyncio.TimeoutError:
            continue

    # ── Clean shutdown ─────────────────────────────────────────────────

    print("[minerva] Shutting down...")
    if session_mgr.is_active():
        await _teardown_session()
    detector.stop()
    mic.stop()
    player.stop()
    print("[minerva] Shutdown complete.")


if __name__ == "__main__":
    asyncio.run(main())
