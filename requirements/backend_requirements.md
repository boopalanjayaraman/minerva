# Minerva — Backend Implementation Requirements

> Synthesised from `initial_requirements.md` and `openehr_requirements.md`.
> This document is the single source of truth for the Python/FastAPI backend implementation.

---

## 1. Technology Stack

| Concern | Choice |
|---|---|
| Framework | FastAPI (Python 3.11) |
| ASGI server | Uvicorn |
| WebSockets | FastAPI native (`WebSocket`) |
| AI — Live session | `google-genai` SDK, Gemini Live API (`gemini-2.0-flash-live-001`) |
| AI — Summarisation | `google-genai` SDK, Gemini standard generate API (`gemini-2.0-flash`) |
| AI — EHR sync agent | `google-adk>=0.5.0`, Gemini (`gemini-2.0-flash`) |
| Database | MongoDB (Motor async driver) |
| File storage | Google Cloud Storage (`google-cloud-storage`) |
| Auth verification | `google-auth` library (Google ID token) |
| Messaging | Twilio Python SDK (WhatsApp) |
| EHR | EHRbase via HTTP (`httpx`) |
| Config | `pydantic-settings` (`.env` file) |
| Containerisation | Docker, `python:3.11-slim` base |

---

## 2. Project Structure

```
backend/
├── app/
│   ├── main.py                        # FastAPI app, lifespan, router registration
│   ├── config.py                      # Pydantic Settings — all env vars
│   ├── dependencies.py                # Auth dependencies (get_current_user, verify_api_key)
│   │
│   ├── api/
│   │   ├── auth.py                    # POST /api/auth/logout
│   │   ├── sessions.py                # Session CRUD + end + sync endpoints
│   │   ├── attachments.py             # Photo upload/list endpoints
│   │   ├── audit.py                   # GET /api/audit
│   │   └── websocket.py              # WS /ws/session/{session_id}
│   │
│   ├── services/
│   │   ├── gemini_live.py             # Gemini Live API session management
│   │   ├── summarizer.py              # End-of-session summarisation via Gemini
│   │   ├── session_manager.py         # In-memory active session state
│   │   ├── storage.py                 # GCS upload helper
│   │   ├── twilio_service.py          # WhatsApp send via Twilio
│   │   ├── audit_service.py           # Write audit log entries
│   │   └── openehr_sync.py            # EHR agent orchestrator (prompt builder + runner)
│   │
│   ├── agents/
│   │   └── openehr_agent.py           # Google ADK agent definition + tools
│   │
│   ├── models/
│   │   ├── session.py                 # Pydantic models for session, conversation, attachment
│   │   ├── user.py                    # Pydantic model for user
│   │   └── audit.py                   # Pydantic model for audit log entry
│   │
│   └── db/
│       └── mongo.py                   # Motor client, collection accessors
│
├── openehr/
│   └── templates/
│       └── minerva_encounter.opt      # OPT XML (generated via Archetype Designer)
│
├── scripts/
│   └── upload_template.sh             # One-shot EHRbase template upload
│
├── docker-compose.openehr.yml         # EHRbase + PostgreSQL
├── Dockerfile
├── requirements.txt
└── .env.example
```

---

## 3. Environment Configuration (`app/config.py`)

Use `pydantic-settings` with a `.env` file. All values must be present at startup or the app raises on boot.

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Google / Gemini
    GEMINI_API_KEY: str
    GOOGLE_CLIENT_ID: str                      # for ID token verification
    GEMINI_LIVE_MODEL: str = "gemini-2.0-flash-live-001"
    GEMINI_FLASH_MODEL: str = "gemini-2.0-flash"

    # MongoDB
    MONGODB_URI: str
    MONGODB_DB_NAME: str = "minerva"

    # Google Cloud Storage
    GCS_BUCKET_NAME: str

    # Twilio
    TWILIO_ACCOUNT_SID: str
    TWILIO_AUTH_TOKEN: str
    TWILIO_WHATSAPP_FROM: str                  # e.g. "whatsapp:+14155238886"

    # Hardware API keys (comma-separated list of bcrypt hashes)
    DEVICE_API_KEY_HASH: str                   # single key for hackathon

    # EHRbase
    EHRBASE_URL: str = "http://localhost:8083/ehrbase/rest/openehr/v1"
    EHRBASE_TEMPLATE_ID: str = "minerva_encounter"

    # CORS
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    class Config:
        env_file = ".env"

settings = Settings()
```

---

## 4. Application Startup (`app/main.py`)

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Connect to MongoDB
    await mongo.connect()

    # 2. Wait for EHRbase and upload OPT template if not present
    await openehr_sync.ensure_template_uploaded()

    yield

    # 3. Shutdown: close active Gemini Live sessions
    await session_manager.close_all()
    await mongo.disconnect()

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS.split(","), ...)

app.include_router(auth_router,        prefix="/api/auth")
app.include_router(sessions_router,    prefix="/api/sessions")
app.include_router(attachments_router, prefix="/api/sessions")
app.include_router(audit_router,       prefix="/api")
app.include_router(ws_router)          # /ws/session/{session_id}

@app.get("/health")
async def health():
    return {"status": "ok"}
```

