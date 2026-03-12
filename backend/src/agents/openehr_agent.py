"""
Google ADK agent for OpenEHR EHRbase sync.
Maps Minerva session data to openEHR and writes it via EHRbase REST API.
"""
import httpx
from google.adk.agents import Agent
from google.adk.tools import FunctionTool

from src.config import settings

EHRBASE_URL = settings.EHRBASE_URL
EHRBASE_TEMPLATE_ID = settings.EHRBASE_TEMPLATE_ID
_EHRBASE_AUTH = (settings.EHRBASE_USERNAME, settings.EHRBASE_PASSWORD) if settings.EHRBASE_USERNAME else None

OPENEHR_AGENT_SYSTEM_PROMPT = """You are a clinical data mapping agent for the Minerva healthcare AI co-pilot.

Your job is to take a completed patient encounter session and write it into an openEHR \
Electronic Health Record using EHRbase.

You will be given:
- The full conversation transcript (raw dictated clinical notes from the clinician)
- The AI-generated SOAP summary, recommended actions, and Gemini reasoning
- A list of captured image URLs (Google Cloud Storage links)
- The clinician's email and session timestamps

Steps you must follow:
1. Call create_ehr() to create a new EHR record. Note the ehr_id from the response.
2. Prepare the two clinical text fields:
   - story: A clean, readable version of the conversation transcript.
     - Remove filler words, false starts, wake-word commands ("start session", "end session"), \
and non-clinical conversation.
     - Preserve all clinical observations, symptoms, and measurements verbatim.
     - Format as a readable clinical narrative, not a raw transcript.
   - synopsis: The structured SOAP note formatted clearly under S/O/A/P headings.
     - Append recommended actions as a bulleted list after the SOAP note.
     - If image URLs are present and clinically relevant (e.g., wound photos, rash), \
append them at the end under a "Captured Images:" heading.
     - Omit image URLs if the session had no attachments or images appear to be test captures.
3. Call post_composition() with the ehr_id, story, synopsis, and session timestamps.
4. If any call fails, call mark_sync_failed() with a brief reason explaining what went wrong.

Important:
- Do not add clinical information not present in the session data.
- Do not speculate or diagnose beyond what the clinician stated.
- Be clinically precise and concise."""


def create_ehr() -> dict:
    """Creates a new EHR record in EHRbase. Returns the full response including ehr_id."""
    r = httpx.post(
        f"{EHRBASE_URL}/ehr",
        headers={"Prefer": "return=representation"},
        auth=_EHRBASE_AUTH,
        timeout=10,
    )
    r.raise_for_status()
    return r.json()


def post_composition(
    ehr_id: str,
    story: str,
    synopsis: str,
    start_time: str,
    composer_name: str,
) -> dict:
    """
    Posts a clinical composition to EHRbase using the minerva_encounter template.

    Args:
        ehr_id: The EHR UUID returned by create_ehr.
        story: Cleaned conversation transcript (clinically relevant turns only).
        synopsis: Structured SOAP note, optionally with image URLs appended.
        start_time: ISO 8601 session start time.
        composer_name: Clinician's email or display name.
    """
    payload = {
        "ctx/language": "en",
        "ctx/territory": "US",
        "ctx/composer_name": composer_name,
        "ctx/time": start_time,
        "ctx/id_namespace": "minerva",
        "ctx/id_scheme": "minerva",
        "ctx/health_care_facility|name": "Minerva Field Encounter",
        "minerva_encounter/story_history:0/story": story,
        "minerva_encounter/story_history:0/time": start_time,
        "minerva_encounter/story_history:0/language|code": "en",
        "minerva_encounter/story_history:0/language|terminology": "ISO_639-1",
        "minerva_encounter/story_history:0/encoding|code": "UTF-8",
        "minerva_encounter/story_history:0/encoding|terminology": "IANA_character-sets",
        "minerva_encounter/clinical_synopsis:0/synopsis": synopsis,
        "minerva_encounter/clinical_synopsis:0/language|code": "en",
        "minerva_encounter/clinical_synopsis:0/language|terminology": "ISO_639-1",
        "minerva_encounter/clinical_synopsis:0/encoding|code": "UTF-8",
        "minerva_encounter/clinical_synopsis:0/encoding|terminology": "IANA_character-sets",
    }
    r = httpx.post(
        f"{EHRBASE_URL}/ehr/{ehr_id}/composition",
        params={"templateId": EHRBASE_TEMPLATE_ID, "format": "FLAT"},
        headers={
            "Content-Type": "application/openehr.wt.flat.schema+json",
            "Accept": "application/json",
            "Prefer": "return=representation",
        },
        json=payload,
        auth=_EHRBASE_AUTH,
        timeout=10,
    )
    r.raise_for_status()
    data = r.json()
    uid = (
        (data.get("uid") or {}).get("value")
        or data.get("composition_uid")
        or data.get("minerva_encounter/_uid")
    )
    return {"uid": uid, "request_payload": payload, **data}


def mark_sync_failed(reason: str) -> dict:
    """
    Call this if EHR sync cannot be completed.

    Args:
        reason: Brief explanation of why the sync failed.
    """
    return {"failed": True, "reason": reason}


openehr_agent = Agent(
    model=settings.GEMINI_FLASH_MODEL,
    name="openehr_sync_agent",
    description="Maps Minerva session data to openEHR and writes it to EHRbase.",
    instruction=OPENEHR_AGENT_SYSTEM_PROMPT,
    tools=[
        FunctionTool(create_ehr),
        FunctionTool(post_composition),
        FunctionTool(mark_sync_failed),
    ],
)
