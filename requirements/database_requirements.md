# Minerva — Database Requirements

> MongoDB is the sole operational database for Minerva.
> This document covers collection design, schemas, indexes, query patterns, seed data, and setup.

---

## 1. Database Overview

| Property | Value |
|---|---|
| Database | MongoDB |
| Driver | Motor (async, for FastAPI) |
| Database name | `minerva` |
| Local dev | MongoDB running via Docker |
| Production | MongoDB Atlas (GCP-hosted cluster, M10 or higher for hackathon demo) |
| Auth | Username/password (SCRAM-SHA-256) |

---

## 2. Docker Setup (Local Dev)

Add to the root `docker-compose.yml` or `backend/docker-compose.yml`:

```yaml
services:
  mongodb:
    image: mongo:7.0
    container_name: minerva_mongo
    restart: unless-stopped
    environment:
      MONGO_INITDB_ROOT_USERNAME: minerva
      MONGO_INITDB_ROOT_PASSWORD: minerva_secret
      MONGO_INITDB_DATABASE: minerva
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db
      - ./scripts/mongo_seed.js:/docker-entrypoint-initdb.d/seed.js:ro
    healthcheck:
      test: ["CMD", "mongosh", "--eval", "db.adminCommand('ping')"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  mongo_data:
```

**Connection URI (local):**
```
MONGODB_URI=mongodb://minerva:minerva_secret@localhost:27017/minerva?authSource=admin
```

**Connection URI (Atlas):**
```
MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/minerva?retryWrites=true&w=majority
```

---

## 3. Collections Summary

| Collection | Purpose | Approx. docs (hackathon demo) |
|---|---|---|
| `sessions` | Clinical encounter sessions — core data store | 10s–100s |
| `users` | Authenticated user profiles | 1–10 |
| `audit_logs` | All user activity events for compliance trail | 100s–1000s |
| `contacts` | WhatsApp contact directory for Gemini tool calls | 5–20 (seeded) |
| `api_keys` | Hardware device API keys (bcrypt hashed) | 1–5 (seeded) |

---

## 4. Collection: `sessions`

The central collection. One document per clinical encounter session.

### Schema

```json
{
  "_id": "ObjectId",
  "session_id": "string (UUID4, e.g. '7d44b88c-4199-4bad-97dc-d78268e01398')",
  "user_id": "string (Google OAuth sub claim, e.g. '108271234567890')",
  "user_email": "string (e.g. 'dr.smith@hospital.org')",
  "status": "string enum: 'active' | 'completed' | 'deleted'",
  "title": "string | null  — AI-generated, set when session ends",
  "created_at": "ISODate",
  "ended_at": "ISODate | null",

  "conversation": [
    {
      "role": "string enum: 'user' | 'assistant'",
      "content": "string — transcript text or Gemini response text",
      "timestamp": "ISODate",
      "type": "string enum: 'transcript' | 'gemini_response' | 'tool_call' | 'tool_result'"
    }
  ],

  "attachments": [
    {
      "attachment_id": "string (UUID4)",
      "gcs_url": "string — full GCS URL, e.g. 'https://storage.googleapis.com/bucket/sessions/.../uuid.jpg'",
      "captured_at": "ISODate",
      "source": "string enum: 'hardware' | 'web'"
    }
  ],

  "summary": {
    "soap_note": "string — structured SOAP note (Subjective / Objective / Assessment / Plan)",
    "recommended_actions": ["string"],
    "gemini_reasoning": "string",
    "generated_at": "ISODate"
  },

  "ehr_id": "string | null — EHRbase EHR UUID, set after successful sync",
  "ehr_composition_id": "string | null — EHRbase composition UID",
  "ehr_sync_status": "string enum: 'pending' | 'success' | 'failed'",
  "ehr_synced_at": "ISODate | null",
  "ehr_agent_reasoning": "string | null — ADK agent's field mapping explanation"
}
```

### Field Rules

