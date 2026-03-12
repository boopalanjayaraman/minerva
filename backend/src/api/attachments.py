import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from src.db import mongo
from src.dependencies import get_auth, get_current_user
from src.services import audit_service, storage

router = APIRouter(tags=["attachments"])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.post("/{session_id}/attach")
async def upload_attachment(
    session_id: str,
    request: Request,
    file: UploadFile = File(...),
    source: str = Form("web"),
    user: dict = Depends(get_auth),
):
    session = await mongo.sessions().find_one({"session_id": session_id})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if user.get("sub") != "hardware" and session["user_id"] != user["sub"]:
        raise HTTPException(status_code=403, detail="Forbidden")

    # Validate content type
    content_type = file.content_type or ""
    if content_type not in ("image/jpeg", "image/jpg"):
        raise HTTPException(status_code=415, detail="Only JPEG images are accepted")

    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large")

    attachment_id = str(uuid.uuid4())
    gcs_url = await storage.upload_photo(session_id, attachment_id, file_bytes)

    now = datetime.now(tz=timezone.utc)
    attachment_doc = {
        "attachment_id": attachment_id,
        "gcs_url": gcs_url,
        "captured_at": now,
        "source": source,
    }

    await mongo.sessions().update_one(
        {"session_id": session_id},
        {"$push": {"attachments": attachment_doc}},
    )

    await audit_service.write(
        user_id=user["sub"],
        user_email=user.get("email", ""),
        event_type="CAPTURE_PHOTO",
        details={"session_id": session_id},
        request=request,
        object_type="session",
        object_id=session_id,
        ref_type="attachment",
        ref_id=attachment_id,
    )

    return {
        "attachment_id": attachment_id,
        "gcs_url": gcs_url,
        "captured_at": now.isoformat(),
    }


@router.get("/{session_id}/attachments")
async def list_attachments(
    session_id: str,
    user: dict = Depends(get_current_user),
):
    session = await mongo.sessions().find_one(
        {"session_id": session_id},
        {"_id": 0, "attachments": 1, "user_id": 1},
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session["user_id"] != user["sub"]:
        raise HTTPException(status_code=403, detail="Forbidden")

    attachments = session.get("attachments", [])
    for a in attachments:
        if isinstance(a.get("captured_at"), datetime):
            a["captured_at"] = a["captured_at"].isoformat()

    return attachments
