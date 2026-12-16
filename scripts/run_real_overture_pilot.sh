#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export LEADMAP_REAL_OVERTURE_PILOT=1
export OVERTURE_ENABLED=true
export OVERTURE_RELEASE="${OVERTURE_RELEASE:-2026-11-18.0}"
export OVERTURE_QUERY_TIMEOUT_SECONDS="${OVERTURE_QUERY_TIMEOUT_SECONDS:-45}"
export SCAN_TIMEOUT_SECONDS="${SCAN_TIMEOUT_SECONDS:-1800}"

exec "$ROOT/scripts/verify_local.sh"
