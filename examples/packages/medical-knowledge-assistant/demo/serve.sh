#!/usr/bin/env bash
# Serve the medical-desk demo page on :8767 (allowlisted on the widget).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PORT="${PORT:-8767}"
echo "Clinical Desk demo → http://127.0.0.1:${PORT}/medical-desk.html"
echo "Requires the Tamtree API on :8000 and a Temporal worker running (make worker)."
cd "$HERE"
exec python3 -m http.server "$PORT"
