# Run Backend

## 1. Setup

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in your keys
```

## 2. Start MongoDB

```bash
docker compose up -d
```

## 3. Upload OPT Template to EHRbase Sandbox (one-time)

EHRbase runs on the public sandbox at https://sandkiste.ehrbase.org — no local Docker needed.

Upload the template (the backend also does this automatically at startup):

```bash
bash scripts/upload_template.sh
```

If the sandbox requires credentials, set these before running:

```bash
export EHRBASE_USERNAME=your-username
export EHRBASE_PASSWORD=your-password
bash scripts/upload_template.sh
```

Verify the template is present:

```bash
curl https://sandkiste.ehrbase.org/ehrbase/rest/openehr/v1/definition/template/adl1.4
# Returns JSON list including "minerva_encounter"
```

## 4. Generate Hardware API Key (once per device)

```bash
python scripts/create_device_key.py
# Copy hash → DEVICE_API_KEY_HASH in .env
# Copy raw key → hardware device config
```

## 5. Run Backend

```bash
uvicorn src.main:app --reload --port 8000
```

## 6. Health Check

```bash
curl http://localhost:8000/health
```

## 7. Stop

```bash
docker compose down   # MongoDB only
```