---

## 5. Authentication & Security

### 5.1 Two Auth Mechanisms

| Client | Header | Verification |
|---|---|---|
| Browser / React frontend | `Authorization: Bearer <Google ID token>` | `google.oauth2.id_token.verify_oauth2_token()` |
| Pi Zero hardware | `X-API-Key: <raw key>` | `bcrypt.checkpw(raw_key, stored_hash)` from MongoDB `api_keys` collection |

### 5.2 FastAPI Dependencies (`app/dependencies.py`)

```python
async def get_current_user(authorization: str = Header(...)) -> dict:
    """Verifies Google ID token. Returns decoded token payload (sub, email, name, picture)."""
    token = authorization.removeprefix("Bearer ")
    payload = id_token.verify_oauth2_token(token, requests.Request(), settings.GOOGLE_CLIENT_ID)
    return payload   # keys: sub, email, name, picture

async def verify_api_key(x_api_key: str = Header(...)) -> str:
    """Verifies hardware device API key against stored bcrypt hash."""
    doc = await db.api_keys.find_one({"active": True})
    if not doc or not bcrypt.checkpw(x_api_key.encode(), doc["key_hash"].encode()):
        raise HTTPException(status_code=403)
    return x_api_key

async def get_auth(
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None),
) -> dict:
    """Accepts either mechanism. Used by WebSocket and shared endpoints."""
    if authorization:
        return await get_current_user(authorization)
    if x_api_key:
        await verify_api_key(x_api_key)
        return {"sub": "hardware", "email": "device@minerva.local"}
    raise HTTPException(status_code=401)
```

### 5.3 Endpoint Access Matrix

| Endpoint | Google Token | API Key |
|---|---|---|
| `WS /ws/session/{id}` | Yes | Yes |
| `POST /api/sessions/start` | Yes | Yes |
| `POST /api/sessions/{id}/end` | Yes | Yes |
| `POST /api/sessions/{id}/attachments` | Yes | Yes |
| `GET /api/sessions` | Yes | No |
| `GET /api/sessions/{id}` | Yes | No |
| `GET /api/audit` | Yes | No |
| `POST /api/auth/logout` | Yes | No |
| `GET /health` | No auth | No auth |

---

## 6. MongoDB Schema

### Connection (`app/db/mongo.py`)

```python
from motor.motor_asyncio import AsyncIOMotorClient

client: AsyncIOMotorClient = None

async def connect():
    global client
    client = AsyncIOMotorClient(settings.MONGODB_URI)

def get_db():
    return client[settings.MONGODB_DB_NAME]
```

Collection accessors: `get_db().sessions`, `get_db().users`, `get_db().audit_logs`, `get_db().contacts`, `get_db().api_keys`.

---

### Collection: `sessions`

```json
{
  "_id": "ObjectId",
  "session_id": "uuid4 string",
  "user_id": "string (Google sub)",
  "user_email": "string",
  "status": "active | completed",
  "title": "string | null",
  "created_at": "ISODate",
  "ended_at": "ISODate | null",
  "conversation": [
    {
      "role": "user | assistant",
      "content": "string",
      "timestamp": "ISODate",
      "type": "transcript | gemini_response | tool_call | tool_result"
    }
  ],
  "attachments": [
    {
      "attachment_id": "uuid4 string",
      "gcs_url": "string",
      "captured_at": "ISODate",
      "source": "hardware | web"
    }
  ],
  "summary": {
    "soap_note": "string",
    "recommended_actions": ["string"],
    "gemini_reasoning": "string",
    "generated_at": "ISODate"
  },
  "ehr_id": "string | null",
  "ehr_composition_id": "string | null",
  "ehr_sync_status": "pending | success | failed",
  "ehr_synced_at": "ISODate | null",
  "ehr_agent_reasoning": "string | null"
}
```

**Indexes:**
- `session_id` — unique
- `user_id` — for dashboard listing
- `status` — for filtering active sessions
- `ehr_sync_status` — for sync retries

---

### Collection: `users`

```json
{
  "_id": "ObjectId",
  "google_uid": "string",
  "email": "string",
  "name": "string",
  "picture_url": "string",
  "first_login": "ISODate",
  "last_login": "ISODate"
}
```

**Index:** `google_uid` — unique. Upserted on every successful login.

---

### Collection: `audit_logs`

```json
{
  "_id": "ObjectId",
  "timestamp": "ISODate",
  "user_id": "string",
  "user_email": "string",
  "event_type": "string",
  "details": {
    "session_id": "string | null",
    "ip_address": "string",
    "user_agent": "string",
    "extra": {}
  }
}
```

