#!/usr/bin/env bash
# =============================================================
# Upload the minerva_encounter OPT template to EHRbase
# Run from the backend/ directory: bash scripts/upload_template.sh
# =============================================================

set -e

EHRBASE_URL="${EHRBASE_URL:-https://sandkiste.ehrbase.org/ehrbase/rest/openehr/v1}"
TEMPLATE_FILE="openehr/templates/minerva_encounter.opt"
TEMPLATE_ID="minerva_encounter"

# Optional basic auth — set EHRBASE_USERNAME and EHRBASE_PASSWORD env vars if required
AUTH_ARGS=()
if [ -n "${EHRBASE_USERNAME}" ]; then
  AUTH_ARGS=(-u "${EHRBASE_USERNAME}:${EHRBASE_PASSWORD}")
fi

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

info()  { echo -e "${GREEN}[upload_template]${NC} $1"; }
warn()  { echo -e "${YELLOW}[upload_template]${NC} $1"; }
error() { echo -e "${RED}[upload_template]${NC} $1"; }

if [ ! -f "$TEMPLATE_FILE" ]; then
  error "OPT file not found: $TEMPLATE_FILE"
  error "Run this script from the backend/ directory."
  exit 1
fi

info "Checking EHRbase at $EHRBASE_URL ..."
STATUS=$(curl -s -o /dev/null -w "%{http_code}" "${AUTH_ARGS[@]}" "$EHRBASE_URL/definition/template/adl1.4" 2>/dev/null)
STATUS="${STATUS:-000}"
if [ "$STATUS" != "200" ]; then
  error "EHRbase not reachable (HTTP $STATUS). Check URL and credentials."
  exit 1
fi
info "EHRbase is reachable."

# Check if template already exists
EXISTING=$(curl -s "${AUTH_ARGS[@]}" "$EHRBASE_URL/definition/template/adl1.4" | grep -o "\"$TEMPLATE_ID\"" | head -1 || true)
if [ -n "$EXISTING" ]; then
  warn "Template '$TEMPLATE_ID' already exists — skipping upload."
  exit 0
fi

# Upload
info "Uploading template: $TEMPLATE_ID ..."
HTTP_CODE=$(curl -s -o /tmp/ehrbase_upload_response.txt -w "%{http_code}" \
  "${AUTH_ARGS[@]}" \
  -X POST \
  "$EHRBASE_URL/definition/template/adl1.4" \
  -H "Content-Type: application/xml" \
  --data-binary @"$TEMPLATE_FILE")

if [ "$HTTP_CODE" = "201" ] || [ "$HTTP_CODE" = "200" ]; then
  info "Template uploaded successfully (HTTP $HTTP_CODE)."
else
  error "Upload failed (HTTP $HTTP_CODE)."
  error "Response: $(cat /tmp/ehrbase_upload_response.txt)"
  exit 1
fi
