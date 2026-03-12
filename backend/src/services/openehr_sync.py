"""
OpenEHR EHRbase sync orchestrator.
- run_agent_sync: called as a BackgroundTask after session ends.
- ensure_template_uploaded: called at startup to upload OPT if not present.
"""
import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path

import httpx

from src.config import settings
from src.db import mongo
from src.services import audit_service

logger = logging.getLogger(__name__)

EHRBASE_URL = settings.EHRBASE_URL
EHRBASE_TEMPLATE_ID = settings.EHRBASE_TEMPLATE_ID
_EHRBASE_AUTH = (settings.EHRBASE_USERNAME, settings.EHRBASE_PASSWORD) if settings.EHRBASE_USERNAME else None


async def run_agent_sync(session_id: str) -> None:
    """
    Fire-and-forget: runs in background after session end.
    Attempts OpenEHR sync via ADK agent with one retry after 5s.
    """
    session = await mongo.sessions().find_one({"session_id": session_id})
    if not session:
        logger.error("run_agent_sync: session %s not found", session_id)
        return

    prompt = _build_agent_prompt(session)

    try:
        result = await _run_agent(prompt)
        ehr_id, composition_uid, reasoning = _extract_result(result)

        await mongo.sessions().update_one(
            {"session_id": session_id},
            {
                "$set": {
                    "ehr_id": ehr_id,
                    "ehr_composition_id": composition_uid,
                    "ehr_sync_status": "success",
                    "ehr_synced_at": datetime.now(tz=timezone.utc),
                    "ehr_agent_reasoning": reasoning,
                }
            },
        )
        await audit_service.write(
            user_id=session["user_id"],
            user_email=session["user_email"],
            event_type="EHR_SYNC_SUCCESS",
            details={"session_id": session_id},
            object_type="session",
            object_id=session_id,
            ref_type="ehr_record",
            ref_id=composition_uid,
        )
        logger.info("EHR sync succeeded for session %s", session_id)

    except Exception as e:
        logger.warning("EHR sync attempt 1 failed for %s: %s — retrying in 5s", session_id, e)
        await asyncio.sleep(5)
        try:
            result = await _run_agent(prompt)
            ehr_id, composition_uid, reasoning = _extract_result(result)

            await mongo.sessions().update_one(
                {"session_id": session_id},
                {
                    "$set": {
                        "ehr_id": ehr_id,
                        "ehr_composition_id": composition_uid,
                        "ehr_sync_status": "success",
                        "ehr_synced_at": datetime.now(tz=timezone.utc),
                        "ehr_agent_reasoning": reasoning,
                    }
                },
            )
            await audit_service.write(
                user_id=session["user_id"],
                user_email=session["user_email"],
                event_type="EHR_SYNC_SUCCESS",
                details={"session_id": session_id},
                object_type="session",
                object_id=session_id,
                ref_type="ehr_record",
                ref_id=composition_uid,
            )
            logger.info("EHR sync succeeded on retry for session %s", session_id)

        except Exception as e2:
            logger.error("EHR sync failed permanently for %s: %s", session_id, e2)
            await mongo.sessions().update_one(
                {"session_id": session_id},
                {"$set": {"ehr_sync_status": "failed"}},
            )
            await audit_service.write(
                user_id=session["user_id"],
                user_email=session["user_email"],
                event_type="EHR_SYNC_FAILED",
                details={"session_id": session_id, "error": str(e2)},
                object_type="session",
                object_id=session_id,
                ref_type="ehr_record",
            )


async def _run_agent(prompt: str):
    """Run the OpenEHR ADK agent with the given prompt."""
    from src.agents.openehr_agent import openehr_agent
    # ADK run_async returns an AgentResponse
    return await openehr_agent.run_async(prompt)