**Event types:**
`LOGIN` | `LOGOUT` | `START_SESSION` | `END_SESSION` | `VIEW_SESSION` | `VIEW_DASHBOARD` | `CAPTURE_PHOTO` | `VIEW_AUDIT` | `EHR_SYNC_SUCCESS` | `EHR_SYNC_FAILED` | `EHR_SYNC_RETRY`

**Index:** `timestamp` descending, `user_id`.

---

### Collection: `contacts`

```json
{
  "_id": "ObjectId",
  "name": "string",
  "whatsapp_number": "string (E.164 format, e.g. +14155551234)",
  "role": "string",
  "notes": "string"
}
```

**Indexes:**
- Text index on `name` — for full-text search
- Regular index on `name` — for regex lookup
- Regular index on `role` — for role-based lookup (e.g. "chief doctor")

**Contacts are configured via a JSON file — no admin UI needed for the hackathon.**
See §6a below.

---

### §6a. Contacts Configuration (`backend/contacts.json`)

Contacts are defined in a static JSON file committed to the repo (with placeholder numbers
replaced by real ones in `.env` or at deploy time). This is loaded into MongoDB at backend
startup if the `contacts` collection is empty.

**`backend/contacts.json`:**
```json
[
  {
    "name": "Dr. Graham",
    "whatsapp_number": "+14155551001",
    "role": "Cardiologist",
    "notes": "On-call Mon–Fri. Senior consultant for cardiac emergencies."
  },
  {
    "name": "Nurse Patel",
    "whatsapp_number": "+14155551002",
    "role": "Emergency Nurse",
    "notes": "ICU team lead. First point of contact for ward escalations."
  },
  {
    "name": "Dr. Chen",
    "whatsapp_number": "+14155551003",
    "role": "Chief Radiologist",
    "notes": "Available for urgent imaging review."
  },
  {
    "name": "Dr. Okonkwo",
    "whatsapp_number": "+14155551004",
    "role": "Chief Medical Officer",
    "notes": "On-call weekends. Escalate major incidents."
  },
  {
    "name": "Nurse Rivera",
    "whatsapp_number": "+14155551005",
    "role": "Head Nurse",
    "notes": "Manages general ward staffing and triage coordination."
  }
]
```

**Why a JSON file is enough for hackathon:**
- Simple to edit — just update the file and restart the backend
- No admin UI, no database migration scripts needed
- The `notes` field is included so Gemini gets richer context when multiple contacts match
  (e.g. two doctors — notes help Gemini reason which is more appropriate for the situation)
- Phone numbers can be real Twilio sandbox numbers or real numbers for demo

**Startup seed logic (`app/main.py` lifespan):**
```python
async def seed_contacts_if_empty():
    count = await mongo.contacts().count_documents({})
    if count == 0:
        path = Path(__file__).parent.parent / "contacts.json"
        with open(path) as f:
            contacts = json.load(f)
        await mongo.contacts().insert_many(contacts)
        logging.info(f"Seeded {len(contacts)} contacts from contacts.json")
```

Called in the lifespan startup hook alongside `ensure_template_uploaded()`.

**To update contacts during development:** edit `contacts.json`, then either:
- Restart the backend (seed only runs when collection is empty), OR
- Run: `db.contacts.drop()` in MongoDB shell, then restart

---

### Collection: `api_keys`

```json
{
  "_id": "ObjectId",
  "key_hash": "string (bcrypt hash of raw key)",
  "label": "string (e.g. pi-zero-device-1)",
  "created_at": "ISODate",
  "active": "boolean"
}
```

---

## 7. REST API Endpoints

### 7.1 Auth — `POST /api/auth/logout`

**Auth:** Google ID token required.

**Behavior:**
1. Write audit log: `LOGOUT`.
2. Return `{"status": "logged_out"}`.

Note: actual token invalidation is handled client-side. Backend is stateless for tokens.

On first authenticated call per user (any endpoint), upsert the `users` collection and write `LOGIN` audit event. This can be done in the `get_current_user` dependency using `update_one` with `upsert=True`.

---

### 7.2 Sessions — `app/api/sessions.py`

#### `POST /api/sessions/start`

**Auth:** Google token OR API key.

**Request:** No body required. Source (`hardware` / `web`) inferred from auth type.

**Behavior:**
1. Generate `session_id` (UUID4).
2. Insert session document into MongoDB with `status: "active"`, `ehr_sync_status: "pending"`.
3. Write audit log: `START_SESSION`.
4. Return:

```json
{
  "session_id": "uuid",
  "created_at": "ISO8601"
}
```

---

#### `POST /api/sessions/{session_id}/end`

**Auth:** Google token OR API key.

