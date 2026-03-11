from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


AuditEventType = Literal[
    "LOGIN",
    "LOGOUT",
    "START_SESSION",
    "END_SESSION",
    "VIEW_DASHBOARD",
    "VIEW_SESSION",
    "CAPTURE_PHOTO",
    "VIEW_AUDIT",
    "EHR_SYNC_SUCCESS",
    "EHR_SYNC_FAILED",
    "EHR_SYNC_RETRY",
]


class AuditDetails(BaseModel):
    session_id: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class AuditLog(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    user_id: str
    user_email: str
    event_type: AuditEventType
    details: AuditDetails = Field(default_factory=AuditDetails)
