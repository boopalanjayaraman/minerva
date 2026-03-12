"""
Audit log service. All writes go through this module.
Entries are append-only — never updated or deleted.
"""
from datetime import datetime, timezone
from typing import Optional

from fastapi import Request

from src.db import mongo


async def write(
    user_id: str,
    user_email: str,
    event_type: str,
    details: Optional[dict] = None,
    request: Optional[Request] = None,
    object_type: Optional[str] = None,
    object_id: Optional[str] = None,
    ref_type: Optional[str] = None,
    ref_id: Optional[str] = None,
) -> None:
    details = details or {}
    entry = {
        "timestamp": datetime.now(tz=timezone.utc),
        "user_id": user_id,
        "user_email": user_email,
        "event_type": event_type,
        "object_type": object_type,
        "object_id": object_id,
        "ref_type": ref_type,
        "ref_id": ref_id,
        "details": {
            "session_id": details.get("session_id"),
            "ip_address": request.client.host if request and request.client else None,
            "user_agent": request.headers.get("user-agent") if request else None,
            "extra": {k: v for k, v in details.items() if k not in ("session_id",)},
        },
    }
    await mongo.audit_logs().insert_one(entry)
