#!/usr/bin/env bash
# Serve the exception-desk demo page on :8766 (allowlisted on the widget).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PORT="${PORT:-8766}"
echo "Delivery Exception Desk demo → http://127.0.0.1:${PORT}/exception-desk.html"
echo "Requires Tamtree API on :8000 with TAMTREE_WIDGET_BUNDLE set (see README)."
cd "$HERE"
exec python3 -m http.server "$PORT"