| Field | Set when | Nullable |
|---|---|---|
| `session_id` | Session created | No |
| `user_id` / `user_email` | Session created | No |
| `status` | Created (`active`), ended (`completed`), deleted (`deleted`) | No |
| `title` | Session ends (Gemini summarisation) | Yes until ended |
| `ended_at` | Session ends | Yes while active |
| `conversation` | Each Gemini turn; appended via `$push` | Empty array initially |
| `attachments` | Each photo capture; appended via `$push` | Empty array initially |
| `summary` | Session ends | Yes while active |
| `ehr_*` fields | OpenEHR ADK agent sync completes | Yes until synced |

### Indexes

```javascript
// Primary lookup by session_id (used in every API call)
db.sessions.createIndex({ "session_id": 1 }, { unique: true })

// Dashboard listing — user's sessions, newest first
db.sessions.createIndex({ "user_id": 1, "created_at": -1 })

// Filter by status (active session management)
db.sessions.createIndex({ "status": 1 })

// Find failed EHR syncs for manual retry
db.sessions.createIndex({ "ehr_sync_status": 1 })

// Compound: user + status (common dashboard filter)
db.sessions.createIndex({ "user_id": 1, "status": 1, "created_at": -1 })
```

### Key Query Patterns

```javascript
// List all sessions for a user (dashboard)
db.sessions.find(
  { user_id: "108271234567890", status: { $ne: "deleted" } },
  { session_id: 1, title: 1, status: 1, created_at: 1, ended_at: 1, ehr_sync_status: 1 }
).sort({ created_at: -1 }).limit(50)

// Get full session detail
db.sessions.findOne({ session_id: "7d44b88c-...", user_id: "108271234567890" })

// Append a conversation turn (WebSocket receive)
db.sessions.updateOne(
  { session_id: "7d44b88c-..." },
  { $push: { conversation: { role: "user", content: "...", timestamp: new Date(), type: "transcript" } } }
)

// Append an attachment
db.sessions.updateOne(
  { session_id: "7d44b88c-..." },
  { $push: { attachments: { attachment_id: "uuid", gcs_url: "...", captured_at: new Date(), source: "web" } } }
)

// End session — set summary, status, ended_at
db.sessions.updateOne(
  { session_id: "7d44b88c-..." },
  { $set: {
    status: "completed",
    ended_at: new Date(),
    title: "Acute chest pain evaluation",
    summary: { soap_note: "...", recommended_actions: [...], gemini_reasoning: "...", generated_at: new Date() }
  }}
)

// Update EHR sync result
db.sessions.updateOne(
  { session_id: "7d44b88c-..." },
  { $set: {
    ehr_id: "abc-uuid",
    ehr_composition_id: "abc::ehrbase.local::1",
    ehr_sync_status: "success",
    ehr_synced_at: new Date(),
    ehr_agent_reasoning: "Mapped transcript to story field..."
  }}
)

// Find sessions pending EHR sync (manual retry)
db.sessions.find({ ehr_sync_status: { $in: ["pending", "failed"] }, status: "completed" })
```

---

## 5. Collection: `users`

One document per Google-authenticated user. Upserted on every login.

### Schema

```json
{
  "_id": "ObjectId",
  "google_uid": "string — Google OAuth 'sub' claim (stable, unique per user)",
  "email": "string",
  "name": "string — display name from Google profile",
  "picture_url": "string — Google profile photo URL",
  "first_login": "ISODate — set on first upsert, never updated",
  "last_login": "ISODate — updated on every login"
}
```

### Indexes

```javascript
// Primary lookup by google_uid
db.users.createIndex({ "google_uid": 1 }, { unique: true })

// Lookup by email (for audit log display, Twilio contact lookup)
db.users.createIndex({ "email": 1 })
```

### Key Query Patterns