**Behavior (synchronous steps — all must complete before response):**
1. Verify session exists and belongs to the requesting user (or is hardware).
2. Call `session_manager.close_gemini_stream(session_id)` — close Gemini Live connection.
3. Load full session from MongoDB (conversation + attachments).
4. Call `summarizer.summarise(session)` — Gemini standard generate API call:
   - Input: full conversation transcript + image GCS URLs passed as inline data or URLs.
   - Output: `title`, `soap_note`, `recommended_actions`, `gemini_reasoning`.
5. Update session document: `status: "completed"`, `ended_at`, `title`, `summary`.
6. Write audit log: `END_SESSION`.
7. **Fire background task:** `background_tasks.add_task(openehr_sync.run_agent_sync, session_id)`.
8. Return the completed session document.

**Response shape:**

```json
{
  "session_id": "uuid",
  "title": "string",
  "status": "completed",
  "created_at": "ISO8601",
  "ended_at": "ISO8601",
  "conversation": [...],
  "attachments": [...],
  "summary": {
    "soap_note": "string",
    "recommended_actions": ["string"],
    "gemini_reasoning": "string",
    "generated_at": "ISO8601"
  }
}
```

---

#### `GET /api/sessions`

**Auth:** Google token only.

**Query params:** `status` (optional: `active` | `completed`), `limit` (default 50), `skip` (default 0).

**Behavior:** Return sessions for `user_id` matching the token, sorted by `created_at` descending.

**Response:** Array of session summary objects (exclude `conversation` array for list view — return only `session_id`, `title`, `status`, `created_at`, `ended_at`, `ehr_sync_status`).

---

#### `GET /api/sessions/{session_id}`

**Auth:** Google token only.

**Behavior:**
1. Fetch full session document.
2. Verify `user_id` matches requesting user.
3. Write audit log: `VIEW_SESSION`.
4. Return full session document.

---

#### `DELETE /api/sessions/{session_id}`

**Auth:** Google token only.

**Behavior:** Soft delete — set `status: "deleted"`. Do not remove from MongoDB.

---

#### `POST /api/sessions/{session_id}/sync`

**Auth:** Google token only.

**Behavior:** Re-trigger the OpenEHR ADK agent sync for sessions with `ehr_sync_status: "failed"` or `"pending"`. Returns 202 immediately. Fires `background_tasks.add_task(openehr_sync.run_agent_sync, session_id)`. Writes audit log: `EHR_SYNC_RETRY`.

---

### 7.3 Attachments — `app/api/attachments.py`

#### `POST /api/sessions/{session_id}/attach`

**Auth:** Google token OR API key.

**Request:** `multipart/form-data` with field `file` (JPEG image) and optional field `source` (`hardware` | `web`, default `web`).

**Behavior:**
1. Validate file is JPEG, max 10MB.
2. Generate `attachment_id` (UUID4).
3. Upload to GCS: `sessions/{session_id}/{attachment_id}.jpg`.
4. Append attachment metadata to session document (`$push` into `attachments` array).
5. Write audit log: `CAPTURE_PHOTO`.
6. Return:

```json
{
  "attachment_id": "uuid",
  "gcs_url": "string",
  "captured_at": "ISO8601"
}
```

---

#### `GET /api/sessions/{session_id}/attachments`

**Auth:** Google token only.

**Behavior:** Return the `attachments` array from the session document.

---

### 7.4 Audit — `app/api/audit.py`

#### `GET /api/audit`

**Auth:** Google token only.

**Query params:** `limit` (default 100, max 500), `skip` (default 0), `event_type` (optional filter), `from_date` / `to_date` (ISO8601, optional).

**Behavior:** Return audit log entries for the requesting user, sorted by `timestamp` descending. Write audit log: `VIEW_AUDIT`.

**Response:**

```json
{
  "total": 123,
  "items": [
    {
      "timestamp": "ISO8601",
      "user_email": "string",
      "event_type": "string",
      "details": { ... }
    }
  ]
}
```

---

## 8. WebSocket Endpoint — `app/api/websocket.py`

```
WS /ws/session/{session_id}
```

**Auth:** Accepts `Authorization: Bearer <token>` OR `X-API-Key: <key>` as query params or headers.
For WebSocket, pass as query params: `?token=<id_token>` or `?api_key=<key>` since browser WebSocket API cannot set custom headers.

### Connection lifecycle

```
Client connects
    │
    ├─ Verify auth (token or API key)
    ├─ Verify session_id exists and is active
    ├─ Register connection in session_manager
    ├─ Open Gemini Live stream (if not already open for this session_id)
    │
    │   [Bidirectional data flow]
    │
    ├─ Client sends: binary audio frames (PCM 16kHz, 16-bit, mono, little-endian)
    │       → Forward to Gemini Live API input stream
    │
    ├─ Gemini Live API sends back:
    │   ├─ Audio bytes → forward as binary to client WebSocket
    │   ├─ Text transcript → append to session.conversation as {role: "user", type: "transcript"}
    │   └─ Gemini text response → append as {role: "assistant", type: "gemini_response"}
    │
    └─ Client disconnects → mark Gemini stream as paused (session stays open)
```

