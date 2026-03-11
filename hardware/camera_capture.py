import asyncio
import io
import time
from datetime import datetime
from typing import Optional

import httpx

from config import BACKEND_HTTP_URL, API_KEY, CAMERA_JPEG_QUALITY, CAMERA_RESOLUTION

ATTACH_URL = f"{BACKEND_HTTP_URL}/api/sessions/{{session_id}}/attachments"


async def capture_and_upload(session_id: str) -> bool:
    """
    Capture a JPEG from Pi Camera and upload to backend via multipart/form-data.
    Returns True on success, False on failure. Non-fatal — session continues either way.
    """
    print("[camera]  Capturing photo...")
    loop = asyncio.get_running_loop()
    jpeg_bytes = await loop.run_in_executor(None, _capture_jpeg)

    if not jpeg_bytes:
        print("[camera]  Capture failed — no bytes returned.")
        return False

    url = ATTACH_URL.format(session_id=session_id)
    filename = f"capture_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.jpg"

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                url,
                headers={"X-API-Key": API_KEY},
                files={"file": (filename, jpeg_bytes, "image/jpeg")},
                data={"source": "hardware"},
            )
        if response.status_code == 200:
            print(f"[camera]  Photo uploaded: {response.json().get('attachment_id')}")
            return True
        else:
            print(f"[camera]  Upload failed: {response.status_code} {response.text}")
            return False
    except Exception as e:
        print(f"[camera]  Upload error: {e}")
        return False


def _capture_jpeg() -> Optional[bytes]:
    """Synchronous Pi Camera capture. Returns JPEG bytes or None on error."""
    try:
        from picamera2 import Picamera2
        from PIL import Image

        cam = Picamera2()
        config = cam.create_still_configuration(
            main={"size": CAMERA_RESOLUTION, "format": "RGB888"}
        )
        cam.configure(config)
        cam.start()
        time.sleep(0.5)  # allow auto-exposure to settle

        frame = cam.capture_array()
        cam.stop()
        cam.close()

        img = Image.fromarray(frame)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=CAMERA_JPEG_QUALITY)
        return buf.getvalue()

    except ImportError:
        print("[camera]  picamera2 not available (not on Pi?). Skipping capture.")
        return None
    except Exception as e:
        print(f"[camera]  Error: {e}")
        return None
