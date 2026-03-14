import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from google.genai import types

from src.db import mongo
from src.services import gemini_live
from src.services import knowledge_service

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

    from src.services import video_recorder as vr
    from src.services.minerva_prompt import QUICK_CONSULT_LIVE_PROMPT
    is_clinical = session.get("session_type", "clinical") == "clinical"
    if is_clinical:
        vr.start(session_id)

    system_prompt = None if is_clinical else QUICK_CONSULT_LIVE_PROMPT

    try:
        async with gemini_live.open_live_session(
            system_prompt=system_prompt,
            is_quick_consult=not is_clinical,
        ) as gemini_session:
            logger.info("Gemini Live session opened for %s", session_id)

            # Inject reference material once at session start
            try:
                session_type = session.get("session_type", "clinical")
                start_context = await knowledge_service.get_session_start_context(session_type)
                if start_context:
                    await gemini_session.send(
                        input=types.LiveClientRealtimeInput(text=start_context)
                    )
                    logger.info("Injected session-start RAG context for %s (%s)", session_id, session_type)
            except Exception as e:
                logger.warning("Session-start RAG injection failed for %s: %s", session_id, e)

            await gemini_live.run_bridge(
                websocket=websocket,
                gemini_session=gemini_session,
                session_id=session_id,
            )
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for session %s", session_id)
    except Exception as e:
        logger.error("WebSocket error for session %s: %s", session_id, e)
        try:
            await websocket.close(code=1011, reason="Internal error")
        except Exception:
            pass  # Already closed
    finally:
        if is_clinical:
            vr.stop(session_id)
        gemini_live.cleanup_session_state(session_id)


async def _authenticate_ws(websocket: WebSocket, token: str | None, api_key: str | None) -> dict | None:
    """Authenticate via token or API key. Returns user dict or closes socket and returns None."""
    import bcrypt
    from firebase_admin import auth as firebase_auth
    from src.db import mongo

    if token:
        try:
            decoded = firebase_auth.verify_id_token(token)
            decoded.setdefault("sub", decoded.get("uid", ""))
            return decoded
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
