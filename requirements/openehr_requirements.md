# Minerva — OpenEHR Integration Requirements (Hackathon-Optimised)

---

## 1. Overview

After a live session ends, Minerva fires a **non-blocking background task** that hands off the completed session to a **Google ADK agent**. The agent uses Gemini to reason about the clinical data, intelligently map it to openEHR fields, and write it into a local **EHRbase** instance via two API calls:

1. `POST /ehr` — create an EHR record for the patient encounter.
2. `POST /ehr/{ehr_id}/composition` — write the structured clinical note into that EHR.

The agent handles the mapping — it decides what goes where, cleans up the transcript, formats the SOAP note, and includes or excludes image references based on what is clinically meaningful. No hard-coded string concatenation for field mapping.

EHRbase runs locally in Docker. It is an internal service with no internet exposure.

---

## 2. Hackathon Scope Boundaries

| In scope | Out of scope |
|---|---|
| Google ADK agent for intelligent field mapping | Patient identity / MPI matching |
| Create EHR + composition per session | FHIR bridge / HL7 |
| Local EHRbase Docker | Multi-tenant EHRbase |
| Retry once on failure | AQL queries on frontend |
| Store EHR IDs back in MongoDB | ICD/SNOMED code assignment |
| Agent reasoning logged to MongoDB | Reconcile/background polling task |

---

## 3. Local Docker Setup — EHRbase

EHRbase (Java) requires PostgreSQL. Both run in Docker Compose.

### `backend/docker-compose.openehr.yml`

```yaml
version: "3.8"

services:
  ehrdb:
    image: postgres:14-alpine
    container_name: minerva_ehrdb
    restart: unless-stopped
    environment:
      POSTGRES_USER: ehrbase
      POSTGRES_PASSWORD: ehrbase
      POSTGRES_DB: ehrbase
    volumes:
      - ehrdb_data:/var/lib/postgresql/data
    networks:
      - ehr_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ehrbase"]
      interval: 5s
      timeout: 5s
      retries: 10

  ehrbase:
    image: ehrbase/ehrbase:2.5.0        # pin to stable release
    container_name: minerva_ehrbase
    restart: unless-stopped
    depends_on:
      ehrdb:
        condition: service_healthy
    ports:
      - "8083:8080"
    environment:
      DB_URL: jdbc:postgresql://ehrdb:5432/ehrbase
      DB_USER: ehrbase
      DB_PASS: ehrbase
      SYSTEM_ALLOW_TEMPLATE_OVERWRITE: "true"
      ADMIN_API_ACTIVE: "true"
      SERVER_NODENAME: "minerva.local"
      SECURITY_AUTHTYPE: NONE          # no auth — local only
    networks:
      - ehr_net
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:8080/ehrbase/rest/openehr/v1/definition/template/adl1.4 || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 60s               # EHRbase takes ~45s to boot

volumes:
  ehrdb_data:

networks:
  ehr_net:
    driver: bridge
```

**Start:**
```bash
cd backend
docker compose -f docker-compose.openehr.yml up -d
```

**Base URL:** `http://localhost:8083/ehrbase/rest/openehr/v1`

---

## 4. Operational Template (OPT)

A single minimal template is pre-loaded into EHRbase. The agent maps all session data into this template's two slots.

**Template ID:** `minerva_encounter`

| Archetype | Role |
|---|---|
| `openEHR-EHR-COMPOSITION.encounter.v1` | Document root |
| `openEHR-EHR-OBSERVATION.story.v1` | Cleaned conversation narrative |
| `openEHR-EHR-EVALUATION.clinical_synopsis.v1` | Structured SOAP summary + image URLs |

> No multimedia archetype. The agent embeds image GCS URLs as plain text in the synopsis when clinically relevant.

