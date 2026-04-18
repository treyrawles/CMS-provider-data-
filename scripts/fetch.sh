#!/usr/bin/env bash
# Download the CMS National Provider Directory public-use files.
#
# The landing page is https://directory.cms.gov/ and the site serves a
# Bulk Data style manifest plus one .ndjson.zst file per FHIR resource type
# (Practitioner, PractitionerRole, Organization, OrganizationAffiliation,
# Location, HealthcareService, Endpoint, Network, InsurancePlan).
#
# This script is deliberately forgiving: point CMS_NPD_BASE at whatever URL
# the portal is currently redirecting downloads to, or set CMS_NPD_MANIFEST
# to a bulk-data manifest JSON and the script will walk `output[*].url`.
#
# Usage:
#   CMS_NPD_BASE="https://directory.cms.gov/downloads/<release>" bash scripts/fetch.sh
#   CMS_NPD_MANIFEST="https://directory.cms.gov/downloads/<release>/manifest.json" bash scripts/fetch.sh

set -euo pipefail

OUT_DIR="${OUT_DIR:-data/raw}"
mkdir -p "$OUT_DIR"

RESOURCES=(
  Practitioner
  PractitionerRole
  Organization
  OrganizationAffiliation
  Location
  HealthcareService
  Endpoint
  Network
  InsurancePlan
)

download() {
  local url="$1"
  local name
  name="$(basename "$url")"
  echo "==> $name"
  curl -fL --retry 4 --retry-delay 2 --compressed -o "$OUT_DIR/$name" "$url"
}

if [[ -n "${CMS_NPD_MANIFEST:-}" ]]; then
  echo "Using manifest: $CMS_NPD_MANIFEST"
  tmp="$(mktemp)"
  curl -fL --retry 4 --retry-delay 2 -o "$tmp" "$CMS_NPD_MANIFEST"
  # Bulk Data manifest: { output: [ { type, url }, ... ] }
  python3 -c "
import json, sys
m = json.load(open('$tmp'))
for o in m.get('output', []):
    print(o['url'])
" | while read -r url; do download "$url"; done
  rm -f "$tmp"
elif [[ -n "${CMS_NPD_BASE:-}" ]]; then
  echo "Using base URL: $CMS_NPD_BASE"
  for r in "${RESOURCES[@]}"; do
    download "${CMS_NPD_BASE%/}/$r.ndjson.zst" || echo "  (skipped $r)"
  done
else
  cat >&2 <<'EOF'
error: set one of the following, then re-run:

  CMS_NPD_BASE="https://directory.cms.gov/downloads/<release>"   \
      bash scripts/fetch.sh

  CMS_NPD_MANIFEST="https://directory.cms.gov/downloads/<release>/manifest.json" \
      bash scripts/fetch.sh

Tip: open https://directory.cms.gov in a browser, right-click a download
button, "copy link", and use its parent directory as CMS_NPD_BASE.
EOF
  exit 2
fi

echo
echo "Done. Files in $OUT_DIR:"
ls -lh "$OUT_DIR"
