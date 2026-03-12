# Minerva — Google Cloud Deployment Guide

## Architecture

Two separate services, deployed independently:

| Service | Target | Notes |
|---------|--------|-------|
| Backend (FastAPI) | Google Cloud Run | Dockerfile already exists |
| Frontend (React/Vite) | Firebase Hosting | Uses Firebase Auth already |

---

## Prerequisites

```bash
# Install Google Cloud CLI
brew install google-cloud-sdk   # macOS

# Install Firebase CLI (pick one)
npm install -g firebase-tools   # may need prefix fix on macOS — see note below
# OR: brew install firebase-cli
# OR: use npx firebase-tools <command> without installing

# Authenticate
gcloud auth login
firebase login

# Set your project
gcloud config set project YOUR_PROJECT_ID
```

Enable required GCP APIs:

```bash
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  aiplatform.googleapis.com \
  storage.googleapis.com
```

Create an Artifact Registry repository (one-time):

```bash
gcloud artifacts repositories create minerva \
  --repository-format=docker \
  --location=us-central1
```

---

## Backend → Cloud Run

The `backend/Dockerfile` is already Cloud Run-ready (port 8080, uvicorn).

### Build and deploy

```bash
# Build and push image
gcloud builds submit ./backend \
  --tag us-central1-docker.pkg.dev/YOUR_PROJECT_ID/minerva/backend:latest

# Deploy to Cloud Run
gcloud run deploy minerva-backend \
  --image us-central1-docker.pkg.dev/YOUR_PROJECT_ID/minerva/backend:latest \
  --region us-central1 \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --min-instances 1 \
  --env-vars-file env.yaml
```

For sensitive values (API keys, passwords), use Secret Manager instead of env vars:

```bash
# Store a secret
echo -n "your-twilio-auth-token" | gcloud secrets create TWILIO_AUTH_TOKEN --data-file=-

# Grant Cloud Run access
gcloud secrets add-iam-policy-binding TWILIO_AUTH_TOKEN \
  --member="serviceAccount:YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

# Reference in deploy command
--set-secrets "TWILIO_AUTH_TOKEN=TWILIO_AUTH_TOKEN:latest"
```

### Cloud Run service account IAM roles

```bash
# Get your compute service account
SA="YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:$SA" --role="roles/aiplatform.user"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:$SA" --role="roles/storage.objectAdmin"
```

### Required backend environment variables

| Variable | Description |
|----------|-------------|
| `GOOGLE_CLOUD_PROJECT` | GCP project ID |
| `GCP_LIVE_LOCATION` | `us-central1` |
| `GEMINI_LIVE_MODEL` | `gemini-live-2.5-flash-native-audio` |
| `GEMINI_FLASH_MODEL` | `gemini-2.0-flash` |
| `GCS_BUCKET` | GCS bucket name for photo/video storage |
| `MONGODB_URL` | MongoDB Atlas connection string |
| `FIREBASE_PROJECT_ID` | Firebase project ID (for token verification) |
| `TWILIO_ACCOUNT_SID` | Twilio account SID |
| `TWILIO_AUTH_TOKEN` | Twilio auth token |
| `TWILIO_WHATSAPP_FROM` | Twilio WhatsApp sender number |
| `EHRBASE_URL` | EHRbase URL (optional — skip for demo) |
| `API_KEY` | Hardware device API key |

---

## Frontend → Firebase Hosting

Since Minerva already uses Firebase Auth, Firebase Hosting is the natural fit.

> **macOS `npm install -g` permission error?** Fix with:
> ```bash
> mkdir -p ~/.npm-global
> npm config set prefix ~/.npm-global
> echo 'export PATH="$HOME/.npm-global/bin:$PATH"' >> ~/.zshrc
> source ~/.zshrc
> npm install -g firebase-tools
> ```
> Or skip the install entirely and prefix every command with `npx`: `npx firebase-tools login`, `npx firebase-tools deploy`, etc.

### One-time setup

```bash
cd frontend
firebase init hosting
# → Public directory: dist
# → Single-page app (rewrite all URLs to /index.html): Yes
# → Automatic builds with GitHub Actions: No (optional)
```

### Set production environment

Create `frontend/.env.production`:

```env
VITE_API_BASE_URL=https://minerva-backend-xxxx-uc.a.run.app
VITE_WS_BASE_URL=wss://minerva-backend-xxxx-uc.a.run.app
VITE_FIREBASE_API_KEY=your-firebase-api-key
VITE_FIREBASE_AUTH_DOMAIN=your-project.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=your-project-id
VITE_FIREBASE_APP_ID=your-app-id
```

Replace `VITE_API_URL` with the Cloud Run URL from the backend deploy step.

Fetch it any time with 

gcloud run services describe minerva-backend \
  --region us-central1 \
  --format="value(status.url)"



### Build and deploy

```bash
cd frontend
npm run build
firebase deploy --only hosting
```

Firebase will print the live URL: `https://YOUR_PROJECT_ID.web.app`

---

## Subsequent deploys

**Backend** (after code changes):

```bash
gcloud builds submit ./backend \
  --tag us-central1-docker.pkg.dev/YOUR_PROJECT_ID/minerva/backend:latest

gcloud run deploy minerva-backend \
  --image us-central1-docker.pkg.dev/YOUR_PROJECT_ID/minerva/backend:latest \
  --region us-central1 \
  --env-vars-file env.yaml
```

**Frontend** (after code changes):

```bash
cd frontend && npm run build && firebase deploy --only hosting
```

---

## MongoDB

Use **MongoDB Atlas** (not local Docker) for Cloud Run. Atlas free tier (M0) is sufficient for a hackathon demo.

1. Create a free cluster at [cloud.mongodb.com](https://cloud.mongodb.com)
2. Under **Network Access → IP Access List**, add `0.0.0.0/0` (allow all IPs) for Cloud Run compatibility
   - Confirm the entry shows status **Active** (not "Pending") before deploying
   - If it shows "Pending", wait a minute and retry the deploy
3. Under **Database Access**, confirm the DB user has **read/write** access to the `minerva` database
4. Copy the connection string into `MONGODB_URI` in `env.yaml` — remove `?appName=Cluster0` if present:
   ```
   mongodb+srv://user:password@cluster0.xxxxx.mongodb.net/minerva?retryWrites=true&w=majority
   ```

---

## GCS Bucket

```bash
# Create bucket
gsutil mb -l us-central1 gs://YOUR_BUCKET_NAME

# Allow public read (for photo/video URLs served directly to the browser)
gsutil iam ch allUsers:objectViewer gs://YOUR_BUCKET_NAME
```

---

## CORS for Cloud Run (if needed)

If the browser blocks WebSocket or API calls, add a CORS origin for the Firebase Hosting URL in your backend config.
