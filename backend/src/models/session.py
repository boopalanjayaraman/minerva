from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field
import uuid


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    type: Literal["transcript", "gemini_response", "tool_call", "tool_result"]


class Attachment(BaseModel):
    attachment_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    gcs_url: str
    captured_at: datetime = Field(default_factory=datetime.utcnow)
    source: Literal["hardware", "web"]


class SessionSummary(BaseModel):
    soap_note: str
    recommended_actions: list[str] = Field(default_factory=list)
    gemini_reasoning: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class Session(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    user_email: str
    status: Literal["active", "completed", "deleted"] = "active"
    title: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    ended_at: datetime | None = None
    conversation: list[ConversationTurn] = Field(default_factory=list)
    attachments: list[Attachment] = Field(default_factory=list)
    summary: SessionSummary | None = None
    ehr_id: str | None = None
    ehr_composition_id: str | None = None
    ehr_sync_status: Literal["pending", "success", "failed"] = "pending"
    ehr_synced_at: datetime | None = None
    ehr_agent_reasoning: str | None = None
