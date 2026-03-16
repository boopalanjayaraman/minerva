# Minerva

A hands-free, voice-driven AI co-pilot for healthcare frontline workers and emergency staff.

---

## The Problem

### Emergency Staff

In emergency departments, the journey from patient observation to a completed EHR record takes **22-45 minutes on average** — spanning observation, manual documentation, navigating EHR systems, coordinating with specialists, and follow-up notes. Every minute spent on paperwork is a minute not spent on the next patient. During peak hours, this documentation burden creates bottlenecks that directly impact patient throughput and outcomes.

Breaking this down:

- **Initial triage** (arrival to assessment): ~1.76 minutes mean, majority triaged under 10 minutes — triage itself is fast
- **Vital signs documentation**: 3-7 minutes
- **EHR documentation**: 11-16 minutes overall
- **Coordination, ordering investigations, and clerking**: 15-55 minutes depending on interactions and interruptions

Minerva acts as a AI Copilot present from triage onwards — listening, watching, and documenting in real time while also providing clinical knowledge support (triage protocols, drug references, scoring systems). It reduces the entire process to **under 3 minutes** (a **20-25x improvement**) by simultaneously capturing observations, validating clinical findings, providing real-time recommendations, handling specialist notifications, and syncing structured records to the EHR, all while the clinician focuses entirely on the patient.

### Healthcare Frontline Workers

Vast parts of the world lack access to timely medical diagnosis and specialist guidance. Community health workers in remote and underserved regions often operate without the clinical support systems available in urban hospitals. They face complex cases with limited training, no second opinions, and paper-based documentation that rarely feeds back into any health system.

Minerva puts an AI co-pilot with deep clinical knowledge in the hands of every frontline worker — enabling faster, more accurate assessments, real-time specialist consultation via voice, and structured digital records that connect to health information systems. This increases the throughput of quality medical care and extends access to a wider part of humanity.

---

## What Minerva Does

Minerva is a wearable AI assistant that lets clinicians focus entirely on the patient. It runs on a lightweight device (Raspberry Pi Zero 2W) mounted on the clinician's spectacles with a camera, microphone, and earpiece. The system:

- **Listens continuously** during patient encounters, transcribing all spoken observations in real time
- **Watches silently** via live video streaming, building context about the clinical situation
- **Speaks only when spoken to** — responds to direct prompts like "Minerva, thoughts?" with concise clinical assessments
- **Alerts proactively** only for safety-critical findings (e.g., deteriorating vitals, dangerous drug interactions)
- **Captures photos** on voice command for wound documentation, rashes, imaging results
- **Generates SOAP notes** automatically at session end with AI-powered summarization
- **Sends notifications** to specialists via WhatsApp, SMS, or voice call based on urgency — triggered by natural speech ("Send Dr. Patel a message about this patient")
- **Syncs to OpenEHR** for structured clinical record keeping

Minerva also provides a **web interface** as a fallback for scenarios where the hardware device is unavailable. The web app supports the full workflow — live audio, camera capture, and AI interaction — directly from a mobile phone or desktop browser. This makes it useful for telehealth consultations, field deployments where hardware hasn't been provisioned, testing, and training.

