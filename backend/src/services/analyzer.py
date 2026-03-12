"""
End-of-session clinical analysis via Google ADK agent.

Uses a multimodal ADK agent (Gemini Flash) that analyses:
  - Conversation transcript (text)
  - Captured clinical photos (GCS image URIs)
  - Session recording video (GCS video URI, if available)

Returns a dict with: title, soap_note (structured object), recommended_actions,
multimodal_insights, gemini_reasoning.
"""
import json
import logging
from typing import Optional

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types

from src.agents.analyzer_agent import analyzer_agent

logger = logging.getLogger(__name__)


def _build_transcript(conversation: list[dict]) -> str:
    lines = []
    for turn in conversation:
        role = turn.get("role", "unknown").upper()
        content = turn.get("content", "")
        if turn.get("type") in ("tool_call", "tool_result"):
            continue
        lines.append(f"[{role}] {content}")
    return "\n".join(lines) if lines else "(no transcript)"


async def analyse(session: dict, recording_url: Optional[str] = None) -> dict:
    """
    Analyse the clinical session using ADK agent with multimodal input.

    Args:
        session:       MongoDB session document.
        recording_url: GCS public URL of the rendered MP4, if available.

    Returns dict with keys: title, soap_note, recommended_actions, multimodal_insights, gemini_reasoning.
    """
    transcript = _build_transcript(session.get("conversation", []))
    attachments = session.get("attachments", [])

    photo_note = (
        f"{len(attachments)} clinical photo(s) are attached — analyse all visible findings."
        if attachments
        else "No photos were captured in this session."
    )
    video_note = (
        "A session recording video is attached — use it to supplement the transcript."
        if recording_url
        else "No session recording is available."
    )

    prompt_text = f"""SESSION TRANSCRIPT:
{transcript}

{photo_note}
{video_note}

Generate the structured clinical summary as specified in your instructions."""

    # Multimodal parts: text prompt → GCS images → GCS video
    parts: list[genai_types.Part] = [genai_types.Part(text=prompt_text)]

    for attachment in attachments:
        gcs_url = attachment.get("gcs_url", "")
        if gcs_url:
            parts.append(genai_types.Part(
                file_data=genai_types.FileData(file_uri=gcs_url, mime_type="image/jpeg")
            ))

    if recording_url:
        parts.append(genai_types.Part(
            file_data=genai_types.FileData(file_uri=recording_url, mime_type="video/mp4")
        ))

    logger.info(
        "Running analyser agent for session %s — %d image(s), video=%s",
        session.get("session_id"), len(attachments), bool(recording_url),
    )

    try:
        session_service = InMemorySessionService()
        runner = Runner(
            agent=analyzer_agent,
            app_name="minerva_analyser",
            session_service=session_service,
        )
        adk_session = await session_service.create_session(
            app_name="minerva_analyser",
            user_id="system",
        )
        content = genai_types.Content(role="user", parts=parts)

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
        logger.error("Analysis agent failed for session %s: %s", session.get("session_id"), e)
        return _fallback(transcript, e)


def _parse_result(text: str, transcript: str) -> dict:
    """Parse the agent's JSON analysis response, tolerating markdown code fences."""
    text = text.strip()
    # Strip ```json ... ``` or ``` ... ``` wrappers if the model adds them
    if text.startswith("```"):
        lines = text.splitlines()
        end = len(lines) - 1 if lines[-1].strip() == "```" else len(lines)
        text = "\n".join(lines[1:end]).strip()
    try:
        data = json.loads(text)
        # Ensure soap_note is always a dict with the four expected keys
        soap = data.get("soap_note", {})
        if isinstance(soap, str):
            data["soap_note"] = {
                "subjective": soap,
                "objective": "",
                "assessment": "",
                "plan": "",
            }
        return data
    except json.JSONDecodeError as e:
        logger.error("Failed to parse analysis JSON: %s — raw: %.200s", e, text)
        return _fallback(transcript, e)


def _fallback(transcript: str, error: Exception) -> dict:
    return {
        "title": "Clinical Encounter",
        "soap_note": {
            "subjective": transcript,
            "objective": "",
            "assessment": "",
            "plan": "",
        },
        "recommended_actions": [],
        "gemini_reasoning": f"Analysis error: {error}",
    }