def _extract_result(result) -> tuple[str | None, str | None, str | None]:
    """Extract ehr_id, composition_uid, and reasoning from agent result."""
    reasoning = getattr(result, "text", str(result))
    # ADK tool call results are embedded in the agent response events
    # Extract from result events if available
    ehr_id = None
    composition_uid = None
    for event in getattr(result, "events", []):
        content = getattr(event, "content", None)
        if not content:
            continue
        for part in getattr(content, "parts", []):
            fr = getattr(part, "function_response", None)
            if not fr:
                continue
            resp = getattr(fr, "response", {}) or {}
            if "ehr_id" in resp:
                raw = resp["ehr_id"]
                ehr_id = raw.get("value") if isinstance(raw, dict) else raw
            if "uid" in resp:
                raw = resp["uid"]
                composition_uid = raw.get("value") if isinstance(raw, dict) else raw
            elif "composition_uid" in resp:
                composition_uid = resp["composition_uid"]
    return ehr_id, composition_uid, reasoning


def _build_agent_prompt(session: dict) -> str:
    transcript = "\n".join(
        f"[{t['role']}] {t['content']}"
        for t in session.get("conversation", [])
        if t.get("type") not in ("tool_call", "tool_result")
    )
    summary = session.get("summary") or {}
    actions = "\n".join(f"- {a}" for a in summary.get("recommended_actions", []))
    images = "\n".join(a["gcs_url"] for a in session.get("attachments", []))
    created_at = session.get("created_at")
    ended_at = session.get("ended_at")

    return f"""SESSION DATA FOR EHR SYNC
=========================
Session ID: {session['session_id']}
Clinician: {session['user_email']}
Start time: {created_at.isoformat() if created_at else 'unknown'}
End time:   {ended_at.isoformat() if ended_at else 'unknown'}

CONVERSATION TRANSCRIPT
-----------------------
{transcript or '(empty)'}

AI-GENERATED SOAP SUMMARY
--------------------------
{summary.get('soap_note', 'Not available')}

RECOMMENDED ACTIONS
-------------------
{actions or 'None'}

GEMINI REASONING
----------------
{summary.get('gemini_reasoning', 'Not available')}

CAPTURED IMAGES (GCS URLs)
---------------------------
{images or 'None'}
"""


async def ensure_template_uploaded() -> None:
    """
    Called at startup. Waits up to 60s for EHRbase to be ready,
    then uploads the OPT template if it isn't already present.
    """
    for attempt in range(3):  # 12 × 5s = 60s # CHANGED to 3 X 5 = 15s
        try:
            async with httpx.AsyncClient(timeout=5, auth=_EHRBASE_AUTH) as client:
                r = await client.get(f"{EHRBASE_URL}/definition/template/adl1.4")
                if r.status_code == 200:
                    existing_ids = [t.get("template_id") for t in r.json()]
                    if EHRBASE_TEMPLATE_ID not in existing_ids:
                        await _upload_opt_file()
                        logger.info("OPT template '%s' uploaded to EHRbase.", EHRBASE_TEMPLATE_ID)
                    else:
                        logger.info("OPT template '%s' already present in EHRbase.", EHRBASE_TEMPLATE_ID)
                    return
        except Exception as e:
            logger.debug("EHRbase not ready (attempt %d/12): %s", attempt + 1, e)
        await asyncio.sleep(5)

    logger.warning("EHRbase not reachable after 60s — OPT template not uploaded. Continuing without EHR.")


async def _upload_opt_file() -> None:
    opt_path = Path(__file__).resolve().parents[3] / "openehr" / "templates" / "minerva_encounter.opt"
    if not opt_path.exists():
        logger.warning("OPT file not found at %s — skipping template upload.", opt_path)
        return
    with open(opt_path, "rb") as f:
        content = f.read()
    async with httpx.AsyncClient(timeout=15, auth=_EHRBASE_AUTH) as client:
        r = await client.post(
            f"{EHRBASE_URL}/definition/template/adl1.4",
            headers={"Content-Type": "application/xml"},
            content=content,
        )
        r.raise_for_status()