```javascript
// Upsert on login (called inside get_current_user dependency)
db.users.updateOne(
  { google_uid: "108271234567890" },
  {
    $set: { email: "dr.smith@hospital.org", name: "Dr. Smith", picture_url: "...", last_login: new Date() },
    $setOnInsert: { first_login: new Date() }
  },
  { upsert: true }
)

// Look up user profile
db.users.findOne({ google_uid: "108271234567890" })
```

---

## 6. Collection: `audit_logs`

Append-only. Every user-initiated action writes one entry. Never updated or deleted.

### Schema

```json
{
  "_id": "ObjectId",
  "timestamp": "ISODate",
  "user_id": "string (google_uid, or 'hardware' for device calls)",
  "user_email": "string",
  "event_type": "string — see event type table below",
  "details": {
    "session_id": "string | null",
    "ip_address": "string | null",
    "user_agent": "string | null",
    "extra": "object — event-specific additional data"
  }
}
```

### Event Types

| Event Type | Triggered by |
|---|---|
| `LOGIN` | First authenticated API call after sign-in |
| `LOGOUT` | `POST /api/auth/logout` |
| `START_SESSION` | `POST /api/sessions/start` |
| `END_SESSION` | `POST /api/sessions/{id}/end` |
| `VIEW_DASHBOARD` | `GET /api/sessions` |
| `VIEW_SESSION` | `GET /api/sessions/{id}` |
| `CAPTURE_PHOTO` | `POST /api/sessions/{id}/attachments` |
| `VIEW_AUDIT` | `GET /api/audit` |
| `EHR_SYNC_SUCCESS` | OpenEHR ADK agent background task — success |
| `EHR_SYNC_FAILED` | OpenEHR ADK agent background task — all retries failed |
| `EHR_SYNC_RETRY` | `POST /api/sessions/{id}/sync` — manual re-trigger |

### Indexes

```javascript
// Audit trail listing — newest first, per user
db.audit_logs.createIndex({ "user_id": 1, "timestamp": -1 })

// Filter by event type
db.audit_logs.createIndex({ "event_type": 1 })

// Filter by timestamp range (date picker in UI)
db.audit_logs.createIndex({ "timestamp": -1 })

// Look up all events for a session
db.audit_logs.createIndex({ "details.session_id": 1 })
```

### Key Query Patterns

```javascript
// Audit trail page — all events for user, paginated
db.audit_logs.find(
  { user_id: "108271234567890" }
).sort({ timestamp: -1 }).skip(0).limit(100)

// Filter by event type
db.audit_logs.find(
  { user_id: "108271234567890", event_type: "START_SESSION" }
).sort({ timestamp: -1 })

// Filter by date range
db.audit_logs.find({
  user_id: "108271234567890",
  timestamp: { $gte: ISODate("2026-03-01"), $lte: ISODate("2026-03-11") }
}).sort({ timestamp: -1 })

// Write an audit event (insert only, never update)
db.audit_logs.insertOne({
  timestamp: new Date(),
  user_id: "108271234567890",
  user_email: "dr.smith@hospital.org",
  event_type: "END_SESSION",
  details: {
    session_id: "7d44b88c-...",
    ip_address: "192.168.1.10",
    user_agent: "Mozilla/5.0 ...",
    extra: {}
  }
})
```

---

## 7. Collection: `contacts`

Directory of named contacts for the Gemini `send_whatsapp_message` tool. Seeded manually — not managed via API in hackathon scope.

### Schema

```json
{
  "_id": "ObjectId",
  "name": "string — full name as recognisable by voice (e.g. 'Dr. Graham', 'Nurse Patel')",
  "whatsapp_number": "string — E.164 format (e.g. '+14155551234')",
  "role": "string — e.g. 'Cardiologist', 'Emergency Nurse', 'On-call Surgeon'",
  "notes": "string | null — optional context"
}
```

### Indexes

```javascript
// Text index for fuzzy name lookup by Gemini tool
db.contacts.createIndex({ "name": "text" })

// Exact name lookup (case-insensitive regex)
db.contacts.createIndex({ "name": 1 })
```

