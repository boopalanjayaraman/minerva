#!/usr/bin/env bash
# =============================================================
# Minerva — Start everything
# Run after setup: bash start.sh
# =============================================================

set -e

GREEN='\033[0;32m'
NC='\033[0m'

info() { echo -e "${GREEN}[start]${NC} $1"; }

# ── MongoDB ───────────────────────────────────────────────────
info "Starting MongoDB..."
docker compose -f backend/docker-compose.yml up -d

# ── EHRbase ───────────────────────────────────────────────────
info "Starting EHRbase (OpenEHR) on http://localhost:8083 ..."
docker compose -f backend/docker-compose.openehr.yml up -d

# ── Frontend ──────────────────────────────────────────────────
info "Starting frontend on http://localhost:3000"
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..
info "Frontend PID: $FRONTEND_PID"

# ── Backend ───────────────────────────────────────────────────
info "Starting backend on http://localhost:8000"
info "Swagger UI → http://localhost:8000/docs"

cd backend
source .venv/bin/activate
uvicorn src.main:app --reload --port 8000
