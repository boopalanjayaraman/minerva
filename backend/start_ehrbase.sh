#!/usr/bin/env bash
# =============================================================
# Upload OPT template to EHRbase sandbox
# Run from the backend/ directory: bash start_ehrbase.sh
# =============================================================

set -e

GREEN='\033[0;32m'
NC='\033[0m'

info() { echo -e "${GREEN}[ehrbase]${NC} $1"; }

info "Uploading OPT template to EHRbase sandbox..."
bash scripts/upload_template.sh

echo ""
info "EHRbase sandbox: https://sandkiste.ehrbase.org/ehrbase/swagger-ui/index.html"
info "Template list:   curl https://sandkiste.ehrbase.org/ehrbase/rest/openehr/v1/definition/template/adl1.4"
