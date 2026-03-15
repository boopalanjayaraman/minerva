"""
Captures camera frames at VIDEO_STREAM_FPS and enqueues base64-encoded JPEG
strings for the AudioStreamer to send over WebSocket as video_frame messages.

Only used during clinical sessions — Quick Consult sessions do not stream video.

Uses picamera2's hardware JPEG encoder (GPU) when available, falling back to
software PIL encoding.  The GPU path offloads JPEG compression from the CPU,
which prevents audio stutter on single-core devices like Pi Zero W.
"""
import asyncio
import base64
import io
import os
import time

from config import CAMERA_JPEG_QUALITY, CAMERA_RESOLUTION, VIDEO_STREAM_FPS

# Set once by _open_camera to indicate whether GPU JPEG capture is available.
_use_hw_jpeg: bool = False


async def run_video_capture(video_frame_queue: asyncio.Queue, stop_event: asyncio.Event) -> None:
    """Capture camera frames at VIDEO_STREAM_FPS and put base64 JPEG into queue.

    Runs until stop_event is set. Non-fatal — if camera is unavailable, logs and exits.
    """
    loop = asyncio.get_running_loop()
    interval = 1.0 / max(VIDEO_STREAM_FPS, 0.1)

    cam = await loop.run_in_executor(None, _open_camera)
    if cam is None:
        print("[video]   Camera not available — skipping video streaming.")
        return

    print(f"[video]   Streaming at {VIDEO_STREAM_FPS} fps")
    try:
        while not stop_event.is_set():
            start = time.monotonic()
            b64_data = await loop.run_in_executor(None, _capture_frame, cam)
            if b64_data:
                try:
                    video_frame_queue.put_nowait(b64_data)
                except asyncio.QueueFull:
                    pass  # drop frame if queue is full — non-critical
            elapsed = time.monotonic() - start
            sleep_time = max(0, interval - elapsed)
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
    finally:
        await loop.run_in_executor(None, _close_camera, cam)
        print("[video]   Camera stopped.")


def _open_camera():
    """Open Pi Camera. Returns camera object or None.

    Tries to configure for direct JPEG capture (hardware encoder) first.
    Falls back to RGB888 + software PIL encoding if that fails.
    """
    global _use_hw_jpeg
    try:
        from picamera2 import Picamera2

        cam = Picamera2()

        # Try hardware JPEG capture first — uses the GPU encoder, near-zero CPU
        try:
            config = cam.create_still_configuration(
                main={"size": CAMERA_RESOLUTION, "format": "MJPEG"}
            )
            cam.configure(config)
            cam.start()
            time.sleep(0.5)
            # Verify it works by capturing a test frame
            cam.capture_file("/dev/null", format="jpeg")
            _use_hw_jpeg = True
            print("[video]   Using hardware JPEG encoder (GPU).")
            return cam
        except Exception:
            # MJPEG config or capture failed — fall back to software path
            cam.stop()
            cam.close()
            cam = Picamera2()

        # Fallback: RGB888 + software PIL encoding
        config = cam.create_still_configuration(
            main={"size": CAMERA_RESOLUTION, "format": "RGB888"}
        )
        cam.configure(config)
        cam.start()
        time.sleep(0.5)
        _use_hw_jpeg = False
        print("[video]   Using software JPEG encoder (PIL).")
        return cam
    except ImportError:
        print("[video]   picamera2 not available (not on Pi?).")
        return None
    except Exception as e:
        print(f"[video]   Camera open error: {e}")
        return None


def _capture_frame(cam) -> str:
    """Capture a single frame, return base64-encoded JPEG string.

    Uses GPU hardware encoder when available (near-zero CPU).
    Falls back to software PIL encoding with lowered thread priority
    and CPU-yield sleeps for single-core devices.
    """
    try:
        # Lower this thread's scheduling priority so audio isn't starved
        try:
            os.nice(10)
        except OSError:
            pass  # already niced or not permitted

        if _use_hw_jpeg:
            # Hardware path: GPU encodes JPEG directly — minimal CPU usage
            buf = io.BytesIO()
            cam.capture_file(buf, format="jpeg")
            return base64.b64encode(buf.getvalue()).decode("ascii")

        # Software fallback: capture raw → PIL → JPEG (CPU-intensive)
        from PIL import Image

        frame = cam.capture_array()
        # Yield CPU between capture and encode so audio thread can run
        time.sleep(0.005)
        img = Image.fromarray(frame)
        time.sleep(0.005)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=CAMERA_JPEG_QUALITY)
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception as e:
        print(f"[video]   Frame capture error: {e}")
        return ""


def _close_camera(cam) -> None:
    """Stop and close camera."""
    try:
        cam.stop()
        cam.close()
    except Exception:
        pass
