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

## 3. Start EHRbase (optional)

```bash
docker compose -f docker-compose.openehr.yml up -d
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
docker compose down                          # MongoDB
docker compose -f docker-compose.openehr.yml down   # EHRbase
```
