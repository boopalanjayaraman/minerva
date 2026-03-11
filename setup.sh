#!/usr/bin/env bash
# =============================================================
# Minerva — One-time setup script
# Run once: bash setup.sh
# =============================================================

set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info()  { echo -e "${GREEN}[setup]${NC} $1"; }
warn()  { echo -e "${YELLOW}[setup]${NC} $1"; }

# ── Backend ───────────────────────────────────────────────────
info "Setting up backend..."
cd backend

python3 -m venv .venv
source .venv/bin/activate
pip install --quiet -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  warn ".env created from .env.example — fill in your API keys before running."
else
  info ".env already exists — skipping."
fi

deactivate
cd ..

info "Setup complete. Run:  bash start.sh"
