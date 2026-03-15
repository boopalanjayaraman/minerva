import logging
import random
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request

from src.db import mongo
from src.dependencies import get_auth, get_current_user
from src.services import audit_service, analyzer, openehr_sync, session_manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["sessions"])


@router.post("/start")
async def start_session(
    request: Request,
    user: dict = Depends(get_auth),
    session_type: str = Query("clinical", pattern="^(clinical|quick_consult)$"),
):
    session_id = str(uuid.uuid4())
    now = datetime.now(tz=timezone.utc)
    source = "hardware" if user.get("sub") == "hardware" else "web"

    doc = {
        "session_id": session_id,
        "session_type": session_type,
        "patient_id": random.randint(100000, 999999) if session_type == "clinical" else None,
        "user_id": user["sub"],
        "user_email": user.get("email", ""),
        "status": "active",
        "title": None,
        "created_at": now,
        "ended_at": None,
        "conversation": [],
        "attachments": [],
        "summary": None,
        "quick_summary": None,
        "ehr_id": None,
        "ehr_composition_id": None,
        "ehr_sync_status": "pending" if session_type == "clinical" else "not_applicable",
        "ehr_synced_at": None,
        "ehr_agent_reasoning": None,
        "ehr_request_payload": None,
        "ehr_error": None,
        "source": source,
        "recording_url": None,
    }
    await mongo.sessions().insert_one(doc)

    await audit_service.write(
        user_id=user["sub"],
        user_email=user.get("email", ""),
        event_type="START_SESSION",
        details={"session_id": session_id},
        request=request,
        object_type="session",
        object_id=session_id,
    )

    return {"session_id": session_id, "created_at": now.isoformat()}


@router.post("/{session_id}/end")
async def end_session(
    session_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_auth),
):
    session = await mongo.sessions().find_one({"session_id": session_id})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if user.get("sub") != "hardware" and session["user_id"] != user["sub"]:
        raise HTTPException(status_code=403, detail="Forbidden")
    if session["status"] != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    # Close the Gemini Live stream if open
    await session_manager.close_session(session_id)

    now = datetime.now(tz=timezone.utc)
    await mongo.sessions().update_one(
        {"session_id": session_id},
        {"$set": {"status": "completed", "ended_at": now}},
    )

    await audit_service.write(
        user_id=user["sub"],
        user_email=user.get("email", ""),
        event_type="END_SESSION",
        details={"session_id": session_id},
        request=request,
        object_type="session",
        object_id=session_id,
    )

    # Run summarisation and OpenEHR sync as background tasks so the client
    # gets an immediate response and can navigate to the detail page right away.
    background_tasks.add_task(_run_summarise_and_sync, session_id)

    updated = await mongo.sessions().find_one({"session_id": session_id}, {"_id": 0})
    _serialize(updated)
    return updated


@router.get("")
async def list_sessions(
    request: Request,
    status: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    skip: int = Query(0, ge=0),
    user: dict = Depends(get_current_user),
):
    # Show sessions owned by this user AND sessions created by the hardware device
    query: dict = {
        "user_id": {"$in": [user["sub"], "hardware"]},
        "status": {"$ne": "deleted"},
    }
    if status:
        query["status"] = status

    # Use aggregation to compute attachment_count without returning full arrays
    pipeline = [
        {"$match": query},
        {"$sort": {"created_at": -1}},
        {"$facet": {
            "items": [
                {"$skip": skip},
                {"$limit": limit},
                {"$addFields": {
                    "attachment_count": {"$size": {"$ifNull": ["$attachments", []]}},
                }},
                {"$project": {
                    "_id": 0,
                    "session_id": 1,
                    "session_type": 1,
                    "title": 1,
                    "status": 1,
                    "created_at": 1,
                    "ended_at": 1,
                    "ehr_sync_status": 1,
                    "source": 1,
                    "attachment_count": 1,
                }},
            ],
            "total": [{"$count": "count"}],
            "active": [
                {"$match": {"status": "active"}},
                {"$count": "count"},
            ],
            "completed": [
                {"$match": {"status": "completed"}},
                {"$count": "count"},
            ],
            "total_photos": [
                {"$project": {"n": {"$size": {"$ifNull": ["$attachments", []]}}}},
                {"$group": {"_id": None, "count": {"$sum": "$n"}}},
            ],
        }},
    ]

    result = await mongo.sessions().aggregate(pipeline).to_list(1)
    facet = result[0] if result else {"items": [], "total": []}
    items = facet.get("items", [])
    total_count = facet["total"][0]["count"] if facet.get("total") else 0
    active_count = facet["active"][0]["count"] if facet.get("active") else 0
    completed_count = facet["completed"][0]["count"] if facet.get("completed") else 0
    total_photos = facet["total_photos"][0]["count"] if facet.get("total_photos") else 0

    for item in items:
        _serialize(item)

    await audit_service.write(
        user_id=user["sub"],
        user_email=user.get("email", ""),
        event_type="VIEW_DASHBOARD",
        request=request,
        object_type="dashboard",
    )

    return {
        "items": items,
        "total": total_count,
        "active": active_count,
        "completed": completed_count,
        "total_photos": total_photos,
    }


