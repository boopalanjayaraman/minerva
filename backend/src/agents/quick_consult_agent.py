"""
Google ADK agent for quick consult conversation summarisation.

Produces a concise plain-text summary of the AI conversation — no SOAP format,
no clinical scoring, just a brief readable account of what was discussed.
"""
from google.adk.agents import Agent

from src.config import settings

QUICK_CONSULT_PROMPT = """You are a clinical assistant for Minerva summarising a quick AI consultation.

You will receive a conversation transcript between a clinician and Minerva AI.

Your task: produce a brief, clear summary of the conversation.

RULES:
- Summarise what was asked and what was discussed — be factual and concise.
- Do not fabricate details not present in the transcript.
- Write in plain prose (no SOAP format, no headings).
- If photos were mentioned, note that briefly.
- Keep it under 200 words.
- The title should be a short phrase (max 8 words) capturing the main topic.

OUTPUT FORMAT — respond ONLY with the following JSON. No markdown, no preamble:
{
  "title": "<short topic title, max 8 words>",
  "quick_summary": "<brief plain-text summary of the consultation, under 200 words>"
}"""

quick_consult_agent = Agent(
    model=settings.GEMINI_FLASH_MODEL,
    name="quick_consult_agent",
    description="Summarises a quick AI consultation conversation into a brief plain-text summary.",
    instruction=QUICK_CONSULT_PROMPT,
    tools=[],
)
