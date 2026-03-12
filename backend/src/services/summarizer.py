"""
End-of-session SOAP note summarisation via Gemini standard generate API.
Called synchronously from POST /api/sessions/{id}/end.
"""
import json
import logging

from google import genai
from google.genai import types

from src.config import settings

logger = logging.getLogger(__name__)

_client = genai.Client(vertexai=True, project=settings.GCP_PROJECT, location=settings.GCP_LOCATION)


def _build_transcript(conversation: list[dict]) -> str:
    lines = []
    for turn in conversation:
        role = turn.get("role", "unknown").upper()
        content = turn.get("content", "")
        turn_type = turn.get("type", "")
        # Skip internal tool plumbing from transcript
        if turn_type in ("tool_call", "tool_result"):
            continue
        lines.append(f"[{role}] {content}")
    return "\n".join(lines) if lines else "(no transcript)"


def _build_image_part(gcs_url: str) -> types.Part:
    """Reference a GCS image by URI so Gemini can analyse it."""
    return types.Part(
        file_data=types.FileData(file_uri=gcs_url, mime_type="image/jpeg")
    )


async def summarise(session: dict) -> dict:
    """
    Generate SOAP note summary for a completed session.
    Returns dict with keys: title, soap_note, recommended_actions, gemini_reasoning.
    """
    transcript = _build_transcript(session.get("conversation", []))
    attachments = session.get("attachments", [])
    image_parts = [_build_image_part(a["gcs_url"]) for a in attachments]

    prompt = f"""You are a clinical documentation assistant.

Based on the following clinical encounter transcript and any captured images, \
generate a structured summary.

TRANSCRIPT:
{transcript}

Respond in this exact JSON structure:
{{
  "title": "<concise encounter title, max 10 words>",
  "soap_note": "<full SOAP note: Subjective, Objective, Assessment, Plan>",
  "recommended_actions": ["<action 1>", "<action 2>"],
  "gemini_reasoning": "<your clinical reasoning and observations>"
}}"""

    parts = [types.Part(text=prompt)] + image_parts

    try:
        response = await _client.aio.models.generate_content(
            model=settings.GEMINI_FLASH_MODEL,
            contents=[types.Content(role="user", parts=parts)],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        return json.loads(response.text)
    except Exception as e:
        logger.error("Summarisation failed: %s", e)
        return {
            "title": "Clinical Encounter",
            "soap_note": transcript,
            "recommended_actions": [],
            "gemini_reasoning": f"Summarisation error: {e}",
        }
