"""
Seed data helpers run during application startup.
- Contacts: loaded from backend/contacts.json into the contacts collection (if empty).
- API keys: the DEVICE_API_KEY_HASH env var is ensured to exist in api_keys (if empty).
"""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from src.config import settings
from src.db import mongo

logger = logging.getLogger(__name__)

_CONTACTS_FILE = Path(__file__).resolve().parents[2] / "contacts.json"

Sync_Contacts_Always = True

async def seed_contacts_if_empty() -> None:
    count = await mongo.contacts().count_documents({})
    if Sync_Contacts_Always == False and count > 0:
        logger.info("Contacts collection already has %d documents — skipping seed.", count)
        return

    if not _CONTACTS_FILE.exists():
        logger.warning("contacts.json not found at %s — skipping contact seed.", _CONTACTS_FILE)
        return

    with open(_CONTACTS_FILE, encoding="utf-8") as f:
        data = json.load(f)

    contacts = data if isinstance(data, list) else data.get("contacts", [])
    if not contacts:
        logger.warning("contacts.json is empty — skipping contact seed.")
        return

    await mongo.contacts().insert_many(contacts)
    logger.info("Seeded %d contacts from contacts.json.", len(contacts))


async def seed_api_keys_if_empty() -> None:
    count = await mongo.api_keys().count_documents({})
    if count > 0:
        logger.info("api_keys collection already has %d documents — skipping seed.", count)
        return

    key_hash = settings.DEVICE_API_KEY_HASH
    if not key_hash or key_hash.startswith("$2b$12$PLACEHOLDER"):
        logger.warning("DEVICE_API_KEY_HASH is not set or is a placeholder — skipping api_key seed.")
        return

    await mongo.api_keys().insert_one({
        "key_hash": key_hash,
        "label": "pi-zero-device-1",
        "created_at": datetime.now(tz=timezone.utc),
        "active": True,
    })
    logger.info("Seeded hardware API key from DEVICE_API_KEY_HASH.")


async def seed_knowledge_if_empty() -> None:
    """Ingest PDFs from backend/knowledge/ into knowledge_chunks if the collection is empty."""
    count = await mongo.knowledge_chunks().count_documents({})
    if count > 0:
        logger.info("knowledge_chunks collection already has %d documents — skipping ingestion.", count)
        return

    knowledge_dir = Path(__file__).resolve().parents[2] / "knowledge"
    if not knowledge_dir.exists():
        logger.warning("knowledge/ directory not found at %s — skipping knowledge ingestion.", knowledge_dir)
        return

    pdf_files = list(knowledge_dir.glob("*.pdf"))
    if not pdf_files:
        logger.warning("No PDF files found in %s — skipping knowledge ingestion.", knowledge_dir)
        return

    try:
        import fitz  # pymupdf
    except ImportError:
        logger.warning("pymupdf not installed — skipping knowledge ingestion. Run: pip install pymupdf")
        return

    category_map = {
        "WHO_Essential Medicines-eng.pdf": "adult_medicines",
        "WHO-Essential Medicines For Children-eng.pdf": "child_medicines",
        "Emergency_Triage_And_Assessment_Children.pdf": "child_triage",
        "Emergency Care for MO-Triage in Emergencies.pdf": "emergency_triage",
        "Integrated_Management_Childhood_illness_chartbook_eng.pdf": "child_management",
    }

    chunk_size = 2000  # ~500 tokens
    chunk_overlap = 400  # ~100 tokens

    all_documents = []
    for pdf_path in pdf_files:
        category = category_map.get(pdf_path.name, "general")
        logger.info("Processing knowledge PDF: %s (category: %s)", pdf_path.name, category)

        doc = fitz.open(str(pdf_path))
        chunk_index = 0
        for page_num in range(len(doc)):
            page_text = doc[page_num].get_text()
            if not page_text.strip():
                continue

            # Chunk the page text
            if len(page_text) <= chunk_size:
                chunks = [page_text.strip()]
            else:
                chunks = []
                start = 0
                while start < len(page_text):
                    end = start + chunk_size
                    chunk = page_text[start:end]
                    if end < len(page_text):
                        break_at = max(chunk.rfind(". "), chunk.rfind("\n"))
                        if break_at > chunk_size * 0.5:
                            chunk = chunk[: break_at + 1]
                            end = start + break_at + 1
                    if chunk.strip():
                        chunks.append(chunk.strip())
                    start = end - chunk_overlap
                    if start >= len(page_text):
                        break

            for chunk in chunks:
                all_documents.append({
                    "chunk_id": f"{pdf_path.stem}_{chunk_index:04d}",
                    "text": chunk,
                    "source_file": pdf_path.name,
                    "page_number": page_num + 1,
                    "chunk_index": chunk_index,
                    "category": category,
                    "token_count": len(chunk) // 4,
                    "created_at": datetime.now(tz=timezone.utc),
                })
                chunk_index += 1
        doc.close()

    if not all_documents:
        logger.warning("No text extracted from PDFs — skipping knowledge ingestion.")
        return

    logger.info("Extracted %d chunks from %d PDFs. Generating embeddings...", len(all_documents), len(pdf_files))

    # Generate embeddings
    try:
        from google import genai
        client = genai.Client(
            vertexai=True,
            project=settings.GCP_PROJECT,
            location=settings.GCP_LOCATION,
        )

        # Truncate any oversized chunks (model limit ~8K tokens per text)
        max_chars = 8000 * 4  # ~8K tokens
        texts = [d["text"][:max_chars] for d in all_documents]

        # Batch size of 20 to stay under the 20K token per-request limit
        batch_size = 20
        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            result = client.models.embed_content(
                model=settings.EMBEDDING_MODEL,
                contents=batch,
            )
            all_embeddings.extend([list(e.values) for e in result.embeddings])
            logger.info("  Embedded batch %d-%d of %d", i, min(i + batch_size, len(texts)), len(texts))

        for doc_item, embedding in zip(all_documents, all_embeddings):
            doc_item["embedding"] = embedding

    except Exception as e:
        logger.error("Embedding generation failed: %s — inserting chunks without embeddings.", e)

    # Insert all documents
    await mongo.knowledge_chunks().insert_many(all_documents)
    logger.info("Seeded %d knowledge chunks into knowledge_chunks collection.", len(all_documents))

    # Log category breakdown
    categories: dict[str, int] = {}
    for d in all_documents:
        categories[d["category"]] = categories.get(d["category"], 0) + 1
    for cat, cnt in sorted(categories.items()):
        logger.info("  %s: %d chunks", cat, cnt)


async def run_all_seeds() -> None:
    await seed_contacts_if_empty()
    await seed_api_keys_if_empty()
    await seed_knowledge_if_empty()
