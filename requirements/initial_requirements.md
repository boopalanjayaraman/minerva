# Minerva — Healthcare AI Co-Pilot
## Full System Requirements Document

---

## 1. Project Overview

**Minerva** is a hands-free, voice-driven AI co-pilot for healthcare frontline workers and emergency staff. It combines a wearable hardware prototype (mounted on spectacles) with a cloud backend and a web-based test interface. The system allows a clinician to perform examinations, dictate observations, capture images, and receive AI-generated summaries — all without touching a device.

**Hackathon scope:** Build a working end-to-end prototype connecting the hardware client, a Python backend (Gemini Live API), and a React frontend — deployed on Google Cloud.

---

## 2. Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React (TypeScript), Google OAuth 2.0 |
| Backend | Python (FastAPI), WebSockets |
| AI | Google Gemini Live API (gemini-2.0-flash-exp or latest live model) |
| Database | MongoDB Atlas (or self-hosted on GCP) |
| Messaging tool | Twilio WhatsApp API (Gemini tool call) |
| Hardware | Raspberry Pi Zero 2W, USB microphone, Pi Camera, speaker/earphone |
| Wake word detection | OpenWakeWord (local, on-device) |
| Deployment | Google Cloud Run (backend), Firebase Hosting or Cloud Run (frontend) |
| Authentication | Google Identity Platform / Firebase Auth |
| Storage | Google Cloud Storage (photo attachments) |

---

## 3. Monorepo Structure

```
minerva/
├── frontend/                  # React web application
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Login.tsx
│   │   │   ├── Dashboard.tsx       # Session notes list
│   │   │   ├── SessionDetail.tsx   # Individual session notes view
│   │   │   ├── LiveSession.tsx     # Web-based test interface (mic + camera)
│   │   │   └── AuditTrail.tsx      # Audit log viewer
│   │   ├── components/
│   │   ├── hooks/
│   │   └── services/              # API clients, WebSocket manager
│   ├── public/
│   └── package.json
│
├── backend/                   # Python FastAPI backend
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── auth.py            # Google auth token verification
│   │   │   ├── sessions.py        # Session CRUD endpoints
│   │   │   ├── attachments.py     # Photo upload endpoint
│   │   │   ├── audit.py           # Audit log endpoints
│   │   │   └── websocket.py       # WebSocket endpoint for live audio
│   │   ├── services/
│   │   │   ├── gemini_live.py     # Gemini Live API integration
│   │   │   ├── session_manager.py # Session state management
│   │   │   ├── storage.py         # GCS photo upload
│   │   │   ├── summarizer.py      # End-of-session summarization
│   │   │   └── twilio_service.py  # WhatsApp message tool
│   │   ├── models/
│   │   │   ├── session.py         # Pydantic + MongoDB models
│   │   │   ├── user.py
│   │   │   └── audit.py
│   │   ├── db/
│   │   │   └── mongo.py           # MongoDB connection
│   │   └── config.py              # Environment config
│   ├── requirements.txt
│   └── Dockerfile
│
├── hardware/                  # Raspberry Pi Zero client
│   ├── main.py                # Entry point
│   ├── wake_word_detector.py  # OpenWakeWord local detection
│   ├── audio_streamer.py      # WebSocket audio streaming to backend
│   ├── camera_capture.py      # Pi Camera capture + HTTP upload
│   ├── audio_player.py        # Speaker output for Gemini responses
│   ├── config.py              # Backend URL, API key, device config
│   └── requirements.txt
│
├── docker-compose.yml
├── initial_requirements.md    # This document
└── README.md
```

---

## 4. Backend Requirements (Python / FastAPI)

### 4.1 Authentication & Security

- All API endpoints (except health check) require a valid **Google ID Token** in the `Authorization: Bearer <token>` header.
- Hardware devices connect using a static **API key** (`X-API-Key` header), configured per device in the backend.
- Backend verifies Google tokens using Google's public keys (via `google-auth` library).
- CORS configured to allow frontend origin and hardware device origins.

### 4.2 WebSocket Endpoint — Live Audio Session

```
WS /ws/session/{session_id}
Headers: Authorization: Bearer <token> OR X-API-Key: <key>
```

**Behavior:**
1. On connect: associate the WebSocket connection with the `session_id`. Create or resume a Gemini Live API session.
2. Receive binary audio frames from client (PCM 16kHz, 16-bit mono) and forward them to Gemini Live API in real time.
3. Receive text/audio responses from Gemini and:
   - Send audio bytes back to the connected client (hardware speaker / browser audio).
   - Append the transcript to the session's `conversation` array in MongoDB.
