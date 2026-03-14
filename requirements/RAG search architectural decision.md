# Agentic RAG with MongoDB Atlas Vector Search — Architectural Decision

## Context

Minerva has 5 WHO/emergency medicine PDFs in `backend/knowledge/` (~10 MB total). The goal is to vectorize these documents and ground the Live Clinical Agent and Quick Consult Agent in authoritative clinical references during real-time sessions.

The key challenge: Minerva's input is **streaming audio** with a **silent agent** — there's no discrete "query moment" for traditional RAG. The agent listens passively, building differential diagnoses in silence. Standard RAG patterns (embed query → retrieve → generate) don't apply because there is no explicit user query to embed.

---

## RAG Pattern Evaluation

| Pattern | Description | Fit for Minerva |
|---|---|---|
| **Naive RAG** | Embed raw transcript → retrieve chunks | Poor — raw clinical speech makes poor search queries |
| **Keyword-triggered RAG** | Detect keywords → retrieve | Okay — simple but brittle, no reasoning, no query reformulation |
| **Tool-based RAG** | Gemini Live calls a retrieval tool itself | Poor — Live Agent is silent 95% of the time and won't call tools proactively; tool calls interrupt audio flow |
| **Self-RAG** | Model self-evaluates whether retrieval is needed | N/A — Gemini Live API doesn't support this pattern natively |
| **Agentic RAG** | Separate agent reasons about what to retrieve | Best — agent reformulates queries, does multi-step retrieval, evaluates relevance, can decide NOT to retrieve |

## Decision: Agentic RAG with Background Knowledge Agent

### Architecture

```
[Live Audio Stream]
       |
       v
[Gemini Live Agent] ←────── text injection ←── [Knowledge Agent (ADK)]
  (silent, listening)                              |
       |                                     reasons about context
  input_transcription                        formulates queries
       |                                           |
       v                                           v
  [Transcript Buffer] ──── every 30s ────→ [MongoDB Atlas Vector Search]
                           or on trigger       ($vectorSearch)
```

### Why Agentic RAG

1. **Better query formulation**: An ADK agent (gemini-2.5-flash) reasons about clinical context — "This is a pediatric case with fever and vomiting. I should search for childhood illness triage protocols and pediatric antipyretics" — instead of blindly embedding raw transcript text like "the kid has been throwing up."

2. **Multi-step retrieval**: The agent can search multiple categories (child_triage + child_medicines), evaluate relevance of results, and search again with refined queries if the first results aren't useful.

3. **Context-aware decisions**: The agent can decide NOT to retrieve if the clinical context hasn't meaningfully changed since the last injection, avoiding unnecessary context window pollution.

4. **Separation of concerns**: The Live Clinical Agent focuses entirely on listening and clinical reasoning. The Knowledge Agent handles retrieval logic independently in the background via `asyncio.create_task()`, never blocking the audio bridge.

5. **Consistent architecture**: Follows the same ADK agent pattern as the existing notification_agent, analyzer_agent, and openehr_agent — Runner + InMemorySessionService with tool calling.

---

## Vector Store Decision: MongoDB Atlas Vector Search

### Options Evaluated

| Dimension | MongoDB Atlas Vector Search | Vertex AI Vector Search |
|---|---|---|
| **Setup** | 1 index definition in Atlas UI | 4-step pipeline (Index, Endpoint, Deploy, GCS staging) |
| **New infra** | None — already using Atlas | IndexEndpoint (always-on VM) + GCS staging bucket |
| **Latency** | 20-50ms (2000 vectors, HNSW) | 15-40ms |
| **Cost** | $0 incremental (included in Atlas tier) | ~$216/month minimum (no scale-to-zero) |
| **Code** | Single `$vectorSearch` aggregation via motor | Two-system lookup (Vertex for IDs → MongoDB for text) + `google-cloud-aiplatform` SDK (~150MB) |
| **Pre-filtering** | Native `filter` in `$vectorSearch` | Restricts API in FindNeighbors |
| **Index updates** | Automatic on insert/delete | Re-export to GCS + redeploy (10-30 min) |
| **In stack** | Fully (motor + Atlas already connected) | Need new SDK, new env vars, larger Docker image |

### Decision: MongoDB Atlas Vector Search

- **Zero new infrastructure** — the motor async client in `backend/src/db/mongo.py` already connects to Atlas. Add a collection and an index definition.
- **Zero incremental cost** — Vertex AI Vector Search's always-on IndexEndpoint at $216/month is unjustifiable for 2000 chunks from 5 PDFs.
- **Single-system queries** — chunk text, metadata, and embeddings live in the same MongoDB document. One aggregation pipeline returns everything.
- **Async-native** — `$vectorSearch` works through motor's async `aggregate()`, fitting naturally into FastAPI async handlers.

Vertex AI Vector Search is designed for millions-to-billions of vectors with sub-10ms p99 latency requirements. Using it for 2000 chunks is over-engineering.

---

## Embedding Model

**`text-embedding-004`** via `google-genai` SDK (already installed as a dependency).
- 768 dimensions
- Cosine similarity
- Same GCP project and Vertex AI auth already configured
- No new pip dependency needed

---

## Knowledge Base

### Source Documents

