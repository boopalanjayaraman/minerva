import asyncio
import os
import signal
from typing import Optional

from session_manager import SessionManager
from mic_reader import MicReader
from audio_streamer import AudioStreamer
from audio_player import AudioPlayer
from camera_capture import capture_and_upload
from video_streamer import run_video_capture

# PROTOTYPE SETTING: Set to True to enable wake word detection (requires
# openwakeword + onnxruntime, which need a Pi Zero 2W or better with 64-bit OS).
# When False, the device starts a clinical session automatically on power-up
# and streams until shutdown — no wake words needed.
WAKE_WORD_BASED = False


async def main() -> None:
    loop = asyncio.get_running_loop()

    # Shared queues
    mic_audio_queue: asyncio.Queue  = asyncio.Queue(maxsize=100)
    playback_queue: asyncio.Queue   = asyncio.Queue(maxsize=100)

    # Components
    session_mgr = SessionManager()
    mic         = MicReader(mic_audio_queue, loop, session_mgr)
    player      = AudioPlayer(playback_queue, loop)

    # Start background threads
    mic.start()
    player.start()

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

        if video_stop_event:
            video_stop_event.set()
        if video_task:
            try:
                await video_task
            except asyncio.CancelledError:
                pass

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

    async def _start_clinical_session() -> None:
        """Start a clinical session with audio + video streaming."""
        nonlocal streamer, streamer_task, video_stop_event, video_task
        if session_mgr.is_active():
            return
        session_id = await session_mgr.start_session(session_type="clinical")
        if not session_id:
            return
        _flush_mic_queue()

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

    # ── Graceful shutdown ──────────────────────────────────────────────

    shutdown = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, shutdown.set)

    # ── Mode: always-on (prototype) ──────────────────────────────────

    if not WAKE_WORD_BASED:
        print("[minerva] Always-on mode — starting clinical session automatically...")
        await _start_clinical_session()
        print("[minerva] Session active. Listening and streaming. Press Ctrl+C to stop.")

        # Just wait for shutdown signal
        await shutdown.wait()

    # ── Mode: wake word ──────────────────────────────────────────────

    else:
        from wake_word_detector import WakeWordDetector

        wake_event_queue: asyncio.Queue = asyncio.Queue()
        detector = WakeWordDetector(wake_event_queue, loop)
        detector.start()

        print("[minerva] Ready. Listening for wake words...")

        async def handle_new_question() -> None:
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
            if not session_mgr.is_active() or not session_mgr.is_clinical():
                return
            asyncio.create_task(capture_and_upload(session_mgr.get_session_id()))

        async def handle_end() -> None:
            if not session_mgr.is_active() or not session_mgr.is_clinical():
                return
            await _teardown_session()

        async def handle_end_question() -> None:
            if not session_mgr.is_active() or not session_mgr.is_quick_consult():
                return
            await _teardown_session()

        event_handlers = {
            "start":        _start_clinical_session,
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

        detector.stop()

    # ── Clean shutdown ─────────────────────────────────────────────────

    print("[minerva] Shutting down...")
    if session_mgr.is_active():
        await _teardown_session()
    mic.stop()
    player.stop()
    print("[minerva] Shutdown complete.")


if __name__ == "__main__":
    asyncio.run(main())