4. On disconnect: mark the Gemini stream as paused (session remains open until explicit end).

### 4.3 REST Endpoints

#### Sessions

| Method | Path | Description |
|---|---|---|
| POST | `/api/sessions/start` | Create a new session, return `session_id` |
| POST | `/api/sessions/{session_id}/end` | End session, trigger summarization |
| GET | `/api/sessions` | List all sessions for the authenticated user |
| GET | `/api/sessions/{session_id}` | Get full session detail |
| DELETE | `/api/sessions/{session_id}` | Delete a session |

**POST `/api/sessions/start` response:**
```json
{
  "session_id": "uuid",
  "created_at": "ISO8601"
}
```

**POST `/api/sessions/{session_id}/end` behavior:**
1. Close the Gemini Live stream.
2. Collect all conversation turns and image attachments from the session.
3. Call Gemini (standard generate API) with the full conversation + images to produce:
   - A concise **title** (≤10 words).
   - A structured **summary** (SOAP format preferred: Subjective, Objective, Assessment, Plan).
   - **Recommended actions** (bullet list).
   - **Gemini reasoning** notes.
4. Save all of the above to the session document in MongoDB.
5. Return the completed session document.

#### Attachments

| Method | Path | Description |
|---|---|---|
| POST | `/api/sessions/{session_id}/attachments` | Upload a photo (multipart/form-data) |
| GET | `/api/sessions/{session_id}/attachments` | List attachment URLs for a session |

- Photos are stored in **Google Cloud Storage** under `sessions/{session_id}/{uuid}.jpg`.
- Attachment metadata (GCS URL, timestamp, capture source) is appended to the session document.

#### Audit

| Method | Path | Description |
|---|---|---|
| GET | `/api/audit` | Get audit log (admin/own user, paginated) |

### 4.4 Gemini Live API Integration

- Use the `google-genai` Python SDK with the **Live API** (`BidiGenerateContent` / `connect` interface).
- Model: `gemini-2.0-flash-live-001` (or latest stable live model).
- System prompt injected at session start:

```
You are Minerva, a medical AI co-pilot assisting a healthcare frontline worker during patient examination.
Listen carefully to all spoken observations. Respond ONLY when directly addressed with phrases like
"Gemini, any comments?" or "Gemini, any thoughts?".
When responding, be concise, clinically precise, and actionable.
You have access to tools: send_whatsapp_message.
```

- **Tool declarations** registered with Gemini:
  - `send_whatsapp_message(recipient_name: str, message: str)` — resolves recipient name to a phone number via a contacts lookup, then calls Twilio WhatsApp API.

- Gemini response audio is streamed back over the WebSocket to the client.
- All Gemini text turns are appended to the session `conversation` array with role `assistant`.

### 4.5 Gemini Tool — WhatsApp Message (Twilio)

When Gemini issues a `send_whatsapp_message` tool call:
1. Look up `recipient_name` in a `contacts` MongoDB collection.
2. Compose the message body (Gemini provides the content).
3. Call **Twilio WhatsApp API** to send the message.
4. Return success/failure to Gemini so it can acknowledge the user verbally.

---

## 5. Frontend Requirements (React / TypeScript)

### 5.1 Google Authentication

- Use **Firebase Auth** with Google provider (or Google Identity Services).
- Wrap all routes in an auth guard; redirect unauthenticated users to `/login`.
- Store the Google ID token and attach it to all API requests.

### 5.2 Pages & Components

#### `/login` — Login Page
- Google Sign-In button.
- Redirect to `/dashboard` on success.

#### `/dashboard` — Session Notes List
- Fetch and display all sessions for the logged-in user.
- Each session card shows:
  - Session ID (short UUID prefix)
  - AI-generated title
  - Date / time
  - Status badge (active / completed)
- Clicking a card navigates to `/sessions/:session_id`.
- Audit event logged: `VIEW_DASHBOARD`.

#### `/sessions/:session_id` — Session Detail
- Display:
  - Session title and ID
  - Full conversation transcript (turn-by-turn, with timestamps and roles: `user` / `assistant`)
  - Photo attachments (thumbnail grid, click to enlarge)
  - Summary section: SOAP note, recommended actions, Gemini reasoning