### Audio format

- Inbound from client: PCM 16kHz, 16-bit, mono, little-endian binary frames
- Gemini Live API input format: same (pass-through)
- Outbound to client (Gemini response audio): as received from Gemini — binary frames, same format

### In-memory session state (`app/services/session_manager.py`)

Track per `session_id`:
```python
{
  "session_id": str,
  "websocket": WebSocket,
  "gemini_session": GeminiLiveSession,   # active Gemini Live connection
  "status": "streaming | paused"
}
```

Use an `asyncio.Lock` per session to prevent concurrent writes to the Gemini stream.

---

## 9. Gemini Live API Integration (`app/services/gemini_live.py`)

### SDK

```python
from google import genai
from google.genai import types

client = genai.Client(api_key=settings.GEMINI_API_KEY)
```

### Session start

```python
async def open_live_session(session_id: str) -> GeminiLiveSession:
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO", "TEXT"],
        system_instruction=MINERVA_SYSTEM_PROMPT,
        tools=[gemini_live_tools],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Aoede")
            )
        ),
    )
    session = await client.aio.live.connect(
        model=settings.GEMINI_LIVE_MODEL,
        config=config,
    )
    return session
```

### System prompt

```
You are Minerva, a medical AI co-pilot assisting a healthcare frontline worker during
patient examination in the field or emergency room.

Listen carefully to all spoken observations, symptoms, and clinical notes.
Transcribe everything accurately.

Respond ONLY when directly addressed with phrases such as:
  "Gemini, any comments?"
  "Gemini, any thoughts?"
  "Gemini, what do you think?"

When responding:
- Be concise, clinically precise, and actionable.
- Draw on the observations made so far in this session.
- If images have been captured, acknowledge that visuals are part of your analysis.
- Do not speculate beyond what has been observed.

You have access to two tools: lookup_contact and send_whatsapp_message.

When asked to send a message to someone:
1. Always call lookup_contact() first with the name, role, or description the clinician used.
2. If one clear match is returned, proceed to send.
3. If multiple matches are returned, use clinical context from this session to pick the most
   relevant one (e.g. if the session involves cardiology, prefer the cardiologist).
4. If no contacts match, tell the clinician verbally and do not send anything.
5. Then call send_whatsapp_message() with the resolved phone number and a concise message
   summarising the clinical situation.
Never fabricate phone numbers. Only send to numbers returned by lookup_contact.
```

### Tool declarations (Gemini function calling)

Both tools are declared in a single `types.Tool` object registered at session start.

```python
gemini_live_tools = types.Tool(
    function_declarations=[

        types.FunctionDeclaration(
            name="lookup_contact",
            description=(
                "Search the contacts directory by name, role, or description. "
                "Returns a list of matching contacts with their names, roles, and phone numbers. "
                "Always call this before send_whatsapp_message to resolve who to contact."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(
                        type=types.Type.STRING,
                        description=(
                            "Name, role, or description of the person to find. "
                            "Examples: 'chief doctor', 'Dr. Graham', 'on-call cardiologist', 'nurse in ICU'"
                        ),
                    ),
                },
                required=["query"],
            ),
        ),

        types.FunctionDeclaration(
            name="send_whatsapp_message",
            description=(
                "Send a WhatsApp message to a specific phone number. "
                "Only call this after lookup_contact has returned the correct phone number."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "phone_number": types.Schema(
                        type=types.Type.STRING,
                        description="E.164 phone number returned by lookup_contact (e.g. '+14155551234')",
                    ),
                    "recipient_name": types.Schema(
                        type=types.Type.STRING,
                        description="Display name of the recipient — used for verbal confirmation only.",
                    ),
                    "message": types.Schema(
                        type=types.Type.STRING,
                        description="Full message text to send. Be concise and clinically precise.",
                    ),
                },
                required=["phone_number", "recipient_name", "message"],
            ),
        ),

    ]
)
```

### Receiving Gemini output in the WebSocket loop

```python
async for response in gemini_session.receive():
    if response.data:                            # audio bytes
        await websocket.send_bytes(response.data)

    if response.text:                            # transcript or response text
        role = "user" if response.server_content.turn_complete is False else "assistant"
        await append_conversation_turn(session_id, role, response.text, "transcript")

    if response.tool_call:                       # function call issued by Gemini
        result = await handle_tool_call(response.tool_call, session_id)
        await gemini_session.send(types.LiveClientToolResponse(
            function_responses=[result]
        ))
```

### Tool call handler

Gemini may call tools in sequence within the same stream (e.g. `lookup_contact` followed by
`send_whatsapp_message`). Each call arrives as a separate `response.tool_call` event and is
handled independently.

