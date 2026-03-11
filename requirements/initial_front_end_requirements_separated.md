# Minerva — Healthcare AI Co-Pilot
## Full System Requirements Document

---

## 1. Project Overview

**Minerva** is a hands-free, voice-driven AI co-pilot for healthcare frontline workers and emergency staff. It combines a wearable hardware prototype (mounted on spectacles) with a cloud backend and a web-based test interface. The system allows a clinician to perform examinations, dictate observations, capture images, and receive AI-generated summaries — all without touching a device.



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

### Page Structure in the repo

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
