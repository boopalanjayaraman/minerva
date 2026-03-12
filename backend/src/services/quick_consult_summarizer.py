"""
Quick consult summariser — generates a brief plain-text summary of a quick consult conversation.

Returns dict with: title, quick_summary.
"""
import json
import logging

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types

from src.agents.quick_consult_agent import quick_consult_agent

logger = logging.getLogger(__name__)


def _build_transcript(conversation: list[dict]) -> str:
    lines = []
    for turn in conversation:
        if turn.get("type") in ("tool_call", "tool_result"):
            continue
        role = turn.get("role", "unknown").upper()
        content = turn.get("content", "")
        lines.append(f"[{role}] {content}")
    return "\n".join(lines) if lines else "(no transcript)"


async def summarise(session: dict) -> dict:
    transcript = _build_transcript(session.get("conversation", []))
    attachments = session.get("attachments", [])

    photo_note = (
        f"{len(attachments)} photo(s) were captured during this consultation."
        if attachments
        else "No photos were captured."
    )

    prompt = f"""QUICK CONSULT TRANSCRIPT:
{transcript}

{photo_note}

Generate a brief summary as specified in your instructions."""

    logger.info("Running quick consult summariser for session %s", session.get("session_id"))

    try:
        session_service = InMemorySessionService()
        runner = Runner(
            agent=quick_consult_agent,
            app_name="minerva_quick_consult",
            session_service=session_service,
        )
        adk_session = await session_service.create_session(
            app_name="minerva_quick_consult",
            user_id="system",
        )
        content = genai_types.Content(
            role="user",
            parts=[genai_types.Part(text=prompt)],
        )

        result_text = ""
        async for event in runner.run_async(
            user_id="system",
            session_id=adk_session.id,
            new_message=content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                result_text = event.content.parts[0].text or ""
                break

        return _parse_result(result_text, transcript)

    except Exception as e:
        logger.error("Quick consult summariser failed for session %s: %s", session.get("session_id"), e)
        return _fallback(transcript, e)


def _parse_result(text: str, transcript: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        end = len(lines) - 1 if lines[-1].strip() == "```" else len(lines)
        text = "\n".join(lines[1:end]).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        logger.error("Failed to parse quick consult summary JSON: %s — raw: %.200s", e, text)
        return _fallback(transcript, e)


def _fallback(transcript: str, error: Exception) -> dict:
    return {
        "title": "Quick Consultation",
        "quick_summary": transcript,
    }