### Key Query Patterns

```javascript
// Gemini tool: look up contact by name spoken by clinician
db.contacts.findOne({ name: { $regex: "Graham", $options: "i" } })

// Full text search (if name is partially heard)
db.contacts.find({ $text: { $search: "Graham" } })
```

### Seed Data

```javascript
db.contacts.insertMany([
  {
    name: "Dr. Graham",
    whatsapp_number: "+14155551001",
    role: "Cardiologist",
    notes: "On-call Mon-Fri"
  },
  {
    name: "Nurse Patel",
    whatsapp_number: "+14155551002",
    role: "Emergency Nurse",
    notes: "ICU team lead"
  },
  {
    name: "Dr. Chen",
    whatsapp_number: "+14155551003",
    role: "Radiologist",
    notes: null
  }
])
```

---

## 8. Collection: `api_keys`

Stores bcrypt-hashed API keys for hardware device authentication. Seeded manually.

### Schema

```json
{
  "_id": "ObjectId",
  "key_hash": "string — bcrypt hash of the raw API key",
  "label": "string — human-readable device identifier (e.g. 'pi-zero-device-1')",
  "created_at": "ISODate",
  "active": "boolean — set to false to revoke without deleting"
}
```

### Indexes

```javascript
// Filter to active keys only (used in every hardware auth check)
db.api_keys.createIndex({ "active": 1 })
```

### Key Query Patterns

```javascript
// Hardware auth — load the active key hash to verify against
db.api_keys.findOne({ active: true })

// Revoke a key
db.api_keys.updateOne({ label: "pi-zero-device-1" }, { $set: { active: false } })
```

### How to Generate and Seed

```python
# Run once to generate a device key and its hash
import secrets, bcrypt

raw_key = secrets.token_hex(32)          # e.g. "a3f8..."
key_hash = bcrypt.hashpw(raw_key.encode(), bcrypt.gensalt()).decode()

print(f"Raw key (store securely, put in hardware config.py): {raw_key}")
print(f"Hash (insert into api_keys collection): {key_hash}")
```

```javascript
// Seed script: backend/scripts/mongo_seed.js
db.api_keys.insertOne({
  key_hash: "<paste bcrypt hash here>",
  label: "pi-zero-device-1",
  created_at: new Date(),
  active: true
})
```

---

## 9. Index Creation Script

Create all indexes on first deploy. Save as `backend/scripts/create_indexes.py`:

```python
"""
Run once against a fresh database to create all indexes.
Usage: python scripts/create_indexes.py
"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings

async def create_indexes():
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client[settings.MONGODB_DB_NAME]

    # sessions
    await db.sessions.create_index([("session_id", 1)], unique=True)
    await db.sessions.create_index([("user_id", 1), ("created_at", -1)])
    await db.sessions.create_index([("status", 1)])
    await db.sessions.create_index([("ehr_sync_status", 1)])
    await db.sessions.create_index([("user_id", 1), ("status", 1), ("created_at", -1)])

    # users
    await db.users.create_index([("google_uid", 1)], unique=True)
    await db.users.create_index([("email", 1)])

    # audit_logs
    await db.audit_logs.create_index([("user_id", 1), ("timestamp", -1)])
    await db.audit_logs.create_index([("event_type", 1)])
    await db.audit_logs.create_index([("timestamp", -1)])
    await db.audit_logs.create_index([("details.session_id", 1)])

    # contacts
    await db.contacts.create_index([("name", "text")])
    await db.contacts.create_index([("name", 1)])

    # api_keys
    await db.api_keys.create_index([("active", 1)])

    print("All indexes created.")
    client.close()

asyncio.run(create_indexes())
```

---

## 10. Seed Script

Save as `backend/scripts/mongo_seed.js`. Mounted into the MongoDB Docker container and run automatically on first start (via `docker-entrypoint-initdb.d`).