@router.get("/{session_id}")
async def get_session(
    session_id: str,
    request: Request,
    user: dict = Depends(get_current_user),
):
    session = await mongo.sessions().find_one(
        {"session_id": session_id}, {"_id": 0}
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session["user_id"] != user["sub"] and session["user_id"] != "hardware":
        raise HTTPException(status_code=403, detail="Forbidden")

    _serialize(session)

    await audit_service.write(
        user_id=user["sub"],
        user_email=user.get("email", ""),
        event_type="VIEW_SESSION",
        details={"session_id": session_id},
        request=request,
        object_type="session",
        object_id=session_id,
    )

    return session


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    user: dict = Depends(get_current_user),
):
    session = await mongo.sessions().find_one({"session_id": session_id})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session["user_id"] != user["sub"] and session["user_id"] != "hardware":
        raise HTTPException(status_code=403, detail="Forbidden")

    await mongo.sessions().update_one(
        {"session_id": session_id},
        {"$set": {"status": "deleted"}},
    )
    return {"status": "deleted"}


@router.post("/{session_id}/sync")
async def retry_ehr_sync(
    session_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
):
    session = await mongo.sessions().find_one({"session_id": session_id})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session["user_id"] != user["sub"] and session["user_id"] != "hardware":
        raise HTTPException(status_code=403, detail="Forbidden")

    await audit_service.write(
        user_id=user["sub"],
        user_email=user.get("email", ""),
        event_type="EHR_SYNC_RETRY",
        details={"session_id": session_id},
        request=request,
        object_type="session",
        object_id=session_id,
        ref_type="ehr_record",
    )

    background_tasks.add_task(openehr_sync.run_agent_sync, session_id)
    return {"status": "sync_triggered"}


async def _run_summarise_and_sync(session_id: str) -> None:
    """Background task: branch on session_type.

    clinical:      render video → SOAP analysis → OpenEHR sync
    quick_consult: generate brief text summary only (no video, no EHR)
    """
    session = await mongo.sessions().find_one({"session_id": session_id})
    if not session:
        return

    if session.get("session_type", "clinical") == "quick_consult":
        await _run_quick_consult_summary(session_id, session)
        return

    # --- clinical path ---

    # Step 1: render session recording (audio + frames → MP4) and upload to GCS
    recording_url = None
    try:
        from src.services import video_recorder as vr
        is_device = session.get("source") == "hardware"
        recording_url = await vr.render_and_upload(session_id, lightweight=is_device)
        if recording_url:
            await mongo.sessions().update_one(
                {"session_id": session_id},
                {"$set": {"recording_url": recording_url}},
            )
            logger.info("Session recording uploaded for %s: %s", session_id, recording_url)
    except Exception as e:
        logger.warning("Video rendering failed for %s, continuing with SOAP generation: %s", session_id, e)

    # Step 2: generate SOAP summary with multimodal input (transcript + photos + video)
    summary_data = await analyzer.analyse(session, recording_url=recording_url)
    now = datetime.now(tz=timezone.utc)
    await mongo.sessions().update_one(
        {"session_id": session_id},
        {
            "$set": {
                "title": summary_data.get("title"),
                "summary": {
                    "soap_note": summary_data.get("soap_note", {}),
                    "recommended_actions": summary_data.get("recommended_actions", []),
                    "multimodal_insights": summary_data.get("multimodal_insights", ""),
                    "gemini_reasoning": summary_data.get("gemini_reasoning", ""),
                    "generated_at": now,
                },
            }
        },
    )

    # Step 3: sync to OpenEHR
    await openehr_sync.run_agent_sync(session_id)


async def _run_quick_consult_summary(session_id: str, session: dict) -> None:
    """Generate a brief text summary for a quick_consult session."""
    from src.services import quick_consult_summarizer
    try:
        result = await quick_consult_summarizer.summarise(session)
        now = datetime.now(tz=timezone.utc)
        await mongo.sessions().update_one(
            {"session_id": session_id},
            {"$set": {
                "title": result.get("title"),
                "quick_summary": result.get("quick_summary", ""),
                "quick_summary_generated_at": now,
            }},
        )
        logger.info("Quick consult summary generated for session %s", session_id)
    except Exception as e:
        logger.error("Quick consult summary failed for session %s: %s", session_id, e)


def _serialize(doc: dict) -> None:
    """Convert datetime objects to ISO strings for JSON serialisation."""
    for key, val in doc.items():
        if isinstance(val, datetime):
            doc[key] = val.isoformat()
        elif isinstance(val, dict):
            _serialize(val)
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, dict):
                    _serialize(item)