**Template file:** `backend/openehr/templates/minerva_encounter.opt`
Generated once via [openEHR Archetype Designer](https://tools.openehr.org/designer) (free, online).

**One-time upload script:**
```bash
# backend/scripts/upload_template.sh
curl -X POST \
  http://localhost:8083/ehrbase/rest/openehr/v1/definition/template/adl1.4 \
  -H "Content-Type: application/xml" \
  --data-binary @openehr/templates/minerva_encounter.opt \
  -w "\nHTTP %{http_code}\n"
```

Template is also auto-uploaded at backend startup if EHRbase is reachable (see §7).

---

## 5. Google ADK Sync Agent

### Package
```
google-adk>=0.5.0
```
Added to `backend/requirements.txt`.

### Location
```
backend/app/agents/openehr_agent.py
```

### Agent Definition

The agent is a **Google ADK Agent** backed by Gemini. It receives the full session context as its input prompt and has three tools wired to the EHRbase REST API.

```python
from google.adk.agents import Agent
from google.adk.tools import tool

openehr_agent = Agent(
    model="gemini-2.0-flash",
    name="openehr_sync_agent",
    description="Maps Minerva session data to openEHR and writes it to EHRbase.",
    instruction=OPENEHR_AGENT_SYSTEM_PROMPT,
    tools=[create_ehr, post_composition, mark_sync_failed],
)
```

### System Prompt (`OPENEHR_AGENT_SYSTEM_PROMPT`)

```
You are a clinical data mapping agent for the Minerva healthcare AI co-pilot.

Your job is to take a completed patient encounter session and write it into an openEHR
Electronic Health Record using EHRbase.

You will be given:
- The full conversation transcript (raw dictated clinical notes)
- The AI-generated SOAP summary, recommended actions, and Gemini reasoning
- A list of captured image URLs (GCS links)
- The clinician's name/email and session timestamps

You must:
1. Call create_ehr() to create a new EHR record. Extract the ehr_id from the response.
2. Decide how to map the clinical data to the two openEHR fields:
   - story (OBSERVATION.story): Write a clean, readable version of the conversation
     transcript. Remove filler words, false starts, and non-clinical chatter.
     Preserve all clinically relevant observations exactly as stated.
   - synopsis (EVALUATION.clinical_synopsis): Write the structured SOAP note.
     If image URLs are present and clinically relevant (e.g., wound photos, rash images),
     append them at the end under "Captured Images:". Omit test/accidental captures.
3. Call post_composition() with the ehr_id and the mapped fields.
4. If either call fails, call mark_sync_failed() with a brief reason.

Be concise, clinically precise, and do not hallucinate or add clinical detail
that was not present in the session data.
```

### Tools

#### `create_ehr() -> dict`
Calls `POST /ehr` on EHRbase with no body (PARTY_SELF default). Returns the full response JSON including `ehr_id.value`.

```python
@tool
def create_ehr() -> dict:
    """Creates a new EHR record in EHRbase. Returns ehr_id and full response."""
    r = httpx.post(f"{EHRBASE_URL}/ehr", headers={"Prefer": "return=representation"})
    r.raise_for_status()
    return r.json()
```

#### `post_composition(ehr_id: str, story: str, synopsis: str, start_time: str, end_time: str, composer_name: str) -> dict`
Builds the flat JSON payload and calls `POST /ehr/{ehr_id}/composition`. Returns the composition UID.

The agent passes:
- `story` — cleaned narrative text (agent decides the content)
- `synopsis` — structured SOAP note with optional image URLs (agent decides the content)
- timestamps and composer from session metadata

```python
@tool
def post_composition(
    ehr_id: str,
    story: str,
    synopsis: str,
    start_time: str,
    end_time: str,
    composer_name: str,
) -> dict:
    """
    Posts a clinical composition to EHRbase using the minerva_encounter template.
    story: cleaned conversation transcript.
    synopsis: SOAP note + optional image references.
    start_time / end_time: ISO 8601 strings.
    """
    payload = {
        "ctx/language": "en",
        "ctx/territory": "US",
        "ctx/composer_name": composer_name,
        "ctx/time": start_time,
        "ctx/id_namespace": "minerva",
        "ctx/id_scheme": "minerva",
        "ctx/health_care_facility|name": "Minerva Field Encounter",
        "minerva_encounter/story_history:0/story:0": story,
        "minerva_encounter/story_history:0/time": start_time,
        "minerva_encounter/story_history:0/language|code": "en",
        "minerva_encounter/story_history:0/language|terminology": "ISO_639-1",
        "minerva_encounter/story_history:0/encoding|code": "UTF-8",
        "minerva_encounter/story_history:0/encoding|terminology": "IANA_character-sets",
        "minerva_encounter/clinical_synopsis:0/synopsis": synopsis,
        "minerva_encounter/clinical_synopsis:0/time": end_time,
        "minerva_encounter/clinical_synopsis:0/language|code": "en",
        "minerva_encounter/clinical_synopsis:0/language|terminology": "ISO_639-1",
        "minerva_encounter/clinical_synopsis:0/encoding|code": "UTF-8",
        "minerva_encounter/clinical_synopsis:0/encoding|terminology": "IANA_character-sets",
    }
    r = httpx.post(
        f"{EHRBASE_URL}/ehr/{ehr_id}/composition",
        headers={
            "Content-Type": "application/openehr.wt.flat.schema+json",
            "Accept": "application/json",
            "openEHR-TEMPLATE_ID": EHRBASE_TEMPLATE_ID,
        },
        json=payload,
    )
    r.raise_for_status()
    return r.json()
```

#### `mark_sync_failed(reason: str) -> dict`
Called by the agent if it cannot complete the sync. Updates MongoDB and writes audit log.

```python
@tool
def mark_sync_failed(reason: str) -> dict:
    """Records that EHR sync could not be completed, with a reason."""
    # implementation updates MongoDB and writes audit log
    ...
```

---

## 6. Agent Invocation

### Input Prompt (constructed in `openehr_sync.py`)

The session data is serialised into a structured plain-text prompt and passed to the agent:

```
SESSION DATA FOR EHR SYNC
=========================
Session ID: {session_id}
Clinician: {user_email}
Start time: {created_at ISO8601}
End time:   {ended_at ISO8601}

CONVERSATION TRANSCRIPT
-----------------------
[user] <turn 1>
[assistant] <turn 2>
...

AI-GENERATED SOAP SUMMARY
--------------------------
{summary.soap_note}

RECOMMENDED ACTIONS
-------------------
{summary.recommended_actions joined as bullet list}

GEMINI REASONING
----------------
{summary.gemini_reasoning}

CAPTURED IMAGES (GCS URLs)
---------------------------
{attachment gcs_url list, one per line — empty if none}
```

### Trigger

```python
# backend/app/api/sessions.py — inside end_session handler
background_tasks.add_task(openehr_sync.run_agent_sync, session_id)
```

### `openehr_sync.py` — Orchestrator

```python
# backend/app/services/openehr_sync.py

async def run_agent_sync(session_id: str):
    """Load session, build prompt, run ADK agent, store result."""
    session = await db.sessions.find_one({"session_id": session_id})
    prompt = build_agent_prompt(session)

    try:
        result = await openehr_agent.run_async(prompt)
        # ehr_id and composition_uid extracted from tool call history
        ehr_id = extract_ehr_id(result)
        composition_uid = extract_composition_uid(result)
        await db.sessions.update_one(
            {"session_id": session_id},
            {"$set": {
                "ehr_id": ehr_id,
                "ehr_composition_id": composition_uid,
                "ehr_sync_status": "success",
                "ehr_synced_at": datetime.utcnow(),
                "ehr_agent_reasoning": result.text,   # agent's reasoning log
            }}
        )
        await write_audit(session_id, "EHR_SYNC_SUCCESS")
    except Exception as e:
        # single retry after 5s
        await asyncio.sleep(5)
        try:
            result = await openehr_agent.run_async(prompt)
            ...
        except Exception as e2:
            await db.sessions.update_one(
                {"session_id": session_id},
                {"$set": {"ehr_sync_status": "failed"}}
            )
            await write_audit(session_id, "EHR_SYNC_FAILED", detail=str(e2))
```

### Agent reasoning log

The agent's final reasoning text (`result.text`) is stored in the session document as `ehr_agent_reasoning`. This makes the agent's mapping decisions inspectable — useful for the demo and for debugging.

---

## 7. EHRbase Readiness Check at Backend Startup

```python
# backend/app/main.py lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_template_uploaded()   # waits up to 60s for EHRbase
    yield

# backend/app/services/openehr_sync.py
async def ensure_template_uploaded():
    for _ in range(12):
        try:
            r = httpx.get(f"{EHRBASE_URL}/definition/template/adl1.4", timeout=5)
            if r.status_code == 200:
                ids = [t["template_id"] for t in r.json()]
                if EHRBASE_TEMPLATE_ID not in ids:
                    _upload_template()
                return
        except Exception:
            pass
        await asyncio.sleep(5)
    logging.warning("EHRbase not reachable at startup — skipping template upload")
```

---

## 8. Manual Re-trigger Endpoint

```
POST /api/sessions/{session_id}/sync
Auth: Bearer <Google ID token>
```

Re-runs the ADK agent sync for a session where `ehr_sync_status` is `"failed"` or `"pending"`. Returns 202 Accepted immediately.

---

## 9. MongoDB Session Document — Added Fields

```json
{
  "ehr_id":               "string | null",
  "ehr_composition_id":   "string | null",
  "ehr_sync_status":      "pending | success | failed",
  "ehr_synced_at":        "ISODate | null",
  "ehr_agent_reasoning":  "string | null"
}
```

`ehr_agent_reasoning` stores the ADK agent's final explanation of how it mapped the fields — useful for demo transparency.

---

## 10. Audit Log Events

| Event | When |
|---|---|
| `EHR_SYNC_SUCCESS` | Agent completed both API calls successfully |
| `EHR_SYNC_FAILED` | Both attempts (initial + retry) failed |
| `EHR_SYNC_RETRY` | Manual re-trigger via `/sync` endpoint |

---

## 11. Backend Config

```python
# backend/app/config.py additions
EHRBASE_URL = "http://localhost:8083/ehrbase/rest/openehr/v1"
EHRBASE_TEMPLATE_ID = "minerva_encounter"
GEMINI_MODEL_EHR_AGENT = "gemini-2.0-flash"   # can be tuned separately from live API model
```

---

## 12. File Structure (delta from `initial_requirements.md`)

```
backend/
├── app/
│   ├── agents/
│   │   └── openehr_agent.py           # NEW — ADK agent + tool definitions
│   ├── services/
│   │   └── openehr_sync.py            # NEW — prompt builder + agent runner
│   ├── api/
│   │   └── sessions.py                # MODIFIED (+sync endpoint, +background task)
│   └── main.py                        # MODIFIED (+startup template check)
├── openehr/
│   └── templates/
│       └── minerva_encounter.opt      # NEW (generated via Archetype Designer)
├── scripts/
│   └── upload_template.sh             # NEW
├── docker-compose.openehr.yml         # NEW
└── requirements.txt                   # MODIFIED (+google-adk)
```

---

## 13. Development Quickstart

```bash
# 1. Start EHRbase
cd backend
docker compose -f docker-compose.openehr.yml up -d

# 2. Upload template (or backend startup does it automatically)
bash scripts/upload_template.sh

# 3. Start backend — ADK agent initialises on import
uvicorn app.main:app --reload

# 4. Run a session and end it
# The ADK agent fires in the background and maps fields via Gemini reasoning
# Check MongoDB session doc for: ehr_id, ehr_composition_id, ehr_agent_reasoning
```

---

*Document version: 3.0 — ADK agent replaces manual field mapping*