```python
async def handle_tool_call(tool_call, session_id: str) -> types.FunctionResponse:
    fn = tool_call.function_calls[0]

    await append_conversation_turn(session_id, "assistant", str(fn.args), "tool_call")

    if fn.name == "lookup_contact":
        result = await twilio_service.lookup_contact(fn.args["query"])

    elif fn.name == "send_whatsapp_message":
        result = await twilio_service.send_whatsapp_message(
            phone_number=fn.args["phone_number"],
            recipient_name=fn.args["recipient_name"],
            message=fn.args["message"],
        )

    else:
        result = {"error": f"Unknown tool: {fn.name}"}

    await append_conversation_turn(session_id, "assistant", str(result), "tool_result")
    return types.FunctionResponse(name=fn.name, response=result)
```

---

## 10. Summariser (`app/services/summarizer.py`)

Called synchronously from `POST /api/sessions/{id}/end`.

### Input construction

Collect from session document:
- All `conversation` turns (join as `"[role] content\n"`)
- All `attachment.gcs_url` values

### Gemini call

```python
async def summarise(session: dict) -> dict:
    transcript = build_transcript(session["conversation"])
    image_parts = [build_image_part(a["gcs_url"]) for a in session.get("attachments", [])]

    prompt = f"""
You are a clinical documentation assistant.

Based on the following clinical encounter transcript and any captured images,
generate a structured summary.

TRANSCRIPT:
{transcript}

Respond in this exact JSON structure:
{{
  "title": "<concise encounter title, max 10 words>",
  "soap_note": "<full SOAP note: Subjective, Objective, Assessment, Plan>",
  "recommended_actions": ["<action 1>", "<action 2>", ...],
  "gemini_reasoning": "<your clinical reasoning and observations>"
}}
"""

    parts = [types.Part(text=prompt)] + image_parts
    response = await client.aio.models.generate_content(
        model=settings.GEMINI_FLASH_MODEL,
        contents=[types.Content(parts=parts)],
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(response.text)
```

---

## 11. GCS Storage (`app/services/storage.py`)

```python
from google.cloud import storage as gcs

async def upload_photo(session_id: str, attachment_id: str, file_bytes: bytes) -> str:
    """Upload JPEG to GCS. Returns public GCS URL."""
    client = gcs.Client()
    bucket = client.bucket(settings.GCS_BUCKET_NAME)
    blob = bucket.blob(f"sessions/{session_id}/{attachment_id}.jpg")
    blob.upload_from_string(file_bytes, content_type="image/jpeg")
    return blob.public_url    # or generate a signed URL for private buckets
```

---

## 12. Twilio WhatsApp (`app/services/twilio_service.py`)

Two functions — one per Gemini tool. Gemini calls them in sequence.

```python
from twilio.rest import Client as TwilioClient
from app.db import mongo

async def lookup_contact(query: str) -> dict:
    """
    Tool: lookup_contact
    Searches contacts by name, role, or notes using a case-insensitive regex.
    Returns up to 5 matches so Gemini can reason about the best one.
    """
    cursor = mongo.contacts().find({
        "$or": [
            {"name":  {"$regex": query, "$options": "i"}},
            {"role":  {"$regex": query, "$options": "i"}},
            {"notes": {"$regex": query, "$options": "i"}},
        ]
    }).limit(5)

    contacts = await cursor.to_list(length=5)

    if not contacts:
        return {"found": False, "matches": [], "message": f"No contacts found matching '{query}'"}

    return {
        "found": True,
        "matches": [
            {
                "name":   c["name"],
                "role":   c["role"],
                "phone_number": c["whatsapp_number"],   # E.164
                "notes":  c.get("notes", ""),
            }
            for c in contacts
        ],
    }


async def send_whatsapp_message(phone_number: str, recipient_name: str, message: str) -> dict:
    """
    Tool: send_whatsapp_message
    Sends a WhatsApp message via Twilio to a specific E.164 phone number.
    phone_number must have been returned by lookup_contact — never fabricated.
    """
    client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    try:
        msg = client.messages.create(
            from_=settings.TWILIO_WHATSAPP_FROM,
            to=f"whatsapp:{phone_number}",
            body=message,
        )
        return {"success": True, "recipient": recipient_name, "message_sid": msg.sid}
    except Exception as e:
        return {"success": False, "error": str(e)}
```

---

## 13. OpenEHR ADK Sync Agent

### 13.1 Agent Definition (`app/agents/openehr_agent.py`)

