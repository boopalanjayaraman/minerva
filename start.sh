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

# ── Backend ───────────────────────────────────────────────────
info "Starting backend on http://localhost:8000"
info "Swagger UI → http://localhost:8000/docs"

cd backend
source .venv/bin/activate
uvicorn src.main:app --reload --port 8000
