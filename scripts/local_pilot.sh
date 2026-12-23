#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/backend/.venv311/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  printf 'BLOCKED | Install the repository backend environment at backend/.venv311 first.\n' >&2
  exit 2
fi
exec "$PYTHON" "$ROOT/scripts/local_pilot.py" "${1:-ready}"