- Audit event logged: `VIEW_SESSION`.

#### `/live` — Web Test Interface (Mobile-Friendly)
- Full-page layout optimised for mobile browser.
- Camera preview feed (rear camera preferred on mobile).
- Controls:
  - **Start Session** button → calls `POST /api/sessions/start`, opens WebSocket, begins streaming microphone audio.
  - **Capture Photo** button → captures current camera frame, calls `POST /api/sessions/{id}/attachments`.
  - **End Session** button → calls `POST /api/sessions/{session_id}/end`, closes WebSocket, redirects to session detail.
- Live transcript panel showing real-time conversation turns.
- Audio playback of Gemini responses via Web Audio API.
- Wake-word detection note: on this page, buttons replace wake words. However, the spoken phrase "Gemini, any comments?" or "Gemini, any thoughts?" is still detected by the backend Gemini Live session and triggers a response.
- Audit event logged: `START_SESSION`, `CAPTURE_PHOTO`, `END_SESSION`.

#### `/audit` — Audit Trail
- Table view of audit log entries.
- Columns: Timestamp, User, Event Type, Details (session ID, page visited, etc.)
- Filterable by date range and event type.
- Paginated.

### 5.3 Navigation
- Top navigation bar with: Dashboard, Live Session, Audit Trail, User avatar + Sign Out.
- Sign Out triggers `POST /api/auth/logout` (audit log) and clears auth state.

---

## 6. Hardware Requirements (Raspberry Pi Zero 2W)

### 6.1 Hardware Components
- Raspberry Pi Zero 2W
- USB microphone (or I2S MEMS microphone)
- Pi Camera Module (v2 or HQ)
- USB audio output (or I2S DAC) → earphone/small speaker
- WiFi (built-in on Pi Zero 2W)
- Power: small USB power bank

### 6.2 Software Architecture

The hardware client runs three concurrent processes:

1. **Wake Word Detector** (`wake_word_detector.py`)
   - Runs [OpenWakeWord](https://github.com/dscripka/openWakeWord) locally (no cloud needed for detection).
   - Listens for:
     - `"start session"` → calls `start_session()` in session manager, begins audio streaming.
     - `"capture photo"` → calls `capture_photo()`.
     - `"end session"` → calls `end_session()`, stops audio streaming.
   - All other audio passes through to the audio streamer when a session is active.

2. **Audio Streamer** (`audio_streamer.py`)
   - When session is active: reads microphone PCM frames and sends over WebSocket.
   - Receives binary audio from backend (Gemini response) and queues for playback.
   - WebSocket URL: `wss://<backend-url>/ws/session/{session_id}`
   - Auth header: `X-API-Key: <device_api_key>`

3. **Audio Player** (`audio_player.py`)
   - Plays queued audio bytes to speaker using `pyaudio` or `aplay`.

**Camera Capture** (`camera_capture.py`)
   - On "capture photo" wake word: capture a JPEG frame from Pi Camera.
   - POST to `https://<backend-url>/api/sessions/{session_id}/attachments` as multipart/form-data.
   - Auth header: `X-API-Key: <device_api_key>`

### 6.3 Hardware Config (`hardware/config.py`)
```python
BACKEND_WS_URL = "wss://your-backend.run.app"
BACKEND_HTTP_URL = "https://your-backend.run.app"
API_KEY = "your-device-api-key"
AUDIO_SAMPLE_RATE = 16000
AUDIO_CHANNELS = 1
AUDIO_CHUNK_SIZE = 1024
WAKE_WORDS = ["start session", "capture photo", "end session"]
```

---

## 7. MongoDB Schema

### Collection: `sessions`
```json
{
  "_id": "ObjectId",
  "session_id": "uuid string",
  "user_id": "google sub / uid",
  "user_email": "string",
  "status": "active | completed",
  "title": "AI-generated string (set on end)",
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
      "attachment_id": "uuid",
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
  }
}
```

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

### Collection: `audit_logs`
```json
{
  "_id": "ObjectId",
  "timestamp": "ISODate",
  "user_id": "string",
  "user_email": "string",
  "event_type": "LOGIN | LOGOUT | START_SESSION | END_SESSION | VIEW_SESSION | VIEW_DASHBOARD | CAPTURE_PHOTO | VIEW_AUDIT",
  "details": {
    "session_id": "string | null",
    "ip_address": "string",
    "user_agent": "string",
    "extra": {}
  }
}
```

### Collection: `contacts`
```json
{
  "_id": "ObjectId",
  "name": "string",
  "whatsapp_number": "string (E.164 format)",
  "role": "string",
  "notes": "string"
}
```

### Collection: `api_keys`
```json
{
  "_id": "ObjectId",
  "key_hash": "string (bcrypt hash)",
  "label": "string (e.g. pi-zero-device-1)",
  "created_at": "ISODate",
  "active": "boolean"
}
```

---

## 8. Google Cloud Deployment

### 8.1 Services Used
- **Cloud Run** — backend (FastAPI, containerized via Docker)
- **Firebase Hosting** or **Cloud Run** — React frontend (built static or SSR)
- **MongoDB Atlas** (GCP-hosted cluster) or **MongoDB on Compute Engine**
- **Google Cloud Storage** — photo attachment storage
- **Google Identity Platform / Firebase Auth** — authentication
- **Secret Manager** — store Gemini API key, MongoDB URI, Twilio credentials, device API keys
- **Artifact Registry** — Docker image storage

### 8.2 Environment Variables (Backend)
```
GEMINI_API_KEY=
MONGODB_URI=
GCS_BUCKET_NAME=
GOOGLE_CLIENT_ID=          # for token verification
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_WHATSAPP_FROM=      # e.g. whatsapp:+14155238886
DEVICE_API_KEY_HASH=       # hashed device API key
```

### 8.3 Docker (Backend)
- Base image: `python:3.11-slim`
- Expose port `8080` (Cloud Run default)
- Health check: `GET /health`

---

## 9. API Key Strategy for Hardware

- Hardware devices authenticate using a pre-shared API key in the `X-API-Key` header.
- The backend hashes the key and stores in the `api_keys` MongoDB collection.
- This allows multiple hardware devices to be registered and individually revoked.
- The API key grants access only to session WebSocket and attachment upload endpoints — not to admin/audit endpoints.

---

## 10. Functional Flow Summary

### Hardware Flow
```
[Wake word: "start session"]
  → Pi Zero: POST /api/sessions/start → receive session_id
  → Pi Zero: Connect WS /ws/session/{session_id}
  → Pi Zero: Stream PCM audio → Backend → Gemini Live API
  → Gemini listens quietly, transcribes

[Wake word: "capture photo"]
  → Pi Zero: Capture JPEG from Pi Camera
  → Pi Zero: POST /api/sessions/{id}/attachments

[Spoken: "Gemini, any comments?"]
  → Gemini Live API detects trigger → generates audio+text response
  → Backend: streams audio back over WS → Pi Zero speaker
  → Backend: appends response to session conversation

[Wake word: "end session"]
  → Pi Zero: Disconnect WebSocket
  → Pi Zero: POST /api/sessions/{id}/end
  → Backend: Gemini summarizes → saves to MongoDB
```

### Web Interface Flow
```
[Click: Start Session]
  → Frontend: POST /api/sessions/start → session_id
  → Frontend: Open WS, stream microphone PCM
  → Display live transcript

[Click: Capture Photo]
  → Frontend: Capture camera frame as JPEG
  → Frontend: POST /api/sessions/{id}/attachments

[Spoken: "Gemini, any comments?" or "Gemini, any thoughts?"]
  → Same as hardware flow — Gemini responds via WebSocket audio

[Click: End Session]
  → Frontend: Close WebSocket
  → Frontend: POST /api/sessions/{id}/end
  → Redirect to /sessions/{id} for summary view
```

---

## 11. Non-Functional Requirements

- **Latency:** Audio round-trip (mic → Gemini → speaker) target < 2 seconds.
- **Security:** All endpoints HTTPS/WSS. Tokens validated server-side. No credentials in frontend code.
- **Scalability:** Cloud Run autoscales to handle concurrent sessions.
- **Resilience:** If WebSocket drops, hardware retries connection with the same `session_id`.
- **Privacy:** No raw audio persisted to disk. Only transcripts and images are stored.
- **HIPAA note (hackathon):** For production, full HIPAA compliance (encryption at rest, BAA with cloud provider) would be required. For hackathon purposes, data is treated as de-identified demo data.

---

## 12. Out of Scope (Hackathon)

- EHR integration (Epic, FHIR)
- Multi-user/team management
- Billing / subscription
- Full HIPAA compliance
- Production-grade CI/CD pipeline

---

*Document version: 1.0 — Generated for Minerva Hackathon Build*
