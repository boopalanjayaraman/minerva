"""
Session video/audio recorder.

Accumulates raw PCM audio (16 kHz, 16-bit, mono) and JPEG frames (~1 fps)
during a live session, then renders an MP4 via ffmpeg at session end.

Requires ffmpeg to be installed in the runtime environment.
"""
import asyncio
import logging
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

_recorders: dict[str, "_SessionRecorder"] = {}


class _SessionRecorder:
    __slots__ = ("audio_chunks", "frames")

    def __init__(self) -> None:
        self.audio_chunks: list[bytes] = []
        self.frames: list[bytes] = []


def start(session_id: str) -> None:
    """Register a new recorder for a session."""
    _recorders[session_id] = _SessionRecorder()
    logger.debug("Recording started for session %s", session_id)


def add_audio(session_id: str, pcm_bytes: bytes) -> None:
    rec = _recorders.get(session_id)
    if rec is not None:
        rec.audio_chunks.append(pcm_bytes)


def add_frame(session_id: str, jpeg_bytes: bytes) -> None:
    rec = _recorders.get(session_id)
    if rec is not None:
        rec.frames.append(jpeg_bytes)


def stop(session_id: str) -> None:
    """Mark recording stopped. Data is retained in memory until render_and_upload is called."""
    logger.debug("Recording stopped for session %s — data retained for render", session_id)


async def render_and_upload(session_id: str, lightweight: bool = False) -> Optional[str]:
    """
    Render accumulated audio+frames into an MP4, upload to GCS.
    Returns the public GCS URL or None on failure.
    Pops the recorder from the registry after rendering.

    lightweight: when True, uses faster encoding (lower resolution, ultrafast preset)
    for resource-constrained sources like hardware devices.
    """
    rec = _recorders.pop(session_id, None)
    if rec is None:
        logger.warning("No recorder found for session %s", session_id)
        return None
    if not rec.frames:
        logger.info("No video frames for session %s — skipping render", session_id)
        return None

    loop = asyncio.get_event_loop()
    mp4_bytes = await loop.run_in_executor(None, _render_mp4, rec, lightweight)
    if not mp4_bytes:
        return None

    from src.services.storage import upload_video
    return await upload_video(session_id, mp4_bytes)


def _render_mp4(rec: "_SessionRecorder", lightweight: bool = False) -> Optional[bytes]:
    """Synchronous: write temp files → ffmpeg → return MP4 bytes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        frames_dir = tmp / "frames"
        frames_dir.mkdir()

        for i, jpeg in enumerate(rec.frames):
            (frames_dir / f"frame_{i:06d}.jpg").write_bytes(jpeg)

        audio_path = tmp / "audio.wav"
        _write_wav(
            audio_path,
            b"".join(rec.audio_chunks),
            sample_rate=16000,
            channels=1,
            bit_depth=16,
        )

        output_path = tmp / "recording.mp4"
        cmd = [
            "ffmpeg", "-y",
            "-framerate", "1",
            "-i", str(frames_dir / "frame_%06d.jpg"),
            "-i", str(audio_path),
            "-c:v", "libx264",
        ]
        if lightweight:
            # Fast encoding for hardware device sessions (lower res, faster preset)
            cmd += ["-preset", "ultrafast", "-crf", "28", "-vf", "scale=-2:720"]
        cmd += [
            "-c:a", "aac",
            "-pix_fmt", "yuv420p",
            "-shortest",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=300)
        if result.returncode != 0:
            logger.error("ffmpeg render failed: %s", result.stderr.decode(errors="replace"))
            return None

        size = output_path.stat().st_size
        logger.info("MP4 rendered: %d bytes", size)
        return output_path.read_bytes()


def _write_wav(path: Path, pcm: bytes, sample_rate: int, channels: int, bit_depth: int) -> None:
    """Write raw PCM bytes as a WAV file."""
    data_size = len(pcm)
    with open(path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + data_size))
        f.write(b"WAVE")
        f.write(b"fmt ")
        f.write(struct.pack("<I", 16))
        f.write(struct.pack("<H", 1))   # PCM format
        f.write(struct.pack("<H", channels))
        f.write(struct.pack("<I", sample_rate))
        f.write(struct.pack("<I", sample_rate * channels * bit_depth // 8))
        f.write(struct.pack("<H", channels * bit_depth // 8))
        f.write(struct.pack("<H", bit_depth))
        f.write(b"data")
        f.write(struct.pack("<I", data_size))
        f.write(pcm)
