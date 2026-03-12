"""
Google Cloud Storage helper for photo attachments.
"""
import asyncio
import logging
from functools import partial

from google.cloud import storage as gcs

from src.config import settings

logger = logging.getLogger(__name__)


async def upload_photo(session_id: str, attachment_id: str, file_bytes: bytes) -> str:
    """
    Upload JPEG to GCS at sessions/{session_id}/{attachment_id}.jpg.
    Returns the GCS public URL (or signed URL for private buckets).
    Runs blocking GCS SDK in a thread pool to avoid blocking the event loop.
    """
    loop = asyncio.get_event_loop()
    url = await loop.run_in_executor(None, _upload_sync, session_id, attachment_id, file_bytes)
    return url


def _upload_sync(session_id: str, attachment_id: str, file_bytes: bytes) -> str:
    client = gcs.Client()
    bucket = client.bucket(settings.GCS_BUCKET_NAME)
    blob_path = f"sessions/{session_id}/{attachment_id}.jpg"
    blob = bucket.blob(blob_path)
    blob.upload_from_string(file_bytes, content_type="image/jpeg")
    # Return the GCS public URL (also usable with Gemini file_data references)
    # Bucket must have allUsers:objectViewer IAM binding for this URL to be publicly accessible.
    return f"https://storage.googleapis.com/{settings.GCS_BUCKET_NAME}/{blob_path}"


async def upload_video(session_id: str, mp4_bytes: bytes) -> str:
    """
    Upload MP4 recording to GCS at sessions/{session_id}/recording.mp4.
    Returns the GCS public URL.
    """
    loop = asyncio.get_event_loop()
    url = await loop.run_in_executor(None, _upload_video_sync, session_id, mp4_bytes)
    return url


def _upload_video_sync(session_id: str, mp4_bytes: bytes) -> str:
    client = gcs.Client()
    bucket = client.bucket(settings.GCS_BUCKET_NAME)
    blob_path = f"sessions/{session_id}/recording.mp4"
    blob = bucket.blob(blob_path)
    blob.upload_from_string(mp4_bytes, content_type="video/mp4")
    return f"https://storage.googleapis.com/{settings.GCS_BUCKET_NAME}/{blob_path}"
