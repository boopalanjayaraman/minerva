"""
Knowledge service for session-start RAG context injection.

Fetches relevant chunks from the knowledge_chunks collection by category
and formats them for injection into Gemini Live sessions.

- Clinical sessions: emergency triage + child triage chunks
- Quick consult sessions: adult medicines + child medicines chunks
"""
import logging
from typing import Optional

from src.db import mongo

logger = logging.getLogger(__name__)


async def get_chunks_by_category(
    categories: list[str],
    limit_per_category: int = 10,
) -> list[dict]:
    """Fetch chunks from MongoDB by category (no vector search needed).

    Returns chunks sorted by page order within each category.
    """
    pipeline = [
        {"$match": {"category": {"$in": categories}}},
        {"$sort": {"category": 1, "page_number": 1, "chunk_index": 1}},
        {"$group": {
            "_id": "$category",
            "chunks": {"$push": {
                "text": "$text",
                "category": "$category",
                "source_file": "$source_file",
                "page_number": "$page_number",
            }},
        }},
        {"$project": {
            "chunks": {"$slice": ["$chunks", limit_per_category]},
        }},
    ]

    results = await mongo.knowledge_chunks().aggregate(pipeline).to_list(len(categories))

    all_chunks = []
    for group in results:
        all_chunks.extend(group["chunks"])

    return all_chunks


async def get_session_start_context(session_type: str) -> str:
    """Fetch all relevant reference chunks for one-time session-start injection.

    For clinical sessions: emergency triage protocols, child triage, child management.
    For quick consult sessions: adult medicines, child medicines.
    """
    try:
        if session_type == "clinical":
            chunks = await get_chunks_by_category(
                categories=["emergency_triage", "child_triage", "child_management"],
                limit_per_category=8,
            )
        else:
            chunks = await get_chunks_by_category(
                categories=["adult_medicines", "child_medicines"],
                limit_per_category=8,
            )

        if not chunks:
            logger.info("No knowledge chunks found for session type '%s'", session_type)
            return ""

        context = format_context_block(chunks)
        logger.info(
            "Prepared session-start context: %d chunks, ~%d chars for %s session",
            len(chunks), len(context), session_type,
        )
        return context

    except Exception as e:
        logger.warning("Failed to fetch session-start RAG context: %s", e)
        return ""


def format_context_block(chunks: list[dict]) -> str:
    """Format retrieved chunks for injection into Gemini Live session."""
    if not chunks:
        return ""

    blocks = []
    for chunk in chunks:
        source = chunk.get("source_file", "unknown")
        page = chunk.get("page_number", "?")
        text = chunk.get("text", "")
        blocks.append(
            f"[REFERENCE — {source}, p.{page}]\n{text}\n[END REFERENCE]"
        )

    return (
        "[CLINICAL REFERENCE MATERIAL — Use these references to inform your clinical reasoning. "
        "Do not read them aloud unless directly asked.]\n\n"
        + "\n\n".join(blocks)
    )
