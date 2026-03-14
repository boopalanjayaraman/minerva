"""
PDF Knowledge Base Ingestion Script.

Reads PDFs from backend/knowledge/, chunks the text, generates embeddings
via text-embedding-004, and upserts into MongoDB knowledge_chunks collection.

Usage:
    cd backend
    python -m scripts.ingest_knowledge

Re-running is safe — uses source_file + chunk_index as logical key for upserts.
"""
import asyncio
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import fitz  # pymupdf

# Ensure the backend src is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import settings  # noqa: E402
from src.db import mongo  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"

# Category mapping from filename to category tag
CATEGORY_MAP = {
    "WHO_Essential Medicines-eng.pdf": "adult_medicines",
    "WHO-Essential Medicines For Children-eng.pdf": "child_medicines",
    "Emergency_Triage_And_Assessment_Children.pdf": "child_triage",
    "Emergency Care for MO-Triage in Emergencies.pdf": "emergency_triage",
    "Integrated_Management_Childhood_illness_chartbook_eng.pdf": "child_management",
}

# Chunking parameters
CHUNK_SIZE_CHARS = 2000  # ~500 tokens
CHUNK_OVERLAP_CHARS = 400  # ~100 tokens


def extract_text_by_page(pdf_path: Path) -> list[tuple[int, str]]:
    """Extract text from each page of a PDF. Returns list of (page_number, text)."""
    doc = fitz.open(str(pdf_path))
    pages = []
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        if text.strip():
            pages.append((page_num + 1, text))
    doc.close()
    return pages


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE_CHARS, overlap: int = CHUNK_OVERLAP_CHARS) -> list[str]:
    """Split text into overlapping chunks."""
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]

        # Try to break at a sentence boundary
        if end < len(text):
            last_period = chunk.rfind(". ")
            last_newline = chunk.rfind("\n")
            break_at = max(last_period, last_newline)
            if break_at > chunk_size * 0.5:
                chunk = chunk[: break_at + 1]
                end = start + break_at + 1

        if chunk.strip():
            chunks.append(chunk.strip())

        start = end - overlap
        if start >= len(text):
            break

    return chunks


def process_pdf(pdf_path: Path, category: str) -> list[dict]:
    """Process a single PDF into chunk documents (without embeddings yet)."""
    logger.info("Processing: %s (category: %s)", pdf_path.name, category)
    pages = extract_text_by_page(pdf_path)

    documents = []
    chunk_index = 0

    for page_num, page_text in pages:
        chunks = chunk_text(page_text)
        for chunk in chunks:
            # Estimate token count (~4 chars per token)
            token_count = len(chunk) // 4

            documents.append({
                "chunk_id": f"{pdf_path.stem}_{chunk_index:04d}",
                "text": chunk,
                "source_file": pdf_path.name,
                "page_number": page_num,
                "chunk_index": chunk_index,
                "category": category,
                "token_count": token_count,
                "created_at": datetime.now(tz=timezone.utc),
            })
            chunk_index += 1

    logger.info("  -> %d chunks extracted", len(documents))
    return documents


async def embed_chunks(documents: list[dict]) -> list[dict]:
    """Generate embeddings for all chunk documents."""
    from google import genai

    client = genai.Client(
        vertexai=True,
        project=settings.GCP_PROJECT,
        location=settings.GCP_LOCATION,
    )

    # Truncate any oversized chunks (model limit ~8K tokens per text)
    max_chars = 8000 * 4
    texts = [doc["text"][:max_chars] for doc in documents]

    # Batch size of 20 to stay under the 20K token per-request limit
    batch_size = 20
    logger.info("Embedding %d chunks in batches of %d...", len(texts), batch_size)

    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        result = client.models.embed_content(
            model=settings.EMBEDDING_MODEL,
            contents=batch,
        )
        all_embeddings.extend([list(e.values) for e in result.embeddings])
        logger.info("  Embedded batch %d-%d", i, min(i + batch_size, len(texts)))

    for doc, embedding in zip(documents, all_embeddings):
        doc["embedding"] = embedding

    return documents


async def upsert_to_mongodb(documents: list[dict]) -> int:
    """Upsert chunk documents into MongoDB. Returns number of upserted docs."""
    collection = mongo.knowledge_chunks()
    upserted = 0

    for doc in documents:
        result = await collection.update_one(
            {
                "source_file": doc["source_file"],
                "chunk_index": doc["chunk_index"],
            },
            {"$set": doc},
            upsert=True,
        )
        if result.upserted_id or result.modified_count:
            upserted += 1

    return upserted


async def main():
    if not KNOWLEDGE_DIR.exists():
        logger.error("Knowledge directory not found: %s", KNOWLEDGE_DIR)
        sys.exit(1)

    pdf_files = list(KNOWLEDGE_DIR.glob("*.pdf"))
    if not pdf_files:
        logger.error("No PDF files found in %s", KNOWLEDGE_DIR)
        sys.exit(1)

    logger.info("Found %d PDF files in %s", len(pdf_files), KNOWLEDGE_DIR)

    # Connect to MongoDB
    await mongo.connect()

    all_documents = []
    for pdf_path in pdf_files:
        category = CATEGORY_MAP.get(pdf_path.name, "general")
        if pdf_path.name not in CATEGORY_MAP:
            logger.warning("  No category mapping for %s, using 'general'", pdf_path.name)
        documents = process_pdf(pdf_path, category)
        all_documents.extend(documents)

    logger.info("\nTotal chunks to process: %d", len(all_documents))

    # Generate embeddings
    all_documents = await embed_chunks(all_documents)

    # Upsert to MongoDB
    logger.info("Upserting to MongoDB collection 'knowledge_chunks'...")
    upserted = await upsert_to_mongodb(all_documents)
    logger.info("Upserted %d documents", upserted)

    # Print summary
    logger.info("\n=== Ingestion Summary ===")
    categories = {}
    total_tokens = 0
    for doc in all_documents:
        cat = doc["category"]
        categories[cat] = categories.get(cat, 0) + 1
        total_tokens += doc["token_count"]

    for cat, count in sorted(categories.items()):
        logger.info("  %s: %d chunks", cat, count)
    logger.info("  Total chunks: %d", len(all_documents))
    logger.info("  Total tokens (approx): %d", total_tokens)
    logger.info("  Embedding dimensions: 768")

    logger.info(
        "\nNext step: Create an Atlas Vector Search index on the "
        "'knowledge_chunks' collection via the Atlas UI with this definition:"
    )
    logger.info(
        '  {"fields": [{"type": "vector", "path": "embedding", '
        '"numDimensions": 768, "similarity": "cosine"}, '
        '{"type": "filter", "path": "category"}]}'
    )

    await mongo.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
