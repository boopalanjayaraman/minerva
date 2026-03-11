"""
In-memory registry of active Gemini Live sessions.
Maps session_id → { websocket, gemini_session, status, lock }.
"""
import asyncio
import logging
from typing import Any

logger = logging.getLogger(__name__)

# session_id → session state dict
_sessions: dict[str, dict] = {}


async def get_or_create_gemini_session(session_id: str) -> Any:
    """Return existing Gemini session or open a new one."""
    from src.services import gemini_live

    if session_id in _sessions:
        entry = _sessions[session_id]
        entry["status"] = "streaming"
        return entry["gemini_session"]

    gemini_session = await gemini_live.open_live_session(session_id)
    _sessions[session_id] = {
        "gemini_session": gemini_session,
        "status": "streaming",
        "lock": asyncio.Lock(),
    }
    logger.info("Opened new Gemini Live session for %s", session_id)
    return gemini_session


def mark_paused(session_id: str) -> None:
    if session_id in _sessions:
        _sessions[session_id]["status"] = "paused"


async def close_session(session_id: str) -> None:
    """Close the Gemini Live session and remove from registry."""
    entry = _sessions.pop(session_id, None)
    if entry:
        try:
            gs = entry.get("gemini_session")
            if gs and hasattr(gs, "close"):
                await gs.close()
        except Exception as e:
            logger.warning("Error closing Gemini session %s: %s", session_id, e)
        logger.info("Closed Gemini Live session for %s", session_id)


async def close_all() -> None:
    """Close all active Gemini Live sessions (called on shutdown)."""
    for session_id in list(_sessions.keys()):
        await close_session(session_id)