```python
from google.adk.agents import Agent
from google.adk.tools import tool
import httpx

EHRBASE_URL = settings.EHRBASE_URL
EHRBASE_TEMPLATE_ID = settings.EHRBASE_TEMPLATE_ID

@tool
def create_ehr() -> dict:
    """Creates a new EHR record in EHRbase. Returns the full response including ehr_id."""
    r = httpx.post(f"{EHRBASE_URL}/ehr", headers={"Prefer": "return=representation"}, timeout=10)
    r.raise_for_status()
    return r.json()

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
    story: cleaned conversation transcript (clinically relevant turns only).
    synopsis: structured SOAP note, optionally with image URLs appended.
    start_time / end_time: ISO 8601 strings.
    Returns the composition UID on success.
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
        timeout=10,
    )
    r.raise_for_status()
    return r.json()

@tool
def mark_sync_failed(reason: str) -> dict:
    """Call this if EHR sync cannot be completed. Provide a brief reason."""
    return {"failed": True, "reason": reason}

openehr_agent = Agent(
    model=settings.GEMINI_FLASH_MODEL,
    name="openehr_sync_agent",
    description="Maps Minerva session data to openEHR and writes it to EHRbase.",
    instruction=OPENEHR_AGENT_SYSTEM_PROMPT,
    tools=[create_ehr, post_composition, mark_sync_failed],
)
```

### 13.2 Agent System Prompt

```
You are a clinical data mapping agent for the Minerva healthcare AI co-pilot.

Your job is to take a completed patient encounter session and write it into an openEHR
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
     - Remove filler words, false starts, wake-word commands ("start session", "end session"),
       and non-clinical conversation.
     - Preserve all clinical observations, symptoms, and measurements verbatim.
     - Format as a readable clinical narrative, not a raw transcript.
   - synopsis: The structured SOAP note formatted clearly under S/O/A/P headings.
     - Append recommended actions as a bulleted list after the SOAP note.
     - If image URLs are present and clinically relevant (e.g., wound photos, rash),
       append them at the end under a "Captured Images:" heading.
     - Omit image URLs if the session had no attachments or images appear to be test captures.
3. Call post_composition() with the ehr_id, story, synopsis, and session timestamps.
4. If any call fails, call mark_sync_failed() with a brief reason explaining what went wrong.

Important:
- Do not add clinical information not present in the session data.
- Do not speculate or diagnose beyond what the clinician stated.
- Be clinically precise and concise.
```

### 13.3 Orchestrator (`app/services/openehr_sync.py`)

```python
async def run_agent_sync(session_id: str):
    session = await db.sessions.find_one({"session_id": session_id})
    prompt = build_agent_prompt(session)

    try:
        result = await openehr_agent.run_async(prompt)
        ehr_id = extract_ehr_id_from_result(result)
        composition_uid = extract_composition_uid_from_result(result)

        await db.sessions.update_one({"session_id": session_id}, {"$set": {
            "ehr_id": ehr_id,
            "ehr_composition_id": composition_uid,
            "ehr_sync_status": "success",
            "ehr_synced_at": datetime.utcnow(),
            "ehr_agent_reasoning": result.text,
        }})
        await audit_service.write(session["user_id"], session["user_email"],
                                  "EHR_SYNC_SUCCESS", {"session_id": session_id})
    except Exception as e:
        await asyncio.sleep(5)          # single retry
        try:
            result = await openehr_agent.run_async(prompt)
            # update success...
        except Exception as e2:
            await db.sessions.update_one({"session_id": session_id},
                                         {"$set": {"ehr_sync_status": "failed"}})
            await audit_service.write(session["user_id"], session["user_email"],
                                      "EHR_SYNC_FAILED", {"session_id": session_id,
                                                           "error": str(e2)})


def build_agent_prompt(session: dict) -> str:
    transcript = "\n".join(
        f"[{t['role']}] {t['content']}" for t in session.get("conversation", [])
    )
    summary = session.get("summary", {})
    actions = "\n".join(f"- {a}" for a in summary.get("recommended_actions", []))
    images = "\n".join(a["gcs_url"] for a in session.get("attachments", []))

    return f"""SESSION DATA FOR EHR SYNC
=========================
Session ID: {session['session_id']}
Clinician: {session['user_email']}
Start time: {session['created_at'].isoformat()}
End time:   {session['ended_at'].isoformat()}

CONVERSATION TRANSCRIPT
-----------------------
{transcript}

AI-GENERATED SOAP SUMMARY
--------------------------
{summary.get('soap_note', 'Not available')}

RECOMMENDED ACTIONS
-------------------
{actions or 'None'}

GEMINI REASONING
----------------
{summary.get('gemini_reasoning', 'Not available')}

CAPTURED IMAGES (GCS URLs)
---------------------------
{images or 'None'}
"""


async def ensure_template_uploaded():
    """Called at startup. Waits up to 60s for EHRbase, then uploads OPT if absent."""
    for _ in range(12):
        try:
            r = httpx.get(f"{EHRBASE_URL}/definition/template/adl1.4", timeout=5)
            if r.status_code == 200:
                existing_ids = [t["template_id"] for t in r.json()]
                if EHRBASE_TEMPLATE_ID not in existing_ids:
                    _upload_opt_file()
                    logging.info("OPT template uploaded to EHRbase.")
                else:
                    logging.info("OPT template already present in EHRbase.")
                return
        except Exception:
            pass
        await asyncio.sleep(5)
    logging.warning("EHRbase not reachable at startup — OPT template not uploaded.")


def _upload_opt_file():
    opt_path = Path(__file__).parent.parent.parent / "openehr/templates/minerva_encounter.opt"
    with open(opt_path, "rb") as f:
        r = httpx.post(
            f"{EHRBASE_URL}/definition/template/adl1.4",
            headers={"Content-Type": "application/xml"},
            content=f.read(),
            timeout=15,
        )
        r.raise_for_status()
```

