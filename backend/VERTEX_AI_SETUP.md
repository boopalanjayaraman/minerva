# Vertex AI Authentication Setup

Minerva uses Vertex AI (instead of an API key) for Gemini Live, summarisation, and the OpenEHR sync agent.
Authentication is handled via **Application Default Credentials (ADC)** — no API key required.

## Local Development

### Step 1 — Install Google Cloud CLI

```bash
# macOS (Homebrew)
brew install --cask google-cloud-sdk
```

Or download from: https://cloud.google.com/sdk/docs/install

### Step 2 — Initialise gcloud (first time only)

```bash
gcloud init
```

Opens a browser → sign in with your Google account → select your GCP project.

### Step 3 — Set Application Default Credentials

```bash
gcloud auth application-default login
```

Opens a browser → sign in → credentials saved to:
`~/.config/gcloud/application_default_credentials.json`

### Step 4 — Verify

```bash
gcloud auth application-default print-access-token
```

If it prints a long token, you're authenticated.

### Step 5 — Set env vars in `.env`

```env
GCP_PROJECT=your-gcp-project-id
GCP_LOCATION=us-central1
```

Remove `GEMINI_API_KEY` if it's still present.

---

## Cloud Run (Production)

No manual auth steps needed. Cloud Run automatically uses the **service account** attached to the revision.

Ensure the service account has the following IAM role:
- `roles/aiplatform.user` — to call Vertex AI / Gemini APIs

---

## Required GCP APIs

Make sure these are enabled in your GCP project:

```bash
gcloud services enable aiplatform.googleapis.com
```