**Try it live:** [https://marine-bebop-489917-t1.web.app/login](https://marine-bebop-489917-t1.web.app/login)

### Two Session Types

| Mode | Use Case | Features |
|---|---|---|
| **Clinical Session** | Full patient encounter (ER, bedside) | Audio + video streaming, photo capture, SOAP note generation, EHR sync |
| **Quick Consult** | Brief clinical question, community health workers | Audio only, conversational, summary on end |

---

## Architecture

```
 ┌─────────────────────────────────────────────────────────────────────────────┐
 │  HARDWARE DEVICE                                                           │
 │  Raspberry Pi Zero 2W · WiFi · Bluetooth                                   │
 │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌───────────────┐   │
 │  │ OpenWakeWord │  │  Pi Camera   │  │ BT Mic/Spkr  │  │  Session Mgr  │   │
 │  │ (ONNX, local)│  │  (picamera2) │  │  (PyAudio)   │  │  (httpx + ws) │   │
 │  └──────────────┘  └──────────────┘  └──────────────┘  └───────┬───────┘   │
 └────────────────────────────────────────────────────────────────┬────────────┘
                            WebSocket (PCM audio + JPEG video)    │
                                                                  │
 ┌────────────────────────────────────────────────────────────────┬────────────┐
 │  WEB APPLICATION                                              │            │
 │  React · TypeScript · Vite · TailwindCSS                      │            │
 │  Firebase Auth (Google OAuth) · Firebase Hosting               │            │
 │  ┌──────────┐ ┌──────────────┐ ┌───────────┐ ┌────────────┐  │            │
 │  │Dashboard │ │ Live Session │ │  Quick    │ │  Audit     │  │            │
 │  │ (stats,  │ │ (audio+video │ │  Consult  │ │  Trail     │  │            │
 │  │  SOAP    │ │  streaming,  │ │ (audio    │ │  (logs,    │  │            │
 │  │  notes,  │ │  photo       │ │  only,    │ │  activity  │  │            │
 │  │  EHR     │ │  capture)    │ │  Q&A)     │ │  history)  │  │            │
 │  │  sync)   │ │              │ │           │ │            │  │            │
 │  └──────────┘ └──────────────┘ └───────────┘ └────────────┘  │            │
 └────────────────────────────────────────────────────────────────┘            │
                            REST API + WebSocket                              │
                                                                              │
 ┌────────────────────────────────────────────────────────────────────────────┐│
 │  BACKEND SERVICE — FastAPI on Google Cloud Run                            ││
 │                                                                           ││
 │  ┌─────────────────────────────── AI Agents ───────────────────────────┐  ││
 │  │                                                                     │  ││
 │  │  Live Clinical Agent         Quick Consult Agent                    │  ││
 │  │  (Gemini Live 2.5 Flash      (Gemini Live 2.5 Flash                │  ││
 │  │   Native Audio, Vertex AI)    Native Audio, Vertex AI)             │  ││
 │  │  Audio+Video · Proactive     Audio only · Turn-based               │  ││
 │  │                                                                     │  ││
 │  │  Analyzer/Summarizer Agent   Notification Agent                    │  ││
 │  │  (ADK, gemini-2.5-flash)     (ADK, gemini-2.5-flash)              │  ││
 │  │  SOAP notes · Multimodal     WhatsApp/SMS/Voice Call               │  ││
 │  │                                                                     │  ││
 │  │  EHR Integration Agent       Knowledge Agent                       │  ││
 │  │  (ADK, gemini-2.5-flash)     (ADK, gemini-2.5-flash)              │  ││
 │  │  OpenEHR composition sync    Vector search over WHO docs           │  ││
 │  │                                                                     │  ││
 │  └─────────────────────────────────────────────────────────────────────┘  ││
 │                                                                           ││
 │  ┌──────────────────────── Knowledge Layer (RAG) ──────────────────────┐  ││
 │  │  WHO Essential Medicines (Adult + Child)                            │  ││
 │  │  Emergency Triage (ETAT, IMCI, MO Triage)                          │  ││
 │  │  Chunked + embedded (text-embedding-004, 768-dim)                  │  ││
 │  │  Injected at session start by category                             │  ││
 │  └─────────────────────────────────────────────────────────────────────┘  ││
 └──────────┬──────────────┬──────────────┬──────────────┬──────────────────┘│
            │              │              │              │                    │
 ┌──────────v──────────────v──────┐  ┌────v────┐  ┌─────v──────┐            │
 │  DATABASE — MongoDB Atlas      │  │ Twilio  │  │  EHRbase   │            │
 │  Sessions, Users, Contacts,    │  │ WhatsApp│  │  (OpenEHR  │            │
 │  Audit Logs, API Keys          │  │ SMS     │  │   Sandbox) │            │
 │  ┌───────────────────────────┐ │  │ Voice   │  │            │            │
 │  │ knowledge_chunks          │ │  │ Call    │  │            │            │
 │  │ (Vector Search Index,     │ │  └─────────┘  └────────────┘            │
 │  │  768-dim embeddings)      │ │                                          │
 │  └───────────────────────────┘ │  ┌───────────────────────┐              │
 │                                │  │ Google Cloud Storage  │              │
 └────────────────────────────────┘  │ (Photo Attachments)   │              │
                                     └───────────────────────┘
```

### Monorepo Structure

```
minerva/
├── frontend/          # React (TypeScript) web application
├── backend/           # Python FastAPI backend + AI agents
│   ├── src/
│   │   ├── api/       # REST + WebSocket endpoints
│   │   ├── services/  # Gemini Live, session management, storage
│   │   └── agents/    # Google ADK agents (summarizer, notification, OpenEHR)
│   └── docker-compose.openehr.yml
├── hardware/          # Raspberry Pi Zero 2W client
│   ├── main.py        # Wake word event handlers
│   ├── wake_word_detector.py
│   ├── audio_streamer.py
│   ├── camera_capture.py
│   └── session_manager.py
├── prompts/           # Requirement prompts used to build the system
└── requirements/      # System requirements documentation
```

---

## AI Agents

Minerva uses six specialized AI agents, each handling a distinct part of the clinical workflow:

### 1. Live Clinical Agent (Emergency Observation)
- **Type**: Real-time, multimodal voice + video interaction
- **Model**: `gemini-live-2.5-flash-native-audio` (Native Audio on Vertex AI)
- **Inputs**: Live audio stream (microphone), live video frames (camera), photo captures
- **Behavior**: Minimal speaking, fast-paced acknowledgement persona. Stays silent by default — listens and watches without interrupting. When addressed, responds in under 8 words with clinical shorthand ("Sats dropping." / "? PE — Wells 5."). No detailed explanations unless explicitly asked. Interruption-friendly — can be cut off mid-response without breaking flow. Proactively alerts only for safety-critical findings (deteriorating vitals, dangerous drug interactions, missed life-threatening diagnoses). Can handle notifications and tool calling mid-session based on urgency — triggering WhatsApp, SMS, or voice calls to specialists via natural speech. Uses Proactive Audio to distinguish clinician-to-patient speech from clinician-to-Minerva speech, preventing unwanted interruptions.
- **Clinical Knowledge**: Emergency medicine, internal medicine, critical care, scoring systems (GCS, qSOFA, CURB-65, Wells, HEART, NIHSS), pharmacology, drug interactions, evidence-based guidelines (NICE, AHA/ACC, ACLS, ATLS)

### 2. Analyzer / Summarizer Agent
- **Built with**: Google Agent Development Kit (ADK)
- **Model**: `gemini-2.5-flash`
- **Triggered**: At session end
- **Inputs**: Full conversation transcript, all captured images, video footage from the session
- **Outputs**: AI-generated session title, structured SOAP note (Subjective, Objective, Assessment, Plan), recommended actions, clinical reasoning notes
- **Purpose**: Transforms raw clinical encounter data into structured, reviewable documentation

### 3. Notification Agent
- **Built with**: Google Agent Development Kit (ADK)
- **Model**: `gemini-2.5-flash`
- **Integration**: Twilio API (WhatsApp, SMS, Voice Call)
- **Triggered**: During live sessions via natural speech ("Send Dr. Patel a message about this patient")
- **Priority routing**:
  - **Medium** — WhatsApp message (routine, non-urgent)
  - **Moderate High** — SMS text message (time-sensitive, needs response in minutes)
  - **High** — Voice call with retries (critical / life-threatening / emergency escalation, max 3-5 retries, stops after connection)
- **Tools**: `lookup_contact` (resolve name to phone number), `notify_contact` (send via appropriate channel)

### 4. EHR Integration Agent
- **Built with**: Google Agent Development Kit (ADK)
- **Model**: `gemini-2.5-flash`
- **Integration**: EHRbase OpenEHR Sandbox
- **Triggered**: Automatically after session ends (fire-and-forget background task)
- **Behavior**: Receives the full session data, reasons about field mapping (stored as `ehr_agent_reasoning` for transparency), creates an EHR record and posts a composition to the EHRbase sandbox using the `minerva_encounter` template (OBSERVATION.story + EVALUATION.clinical_synopsis)
- **Tools**: `create_ehr()`, `post_composition()`, `mark_sync_failed()`
- **Retry**: 1 retry after 5s; manual re-trigger via `POST /api/sessions/{id}/sync`

### 5. Knowledge Layer (Clinical RAG)
- **Integration**: MongoDB Atlas (category-based retrieval + vector search index for future agentic queries)
- **Knowledge Base**: 5 authoritative WHO and emergency medicine reference documents, chunked and embedded as 768-dimensional vectors via `text-embedding-004`, stored in the `knowledge_chunks` collection
- **RAG Pattern**: One-time session-start injection — when a session begins, the backend fetches all relevant reference chunks by category and injects them as silent context into the Gemini Live Agent's context window. The agent uses these references to inform its clinical reasoning without reading them aloud.
- **Session-type routing**:
  - **Clinical sessions** receive: emergency triage protocols, pediatric triage, childhood illness management
  - **Quick Consult sessions** receive: adult essential medicines, pediatric essential medicines
- **Knowledge Agent (ADK)**: A standalone ADK agent (`gemini-2.5-flash`) with a `search_knowledge` tool for vector similarity search. Built for future agentic RAG — formulates clinical search queries from transcript context (e.g., "3-year-old with fever" becomes a targeted search for "pediatric dehydration triage"). Currently available but not invoked during live sessions; the one-time injection approach was chosen for simplicity and reliability in real-time audio sessions.

### 6. Quick Consult Agent
- **Type**: Real-time, audio-only interaction
- **Model**: `gemini-live-2.5-flash-native-audio` (Native Audio on Vertex AI)
- **Inputs**: Live audio stream only (no video)
- **Behavior**: A more conversational clinical assistant for community health workers, consulting sessions, and quick questions. Friendly but focused — responds only to medical topics. Generates a summary of the conversation at session end (no SOAP note).
- **Use case**: Field workers needing quick clinical guidance, second opinions, or documentation of brief consultations

---

## Cloud Technologies

| Technology | Usage |
|---|---|
| **Google Cloud Run** | Hosts the FastAPI backend as a containerized service with autoscaling |
| **Vertex AI / Gemini Live API** | Powers real-time multimodal AI interaction (native audio model for speech-to-speech) |
| **Google Agent Development Kit (ADK)** | Framework for building the Summarizer, Notification, and EHR Integration agents |
| **Google Cloud Storage (GCS)** | Stores photo attachments captured during clinical sessions |
| **Google Cloud Logging** | Centralized logging for the Cloud Run backend |
| **Google Artifact Registry** | Docker image storage for backend container builds |
| **Firebase Authentication** | Google OAuth 2.0 sign-in for the web frontend |
| **Firebase Hosting** | Serves the React frontend as a static site |
| **MongoDB Atlas** | Primary database for sessions, users, contacts, audit logs, API keys |
| **MongoDB Atlas Vector Search** | Stores embedded clinical knowledge chunks (768-dim vectors via `text-embedding-004`) for RAG context injection |
| **Twilio** | WhatsApp messaging, SMS, and voice calls for clinical notifications |
| **EHRbase (OpenEHR Sandbox)** | Open-source OpenEHR clinical data repository sandbox for structured EHR record sync |
| **GitHub Actions** | CI/CD pipelines for automated build and deployment |

---

## Clinical Knowledge Base

Minerva's knowledge layer is grounded in authoritative clinical reference documents from the World Health Organization (WHO) and established emergency medicine standards. These documents are chunked, embedded, and stored in MongoDB Atlas, then injected into the AI agent's context at session start to inform real-time clinical reasoning.

### Reference Documents

| Document | Category | Used By |
|---|---|---|
| **WHO Model List of Essential Medicines** | `adult_medicines` | Quick Consult Agent |
| **WHO Model List of Essential Medicines for Children** | `child_medicines` | Quick Consult Agent |
| **Emergency Triage Assessment and Treatment (ETAT) — Children** | `child_triage` | Live Clinical Agent |
| **Emergency Care for Medical Officers — Triage in Emergencies** | `emergency_triage` | Live Clinical Agent |
| **Integrated Management of Childhood Illness (IMCI) — Chart Booklet** | `child_management` | Live Clinical Agent |

### How It Works

1. **Ingestion**: PDFs are extracted, chunked (~500 tokens with overlap), and embedded using Google's `text-embedding-004` model (768 dimensions). Each chunk is stored in the `knowledge_chunks` MongoDB collection with its category, source file, page number, and embedding vector.
2. **Session-start injection**: When a session begins, the backend fetches relevant chunks by category — clinical sessions get triage and emergency protocols, quick consults get medicines references. These are formatted as silent reference blocks and injected into the Gemini Live Agent's context window.
3. **Agent behavior**: The AI agent uses these references to inform its clinical reasoning — citing dosing guidelines, triage protocols, and red flags — without reading the raw reference text aloud. The references act as grounding material that improves the accuracy and safety of clinical recommendations.

### Why These Standards

- **WHO Essential Medicines Lists** are the global standard for evidence-based medication selection, covering dosing, indications, and contraindications. They are particularly relevant for resource-limited settings where frontline workers operate.
- **ETAT and IMCI** are WHO-endorsed protocols specifically designed for emergency triage and childhood illness management in primary and emergency care settings — exactly the contexts where Minerva operates.
- **Emergency Triage for Medical Officers** covers adult emergency assessment, triage categorization, and initial management — the core workflow of emergency department clinicians using Minerva.

---

## Hardware Configuration

The wearable device prototype is built on a Raspberry Pi Zero 2W, designed to be lightweight and mountable on spectacles.

### Components

| Component | Specification |
|---|---|
| **Compute** | Raspberry Pi Zero 2W (512MB RAM, quad-core ARM Cortex-A53) |
| **Camera** | Raspberry Pi Camera Module (5 MP), connected via CSI ribbon cable |
| **Audio Input** | Bluetooth microphone (paired via `bluetoothctl`) |
| **Audio Output** | Bluetooth speaker (shared A2DP profile with mic, or separate device) |
| **Connectivity** | Built-in WiFi (2.4 GHz), Bluetooth 4.2 BLE |
| **Power** | USB power bank |
| **OS** | Raspberry Pi OS Lite (Bookworm, 64-bit, headless — no desktop) |

### Software Stack

| Component | Technology |
|---|---|
| **Runtime** | Python 3.11+ (system Python on Pi OS Bookworm) |
| **Wake Word Detection** | [OpenWakeWord](https://github.com/dscripka/openWakeWord) — runs locally on-device, no cloud needed |
| **Wake Word Models** | Custom-trained ONNX models via [OpenWakeWord training notebook](https://colab.research.google.com/drive/1q1oe2zOyZp7UsB3jJiQ1IFn8z5YfjwEb) using Piper TTS for synthetic speech generation |
| **Audio Capture** | PyAudio (PCM 16kHz, 16-bit mono) |
| **Camera** | `libcamera` / `picamera2` (installed via apt, replaces legacy `raspicam`) |
| **WebSocket Client** | `websockets` library for real-time audio/video streaming |
| **HTTP Client** | `httpx` for REST API calls (session start/end, photo upload) |
| **Inference Runtime** | ONNX Runtime (`onnxruntime` for ARM64) |

### Wake Words (5 Custom-Trained ONNX Models)

| Wake Word | Action |
|---|---|
| **"Minerva New Session"** | Start a clinical session (audio + video streaming) |
| **"Minerva End Session"** | End the clinical session, trigger summarization |
| **"Minerva Capture Photo"** | Capture a photo during a clinical session |
| **"Minerva New Question"** | Start a quick consult session (audio only) |
| **"Minerva End Question"** | End the quick consult session |

Wake word models are trained using the OpenWakeWord Colab notebook with ~45 minutes of synthetic speech generation per word via Piper TTS. The resulting `.onnx` model files are deployed to the `hardware/models/` directory on the Pi.

---

## Tech Stack Summary

| Layer | Technology |
|---|---|
| Frontend | React (TypeScript), Vite, TailwindCSS |
| Auth | Firebase Authentication (Google OAuth 2.0) |
| Backend | Python, FastAPI, WebSockets, Pydantic |
| AI (Real-time) | Gemini Live API — `gemini-live-2.5-flash-native-audio` (Vertex AI) |
| AI (Agents) | Google Agent Development Kit (ADK), `gemini-2.5-flash` |
| Database | MongoDB Atlas |
| Vector Search | MongoDB Atlas Vector Search, `text-embedding-004` |
| Storage | Google Cloud Storage |
| EHR | EHRbase (OpenEHR Sandbox), Flat JSON compositions |
| Notifications | Twilio (WhatsApp, SMS, Voice Call) |
| Hardware | Raspberry Pi Zero 2W, Pi Camera 5MP, Bluetooth mic/speaker |
| Wake Words | OpenWakeWord, custom ONNX models, Piper TTS |
| Deployment | Google Cloud Run, Firebase Hosting, Google Artifact Registry |
| CI/CD | GitHub Actions (workflow_dispatch + push triggers) |
| Logging | Google Cloud Logging |

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- A Google Cloud / Firebase project
- MongoDB Atlas cluster
- Twilio account (WhatsApp sandbox + purchased number for SMS/voice)
- Google Gemini API key

---

## Setup

### 1. Firebase Setup (Google Sign-In)

1. Go to [console.firebase.google.com](https://console.firebase.google.com) and open (or create) your project.
2. **Project Settings** (gear icon) > **General** > scroll to **Your apps**.
3. If no web app exists, click **Add app > Web**, name it, and register.
4. Copy the `firebaseConfig` values.
5. Go to **Authentication > Sign-in method** > enable **Google** provider.
6. Create `frontend/.env` from `frontend/.env.example`:

```
VITE_FIREBASE_API_KEY=<apiKey>
VITE_FIREBASE_AUTH_DOMAIN=<authDomain>
VITE_FIREBASE_PROJECT_ID=<projectId>
VITE_FIREBASE_APP_ID=<appId>
```

### 2. Backend Setup

```bash
cd backend
cp .env.example .env      # fill in all values
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Key environment variables in `backend/.env`:

| Variable | Description |
|---|---|
| `GCP_PROJECT` | GCP project ID |
| `GEMINI_API_KEY` | Google Gemini API key |
| `GOOGLE_CLIENT_ID` | OAuth client ID (GCP > APIs & Services > Credentials) |
| `MONGODB_URI` | MongoDB Atlas connection string |
| `GCS_BUCKET_NAME` | Cloud Storage bucket for photo attachments |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` | From Twilio console |
| `TWILIO_WHATSAPP_FROM` | WhatsApp sandbox sender (e.g. `whatsapp:+14155238886`) |
| `TWILIO_PHONE_FROM` | Purchased Twilio number for SMS/voice (E.164) |
| `DEVICE_API_KEY_HASH` | Run `python scripts/create_device_key.py` to generate |
| `EHRBASE_URL` / `EHRBASE_USERNAME` / `EHRBASE_PASSWORD` | EHRbase connection details |

Start the backend:

```bash
uvicorn src.main:app --reload --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
cp .env.example .env      # fill in Firebase values from step 1
npm install
npm run dev               # starts on http://localhost:5173
```

### 4. Hardware (Raspberry Pi Zero 2W)

See [hardware/SETUP.md](hardware/SETUP.md) for detailed deployment instructions including:
- Raspberry Pi OS Lite installation and system dependencies
- Bluetooth microphone and speaker pairing
- Wake word ONNX model deployment
- Camera configuration (libcamera)
- Connecting to the Cloud Run backend

Generate a device API key before deploying:

```bash
cd backend
python scripts/create_device_key.py
```

Copy the **raw key** into `hardware/.env` and the **bcrypt hash** goes into `backend/.env` as `DEVICE_API_KEY_HASH`.

### 5. OpenEHR (Optional)

Start EHRbase locally for clinical record sync:

```bash
cd backend
docker compose -f docker-compose.openehr.yml up -d
```

EHRbase runs on port 8083 backed by PostgreSQL. The backend automatically uploads the `minerva_encounter` template on startup.

---

## Running the Application

### Quick Start (Local Development)

```bash
# Terminal 1 — Backend
cd backend && source .venv/bin/activate
uvicorn src.main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend
npm run dev
```

Or use the convenience scripts from the project root:

```bash
./setup.sh    # install all dependencies
./start.sh    # start backend and frontend
```

### Using the Web Interface

1. Open `http://localhost:5173` and sign in with Google.
2. Navigate to **Live Session** for a full clinical encounter (audio + video + photos).
3. Navigate to **Quick Consult** for an audio-only clinical question.
4. Use the **Start Session** button to begin, speak naturally, and click **End Session** when done.
5. Say "Minerva, any thoughts?" during the session for AI analysis.
6. View completed sessions with SOAP notes on the **Dashboard**.
7. Check the **Audit Trail** page for user activity logs.

### Using the Hardware Device

The device supports two modes (set via `WAKE_WORD_BASED` in `hardware/main.py`):

**Always-on mode** (default, for Pi Zero W):
1. Power on the Pi Zero — a clinical session starts automatically.
2. Speak naturally; the device streams audio + video to the backend.
3. Press `Ctrl+C` (or power off) to end the session and generate the SOAP note.

**Wake word mode** (requires Pi Zero 2W+ with 64-bit OS):
1. Power on the Pi Zero with the device attached.
2. Say **"Minerva New Session"** to start a clinical session (audio + video).
3. Say **"Minerva Capture Photo"** to capture an image during the session.
4. Say **"Minerva End Session"** to end and generate the summary.
5. Say **"Minerva New Question"** for a quick audio-only consult.
6. Say **"Minerva End Question"** to end the quick consult.

Sessions created from the hardware device are tagged with a **Device** badge in the dashboard, while browser sessions show a **Web** badge.

---

## Running Tests

```bash
cd backend
source .venv/bin/activate

# MongoDB Atlas integration
python -m pytest tests/test_db_integration.py -v -s

# EHRbase integration
python -m pytest tests/test_ehrbase_integration.py -v -s

# Twilio notification agent
TEST_RECIPIENT_PHONE=+1xxxxxxxxxx python -m pytest tests/test_notification_agent.py -v -s

# Hardware tests (from hardware directory)
cd ../hardware
python -m pytest tests/ -v
```

---

## Deployment

### Cloud Deployment

Both backend and frontend have GitHub Actions workflows for CI/CD:

- **Backend**: Builds a Docker image, pushes to Google Artifact Registry, and deploys to Cloud Run.
- **Frontend**: Builds the React app and deploys to Firebase Hosting.

Workflows trigger on pushes to `main` and can also be triggered manually via `workflow_dispatch`.

See [GITHUB_ACTIONS_DEPLOYMENT.md](GITHUB_ACTIONS_DEPLOYMENT.md) for GitHub secrets setup and [CLOUD_DEPLOYMENT.md](CLOUD_DEPLOYMENT.md) for GCP configuration.

---

## Key Design Decisions

- **Gemini stays silent by default** — only responds when directly addressed or when a safety-critical finding is detected. This prevents the AI from talking over the clinician or patient.
- **Native audio model** (`gemini-live-2.5-flash-native-audio`) — single model handles speech-to-speech without a separate STT/TTS pipeline, reducing latency. Proactive Audio distinguishes clinician-to-patient speech from clinician-to-Minerva speech at the model level.
- **Hardware authenticates via API key**, users via Google ID token — keeps the Pi Zero deployment simple without requiring OAuth flows on the device.
- **Google ADK agents** handle post-session tasks (summarization, OpenEHR sync, notifications) — each agent reasons about its domain independently with transparent reasoning traces.
- **Priority-based notifications** — the notification agent routes messages via WhatsApp (routine), SMS (time-sensitive), or voice call (critical) based on clinical urgency inferred from context.
- **Medical-only responses** — both the Live Clinical Agent and Quick Consult Agent are constrained to medical topics only, refusing non-clinical queries.
- **Bilingual support** — Gemini Live API configured for English and Tamil to reduce inference errors in multilingual clinical settings.

---

## Why a Wearable Device?

A phone is not practical during an emergency. This is a design decision grounded in real observations from emergency floors and frontline clinics.

- **Hands are occupied.** Emergency staff are performing CPR, holding gauze on a wound, stabilizing a patient, inserting IVs. They cannot pick up a phone, hold it in position, unlock it, or type a single word. Every second spent interacting with a screen is a second not spent on the patient.
- **Typing is too slow.** Even voice-to-text on a phone requires holding the device, tapping a mic button, and visually confirming the transcription. In a fast-moving clinical setting with multiple patients, this overhead compounds into minutes of lost time per encounter.
- **Positioning a phone is impractical.** For the camera to capture clinical observations (wounds, rashes, vitals monitors), a phone must be held steady at the right angle. This requires a free hand and deliberate effort — both unavailable during active patient care.
- **Context switching breaks clinical flow.** Switching attention between a patient and a phone screen disrupts the clinician's focus. Studies show that interruptions during clinical tasks increase error rates. A voice-controlled wearable eliminates this context switch entirely.
- **A wearable device changes the interaction model.** With Minerva mounted on spectacles, the clinician speaks naturally — observations, commands, and AI queries are all voice-driven. The camera captures what the clinician sees without any manual intervention. Documentation happens passively as a byproduct of doing clinical work, not as a separate task.

The web interface exists as a complementary access point — not a replacement. Clinicians can review sessions, view SOAP notes, and manage records from their phone or desktop when they are not in an active encounter. The device handles the high-pressure, hands-busy moments; the web app handles everything else. This is a holistic solution designed from observations and insights gathered from the clinical floor.

---

## License

This project was built for a hackathon demonstration. Not intended for production clinical use without proper regulatory compliance (HIPAA, medical device regulations).
