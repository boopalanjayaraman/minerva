# Minerva

Healthcare AI co-pilot — hands-free, voice-driven clinical assistant for frontline workers.

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- A Google Cloud / Firebase project
- MongoDB Atlas cluster
- Twilio account (WhatsApp sandbox + purchased number for SMS/voice)

---

## 1. Firebase Setup (required for Google Sign-In)

1. Go to [console.firebase.google.com](https://console.firebase.google.com) and open your project (or create one linked to your GCP project).
2. **Project Settings** (gear icon) → **General** tab → scroll to **Your apps**.
3. If no web app exists, click **Add app → Web**, give it a name, and register it.
4. Copy the `firebaseConfig` values shown.
5. Go to **Authentication → Sign-in method** → click **Google** → toggle **Enable** → click **Save**.
6. Copy the values into `frontend/.env` (create from `frontend/.env.example`):

```
VITE_FIREBASE_API_KEY=<apiKey>
VITE_FIREBASE_AUTH_DOMAIN=<authDomain>   # typically <project-id>.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=<projectId>
VITE_FIREBASE_APP_ID=<appId>
```

---

## 2. Backend Setup

```bash
cd backend
cp .env.example .env      # then fill in all values
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Key variables in `backend/.env`:

| Variable | Description |
|---|---|
| `GCP_PROJECT` | GCP project ID |
| `GOOGLE_CLIENT_ID` | OAuth client ID (from GCP → APIs & Services → Credentials) |
| `MONGODB_URI` | MongoDB Atlas connection string |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` | From Twilio console |
| `TWILIO_WHATSAPP_FROM` | WhatsApp sandbox sender (e.g. `whatsapp:+14155238886`) |
| `TWILIO_PHONE_FROM` | Purchased Twilio number for SMS/voice (E.164) |
| `DEVICE_API_KEY_HASH` | Run `python scripts/create_device_key.py` to generate |
| `EHRBASE_URL` / `EHRBASE_USERNAME` / `EHRBASE_PASSWORD` | EHRbase sandbox credentials |

Start the backend:

```bash
uvicorn src.main:app --reload --port 8000
```

---

## 3. Frontend Setup

```bash
cd frontend
cp .env.example .env      # then fill in Firebase values (see step 1)
npm install
npm run dev               # starts on http://localhost:5173
```

---

## 4. Hardware (Raspberry Pi Zero 2W)

1. Generate a device API key:
   ```bash
   cd backend
   python scripts/create_device_key.py
   ```
2. Copy the **raw key** into `hardware/config.py`.
3. The **bcrypt hash** is already written to `backend/.env` as `DEVICE_API_KEY_HASH`.

---

## 5. Running Tests

```bash
cd backend

# MongoDB Atlas integration
python -m pytest tests/test_db_integration.py -v -s

# EHRbase integration
python -m pytest tests/test_ehrbase_integration.py -v -s

# Twilio notification agent (requires TEST_RECIPIENT_PHONE env var)
TEST_RECIPIENT_PHONE=+1xxxxxxxxxx python -m pytest tests/test_notification_agent.py -v -s
```