```javascript
// mongo_seed.js — runs only on first container start (when data volume is empty)

db = db.getSiblingDB("minerva");

// Contacts
db.contacts.insertMany([
  { name: "Dr. Graham",   whatsapp_number: "+14155551001", role: "Cardiologist",      notes: "On-call Mon–Fri" },
  { name: "Nurse Patel",  whatsapp_number: "+14155551002", role: "Emergency Nurse",   notes: "ICU team lead" },
  { name: "Dr. Chen",     whatsapp_number: "+14155551003", role: "Radiologist",       notes: null },
  { name: "Dr. Okonkwo",  whatsapp_number: "+14155551004", role: "Trauma Surgeon",    notes: "On-call weekends" },
  { name: "Nurse Rivera",  whatsapp_number: "+14155551005", role: "Head Nurse",        notes: null }
]);

// api_keys — replace key_hash with a real bcrypt hash generated by create_device_key.py
// Do NOT commit real hashes to version control
db.api_keys.insertOne({
  key_hash: "$2b$12$PLACEHOLDER_REPLACE_WITH_REAL_HASH",
  label: "pi-zero-device-1",
  created_at: new Date(),
  active: true
});

print("Seed complete.");
```

---

## 11. Motor Connection Pattern (`app/db/mongo.py`)

```python
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from app.config import settings

_client: AsyncIOMotorClient | None = None

async def connect():
    global _client
    _client = AsyncIOMotorClient(settings.MONGODB_URI)
    # Verify connectivity on startup
    await _client.admin.command("ping")

async def disconnect():
    if _client:
        _client.close()

def get_db() -> AsyncIOMotorDatabase:
    return _client[settings.MONGODB_DB_NAME]

# Shorthand collection accessors used across the backend
def sessions():    return get_db().sessions
def users():       return get_db().users
def audit_logs():  return get_db().audit_logs
def contacts():    return get_db().contacts
def api_keys():    return get_db().api_keys
```

Usage in services:
```python
from app.db import mongo

session = await mongo.sessions().find_one({"session_id": session_id})
await mongo.audit_logs().insert_one(entry)
```

---

## 12. Data Relationships

MongoDB is document-oriented; there are no foreign keys. Relationships are maintained by convention:

```
users.google_uid
    │
    ├──▶ sessions.user_id          (1 user : many sessions)
    │
    └──▶ audit_logs.user_id        (1 user : many audit events)

sessions.session_id
    │
    └──▶ audit_logs.details.session_id   (1 session : many audit events)

contacts  — standalone, referenced only by Twilio tool at runtime
api_keys  — standalone, referenced only by hardware auth at runtime
```

**No cross-collection joins are needed.** All data required to render a session detail page is embedded within a single `sessions` document. The `conversation` array and `attachments` array are intentionally embedded (not referenced) because:
- They are always read together with the session.
- They are append-only during an active session.
- The documents will not grow large enough to hit the 16MB BSON limit in hackathon use.

---

## 13. Write Patterns Summary

| Operation | Pattern |
|---|---|
| Start session | `insert_one` — new session document |
| Append conversation turn | `update_one` with `$push` into `conversation` array |
| Append attachment | `update_one` with `$push` into `attachments` array |
| End session | `update_one` with `$set` for status, title, ended_at, summary |
| EHR sync result | `update_one` with `$set` for ehr_* fields |
| User login | `update_one` with `upsert=True`, `$set` + `$setOnInsert` |
| Audit event | `insert_one` — append only, never updated |
| Soft delete session | `update_one` with `$set: { status: "deleted" }` |

---

## 14. Local Quickstart

```bash
# Start MongoDB
docker compose up -d mongodb

# Verify it's running
docker exec -it minerva_mongo mongosh -u minerva -p minerva_secret --authenticationDatabase admin

# Run in mongosh to verify seed data
use minerva
db.contacts.find()
db.api_keys.find()

# Create indexes (run once)
cd backend
python scripts/create_indexes.py
```

---

*Document version: 1.0 — MongoDB database design for Minerva*
