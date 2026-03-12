from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request

from src.db import mongo
from src.dependencies import get_current_user
from src.services import audit_service

router = APIRouter(tags=["audit"])


@router.get("/audit")
async def get_audit_logs(
    request: Request,
    limit: int = Query(100, le=500),
    skip: int = Query(0, ge=0),
    event_type: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    user: dict = Depends(get_current_user),
):
    query: dict = {"user_id": user["sub"]}

    if event_type:
        query["event_type"] = event_type

    if from_date or to_date:
        ts_filter: dict = {}
        if from_date:
            ts_filter["$gte"] = datetime.fromisoformat(from_date)
        if to_date:
            ts_filter["$lte"] = datetime.fromisoformat(to_date)
        query["timestamp"] = ts_filter

    total = await mongo.audit_logs().count_documents(query)
    cursor = (
        mongo.audit_logs()
        .find(query, {"_id": 0})
        .sort("timestamp", -1)
        .skip(skip)
        .limit(limit)
    )
    items = await cursor.to_list(length=limit)
    for item in items:
        if isinstance(item.get("timestamp"), datetime):
            item["timestamp"] = item["timestamp"].isoformat()

    await audit_service.write(
        user_id=user["sub"],
        user_email=user.get("email", ""),
        event_type="VIEW_AUDIT",
        request=request,
        object_type="audit_log",
    )

    return {"total": total, "items": items}
