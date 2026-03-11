import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.db import mongo
from src.services import gemini_live, session_manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/session/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
):
    """
    WebSocket endpoint for bidirectional audio streaming.

    Auth: pass ?token=<google_id_token> or ?api_key=<hardware_key> as query params
    since browser WebSocket API cannot set custom headers.

    Audio format: PCM 16kHz, 16-bit, mono, little-endian binary frames.
    """
    # Extract auth from query params
    token = websocket.query_params.get("token")
    api_key = websocket.query_params.get("api_key")

    # Verify auth
    user = await _authenticate_ws(websocket, token, api_key)
    if user is None:
        return

    # Verify session exists and is active
    session = await mongo.sessions().find_one({"session_id": session_id})
    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return
    if session["status"] != "active":
        await websocket.close(code=4003, reason="Session is not active")
        return
    if user.get("sub") != "hardware" and session["user_id"] != user["sub"]:
        await websocket.close(code=4001, reason="Forbidden")
        return

    await websocket.accept()
    logger.info("WebSocket connected for session %s", session_id)

    # Open or reuse Gemini Live stream for this session
    gemini_session = await session_manager.get_or_create_gemini_session(session_id)

    try:
        # Run bidirectional bridge concurrently
        await gemini_live.run_bridge(
            websocket=websocket,
            gemini_session=gemini_session,
            session_id=session_id,
        )
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for session %s", session_id)
    except Exception as e:
        logger.error("WebSocket error for session %s: %s", session_id, e)
        await websocket.close(code=1011, reason="Internal error")
    finally:
        session_manager.mark_paused(session_id)


async def _authenticate_ws(websocket: WebSocket, token: str | None, api_key: str | None) -> dict | None:
    """Authenticate via token or API key. Returns user dict or closes socket and returns None."""
    import bcrypt
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token
    from src.config import settings
    from src.db import mongo

    if token:
        try:
            payload = id_token.verify_oauth2_token(
                token, google_requests.Request(), settings.GOOGLE_CLIENT_ID
            )
            return payload
        except Exception:
            await websocket.close(code=4001, reason="Invalid token")
            return None

    if api_key:
        doc = await mongo.api_keys().find_one({"active": True})
        if doc and bcrypt.checkpw(api_key.encode(), doc["key_hash"].encode()):
            return {"sub": "hardware", "email": "device@minerva.local", "name": "Hardware Device"}
        await websocket.close(code=4001, reason="Invalid API key")
        return None

    await websocket.close(code=4001, reason="Authentication required")
    return None