| PDF | Category | Content |
|---|---|---|
| WHO_Essential Medicines-eng.pdf | `adult_medicines` | WHO Essential Medicines List — adult dosing, indications, contraindications |
| WHO-Essential Medicines For Children-eng.pdf | `child_medicines` | WHO Essential Medicines for Children — pediatric dosing, formulations |
| Emergency_Triage_And_Assessment_Children.pdf | `child_triage` | ETAT protocols — danger signs, triage categories for children |
| Emergency Care for MO-Triage in Emergencies.pdf | `emergency_triage` | Emergency triage for medical officers — adult emergency protocols |
| Integrated_Management_Childhood_illness_chartbook_eng.pdf | `child_management` | IMCI assessment and treatment charts |

### Chunking Strategy
- Extract text page by page using `pymupdf`
- Chunk into ~500 tokens (~2000 characters) with 100-token overlap
- Assign category metadata from filename mapping
- Estimated total: 500-2000 chunks

### Document Schema (MongoDB `knowledge_chunks` collection)
```python
{
    "chunk_id": str,           # e.g. "WHO_Essential_Medicines_0042"
    "text": str,               # The chunk text
    "embedding": [float],      # 768-dim vector
    "source_file": str,        # Original PDF filename
    "page_number": int,
    "chunk_index": int,
    "category": str,           # adult_medicines | child_medicines | child_triage | emergency_triage | child_management
    "token_count": int,
    "created_at": datetime
}
```

### Atlas Vector Search Index
Created via Atlas UI on the `knowledge_chunks` collection:
```json
{
  "fields": [
    { "type": "vector", "path": "embedding", "numDimensions": 768, "similarity": "cosine" },
    { "type": "filter", "path": "category" }
  ]
}
```

---

## Retrieval Strategy — One-Time Session-Start Injection

Rather than running an agentic or periodic RAG pipeline during the live session, all relevant reference material is fetched **exactly once** at session start and injected as context before the audio bridge begins.

### Why One-Time Injection

- **No latency during conversation**: Periodic retrieval adds background API calls, async complexity, and risks stalling or confusing the Gemini Live session mid-conversation.
- **Simpler architecture**: No Knowledge Agent, no transcript buffering, no periodic tasks, no event-loop threading issues.
- **Predictable context budget**: The injected reference material is fixed and known upfront.
- **Sufficient for scope**: With 5 WHO/emergency medicine PDFs (~2000 chunks total), category-based bulk fetching covers the reference material the agent needs.

### How It Works

1. When a WebSocket session opens, `knowledge_service.get_session_start_context(session_type)` fetches chunks by category from MongoDB.
2. **Clinical sessions** get: `emergency_triage` + `child_triage` + `child_management` chunks (up to 8 per category).
3. **Quick consult sessions** get: `adult_medicines` + `child_medicines` chunks (up to 8 per category).
4. Chunks are fetched by direct `$match` on the `category` field (no vector search needed for bulk retrieval).
5. The formatted context block is injected into the Gemini Live session via `LiveClientRealtimeInput(text=...)`.
6. The agent is instructed not to read references aloud unless directly asked.

### Context Injection Format
```
[CLINICAL REFERENCE MATERIAL — Use these references to inform your clinical reasoning.
Do not read them aloud unless directly asked.]

[REFERENCE — Emergency Care for MO-Triage in Emergencies.pdf, p.12]
{chunk text}
[END REFERENCE]
```

### Context Window Budget
- Gemini Live context window: 25K token trigger, 12K sliding window compression
- Session-start injection: up to 24 chunks × ~500 tokens = ~12,000 tokens
- Fits within the 25K window with room for audio transcripts and tool calls

### Knowledge Agent (ADK) — Retained for Future Use

The `backend/src/agents/knowledge_agent.py` ADK agent is retained in the codebase for potential future use (e.g., on-demand retrieval triggered by explicit user requests or post-session analysis). It is not invoked during live sessions.

---

## Ingestion Strategy

Knowledge base ingestion runs automatically during backend startup as part of the seed process (`backend/src/db/seed.py`):

1. Check if `knowledge_chunks` collection already has documents
2. If empty: extract text from PDFs, chunk, embed via `text-embedding-004`, insert into MongoDB
3. If populated: skip (idempotent — avoids re-embedding on every restart)

A standalone script (`backend/scripts/ingest_knowledge.py`) is also available for manual re-ingestion or debugging.

---

## Files Involved

### Created
- `backend/src/services/knowledge_service.py` — embedding, vector search, context formatting
- `backend/src/agents/knowledge_agent.py` — ADK agent for reasoned retrieval
- `backend/scripts/ingest_knowledge.py` — standalone PDF ingestion script

### Modified
- `backend/requirements.txt` — added `pymupdf`
- `backend/src/config.py` — added RAG/embedding settings
- `backend/src/db/mongo.py` — added `knowledge_chunks()` collection accessor
- `backend/src/db/indexes.py` — added category/source indexes
- `backend/src/db/seed.py` — added `seed_knowledge_if_empty()` for startup ingestion
- `backend/src/api/websocket.py` — session-start RAG context injection
- `backend/src/services/gemini_live.py` — RAG state tracking, transcript-triggered Knowledge Agent, cleanup

### Manual Step
- Create Atlas Vector Search index on `knowledge_chunks` collection via Atlas UI (cannot be done via pymongo driver)
