#!/usr/bin/env bash
# Serve the checklist-desk demo page on :8767 (allowlisted on the widget).
# Same port/pattern as medical-knowledge-assistant's demo — only one of the
# two demo servers can hold :8767 at a time, so stop that one first if it's
# still running (`lsof -nP -iTCP:8767 -sTCP:LISTEN`).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PORT="${PORT:-8767}"
echo "Checklist Desk demo → http://127.0.0.1:${PORT}/checklist-desk.html"
echo "Requires the Tamtree API on :8000 and a Temporal worker running (make worker)."
cd "$HERE"
exec python3 -m http.server "$PORT"
