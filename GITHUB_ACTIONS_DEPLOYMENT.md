# Minerva — GitHub Actions Deployment

Pushes to `main` automatically deploy:
- Changes in `backend/` → Cloud Run
- Changes in `frontend/` → Firebase Hosting

Workflow files are at `.github/workflows/`.

---

## GitHub Secrets Setup

Go to your repo → **Settings → Secrets and variables → Actions → New repository secret**.

### Backend secrets

| Secret | Value |
|--------|-------|
| `GCP_SA_KEY` | Service account JSON key (see below) |
| `GCP_PROJECT_ID` | `marine-bebop-489917-t1` |
| `GCS_BUCKET` | Your GCS bucket name |
| `MONGODB_URI` | Your Atlas connection string |
| `TWILIO_ACCOUNT_SID` | Twilio account SID |
| `TWILIO_AUTH_TOKEN` | Twilio auth token |
| `TWILIO_WHATSAPP_FROM` | Twilio WhatsApp number |
| `API_KEY` | Hardware device API key |
| `ALLOWED_ORIGINS` | `https://marine-bebop-489917-t1.web.app` |

### Frontend secrets

| Secret | Value |
|--------|-------|
| `FIREBASE_SERVICE_ACCOUNT` | Firebase service account JSON (see below) |
| `VITE_API_BASE_URL` | Your Cloud Run URL (e.g. `https://minerva-backend-xxx-uc.a.run.app`) |
| `VITE_WS_BASE_URL` | Same URL with `wss://` prefix |
| `VITE_FIREBASE_API_KEY` | Firebase API key |
| `VITE_FIREBASE_AUTH_DOMAIN` | `marine-bebop-489917-t1.firebaseapp.com` |
| `VITE_FIREBASE_PROJECT_ID` | `marine-bebop-489917-t1` |
| `VITE_FIREBASE_APP_ID` | Your Firebase App ID |

---

## Create the GCP Service Account Key (`GCP_SA_KEY`)

```bash
# Create the service account
gcloud iam service-accounts create github-actions \
  --display-name="GitHub Actions"

# Grant required roles
SA="github-actions@YOUR_PROJECT_ID.iam.gserviceaccount.com"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:$SA" --role="roles/run.admin"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:$SA" --role="roles/storage.admin"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:$SA" --role="roles/artifactregistry.writer"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:$SA" --role="roles/iam.serviceAccountUser"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:$SA" --role="roles/cloudbuild.builds.editor"

# Download the key
gcloud iam service-accounts keys create /tmp/gcp-key.json \
  --iam-account=$SA

# Print the JSON — paste this as the GCP_SA_KEY secret
cat /tmp/gcp-key.json

# Clean up
rm /tmp/gcp-key.json
```

---

## Create the Firebase Service Account Key (`FIREBASE_SERVICE_ACCOUNT`)

1. Go to Firebase Console → Project Settings → Service accounts
2. Click **Generate new private key**
3. Download the JSON file
4. Paste the entire JSON content as the `FIREBASE_SERVICE_ACCOUNT` secret

---

## How it works

### Backend workflow (`.github/workflows/deploy-backend.yml`)

Triggers on push to `main` when files under `backend/` change:
1. Builds a Docker image tagged with the commit SHA
2. Pushes to Artifact Registry
3. Deploys to Cloud Run with all env vars from GitHub secrets

### Frontend workflow (`.github/workflows/deploy-frontend.yml`)

Triggers on push to `main` when files under `frontend/` change:
1. Installs dependencies (`npm ci`)
2. Builds with Vite, injecting `VITE_*` secrets as env vars
3. Deploys the `dist/` folder to Firebase Hosting

---

## Manual trigger

To trigger a deploy without a code change (e.g. after updating secrets):

```bash
# Trigger backend deploy
git commit --allow-empty -m "chore: trigger backend deploy" && git push

# Or use GitHub CLI
gh workflow run deploy-backend.yml
gh workflow run deploy-frontend.yml
```

---

## Notes

- `env.yaml` (used for manual deploys) and GitHub secrets must be kept in sync
- `env.yaml` must NOT contain `VITE_*` variables — those are frontend-only
- `frontend/.env.production` is used for local builds only; GitHub Actions injects vars directly
- Never commit `env.yaml`, `frontend/.env.production`, or any service account JSON to git — add them to `.gitignore`
