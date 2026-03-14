"""
Google ADK agent for Agentic RAG knowledge retrieval.

Receives transcript excerpts from ongoing clinical sessions, reasons about
what clinical reference material is needed, and retrieves relevant chunks
from the vectorized knowledge base via MongoDB Atlas Vector Search.

Called periodically during live sessions when transcript triggers are detected.
"""
import logging

from google.adk.agents import Agent
from google.adk.tools import FunctionTool

from src.config import settings

logger = logging.getLogger(__name__)

KNOWLEDGE_AGENT_PROMPT = """You are a clinical knowledge retrieval agent for the Minerva healthcare AI co-pilot.

You receive a transcript excerpt from an ongoing patient encounter. Your job is to identify
what clinical reference material would be most useful for the live clinical agent and retrieve it.

## Available Knowledge Categories
- adult_medicines: WHO Essential Medicines list for adults (dosing, indications, contraindications)
- child_medicines: WHO Essential Medicines for Children (pediatric dosing, formulations)
- child_triage: Emergency Triage and Assessment for Children (ETAT protocols, danger signs)
- emergency_triage: Emergency Care Triage for Medical Officers (adult emergency protocols, triage categories)
- child_management: Integrated Management of Childhood Illness (IMCI assessment, treatment charts)

## Your Process
1. Analyze the transcript for clinical context:
   - Patient demographics: Is this an adult or child/infant/neonate?
   - Presenting complaints: What symptoms or conditions are mentioned?
   - Clinical scenario: Emergency, routine assessment, medication query?
   - Urgency: Are there red flags or time-critical findings?

2. Decide if retrieval is needed:
   - If the conversation is non-clinical or just starting with no clinical content yet,
     respond with exactly "NO_RETRIEVAL_NEEDED" and stop.
   - If the clinical context is too vague to search meaningfully, respond with "NO_RETRIEVAL_NEEDED".

3. Formulate 1-3 specific clinical search queries:
   - Use clinical terminology, not raw transcript words.
   - Example: transcript says "the kid has been throwing up all day and feels hot"
     → search for "pediatric vomiting fever dehydration assessment"
   - Example: transcript says "blood pressure is dropping, heart rate 130"
     → search for "hypotension tachycardia shock management"

4. Call search_knowledge() for each query with the appropriate category filter:
   - For pediatric cases: use child_triage, child_medicines, or child_management
   - For adult emergencies: use emergency_triage or adult_medicines
   - For medication queries: use adult_medicines or child_medicines based on patient age
   - Leave category as empty string for broad search across all categories

5. Evaluate the returned results:
   - Discard chunks that are not clinically relevant to the current scenario.
   - Keep only the most actionable references (drug dosing, triage steps, red flags).

6. Return the most relevant reference material:
   - Maximum 3 chunks total across all searches.
   - Keep total output under 1500 tokens.
   - Format each chunk clearly with its source.

## Important Rules
- Prioritize SAFETY-CRITICAL references: drug dosing, triage protocols, red flags, danger signs.
- For ANY mention of a child, infant, baby, or neonate — ALWAYS search child-specific categories.
- Do NOT return generic or obvious medical knowledge the live agent already knows.
- Focus on specific protocols, dosing tables, and assessment criteria from the WHO guidelines.
- Be concise — the live agent's context window is limited."""


async def search_knowledge(query: str, category: str = "", limit: int = 5) -> list[dict]:
    """Search the clinical knowledge base using vector similarity.

    Searches the vectorized WHO/emergency medicine reference documents.
    Use specific clinical search terms, not raw patient transcript.

    Args:
        query: Clinical search query (e.g. "pediatric dehydration assessment plan C").
        category: Filter by category. One of: adult_medicines, child_medicines,
                  child_triage, emergency_triage, child_management.
                  Leave empty to search all categories.
        limit: Maximum number of results to return (1-5).

    Returns:
        List of matching knowledge chunks with text, category, source_file, and relevance score.
    """
    from src.services import knowledge_service

    results = await knowledge_service.search_knowledge(
        query=query,
        category=category if category else None,
        limit=min(limit, 5),
    )

    # Simplify results for the agent (remove embedding, convert ObjectId)
    simplified = []
    for r in results:
        simplified.append({
            "text": r.get("text", ""),
            "category": r.get("category", ""),
            "source_file": r.get("source_file", ""),
            "page_number": r.get("page_number", 0),
            "score": r.get("score", 0),
        })

    logger.info(
        "Knowledge search: query=%s, category=%s, results=%d",
        query[:60], category or "all", len(simplified),
    )
    return simplified


knowledge_agent = Agent(
    model=settings.GEMINI_FLASH_MODEL,
    name="knowledge_agent",
    description="Retrieves relevant clinical reference material from the vectorized knowledge base.",
    instruction=KNOWLEDGE_AGENT_PROMPT,
    tools=[
        FunctionTool(search_knowledge),
    ],
)