---

## 14. Audit Service (`app/services/audit_service.py`)

```python
async def write(
    user_id: str,
    user_email: str,
    event_type: str,
    details: dict = None,
    request: Request = None,
):
    entry = {
        "timestamp": datetime.utcnow(),
        "user_id": user_id,
        "user_email": user_email,
        "event_type": event_type,
        "details": {
            "session_id": (details or {}).get("session_id"),
            "ip_address": request.client.host if request else None,
            "user_agent": request.headers.get("user-agent") if request else None,
            "extra": {k: v for k, v in (details or {}).items() if k != "session_id"},
        }
    }
    await db.audit_logs.insert_one(entry)
```

---

## 15. Pydantic Models (`app/models/`)

### `session.py`

```python
class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime
    type: Literal["transcript", "gemini_response", "tool_call", "tool_result"]

class Attachment(BaseModel):
    attachment_id: str
    gcs_url: str
    captured_at: datetime
    source: Literal["hardware", "web"]

class SessionSummary(BaseModel):
    soap_note: str
    recommended_actions: list[str]
    gemini_reasoning: str
    generated_at: datetime

class Session(BaseModel):
    session_id: str
    user_id: str
    user_email: str
    status: Literal["active", "completed", "deleted"]
    title: Optional[str] = None
    created_at: datetime
    ended_at: Optional[datetime] = None
    conversation: list[ConversationTurn] = []
    attachments: list[Attachment] = []
    summary: Optional[SessionSummary] = None
    ehr_id: Optional[str] = None
    ehr_composition_id: Optional[str] = None
    ehr_sync_status: Literal["pending", "success", "failed"] = "pending"
    ehr_synced_at: Optional[datetime] = None
    ehr_agent_reasoning: Optional[str] = None
```

---

## 16. `requirements.txt`

```
fastapi>=0.110.0
uvicorn[standard]>=0.29.0
motor>=3.3.0                    # async MongoDB driver
pydantic-settings>=2.0.0
google-genai>=0.8.0             # Gemini SDK (Live API + standard generate)
google-adk>=0.5.0               # ADK for openEHR agent
google-auth>=2.28.0             # Google ID token verification
google-cloud-storage>=2.16.0    # GCS photo upload
twilio>=8.0.0                   # WhatsApp messaging
httpx>=0.27.0                   # Sync HTTP for EHRbase calls
bcrypt>=4.0.0                   # API key hashing
python-multipart>=0.0.9         # multipart/form-data for file uploads
```

---

## 17. Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
```

---

## 18. Error Handling Conventions

| Situation | HTTP Status | Behaviour |
|---|---|---|
| Invalid / expired Google ID token | 401 | `{"detail": "Invalid or expired token"}` |
| Invalid API key | 403 | `{"detail": "Forbidden"}` |
| Session not found | 404 | `{"detail": "Session not found"}` |
| Session belongs to different user | 403 | `{"detail": "Forbidden"}` |
| Gemini API error during session | 502 | Log error, return `{"detail": "AI service error"}` |
| GCS upload failure | 502 | Log error, return `{"detail": "Storage error"}` |
| EHR sync failure | — | Background task only; updates MongoDB; never blocks HTTP response |
| Attachment > 10MB | 413 | `{"detail": "File too large"}` |
| Non-JPEG attachment | 415 | `{"detail": "Only JPEG images are accepted"}` |

---

## 19. Non-Functional Requirements

- **Audio latency:** Target < 2s round-trip (mic → Gemini → speaker). Gemini Live streaming, not polling.
- **No raw audio persistence:** Audio bytes are never written to disk or database. Only text transcripts stored.
- **Stateless HTTP layer:** All session state is in MongoDB and `session_manager` in-process dict. Cloud Run scales horizontally — session affinity must be enabled if using multiple instances (hackathon: single instance is fine).
- **CORS:** Restrict to frontend origin(s). Never use `*` in production.
- **Secrets:** All credentials via environment variables. Never hardcoded.

---

## 20. Local Development Quickstart

```bash
# 1. Install dependencies
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Copy and fill env
cp .env.example .env

# 3. Start EHRbase (PostgreSQL + EHRbase)
docker compose -f docker-compose.openehr.yml up -d

# 4. Start backend (template auto-uploaded on first boot once EHRbase is ready)
uvicorn app.main:app --reload --port 8000

# 5. Health check
curl http://localhost:8000/health
```

---

*Document version: 1.0 — Backend implementation spec for Minerva*
