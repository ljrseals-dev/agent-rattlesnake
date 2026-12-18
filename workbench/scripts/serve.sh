#!/usr/bin/env bash
# Serve the WYSIWYG workbench locally (no build step required).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${1:-8765}"
echo "Serving Agent Debug Workbench at http://localhost:${PORT}"
echo "Open http://localhost:${PORT}/js/index.html"
cd "$ROOT"
if command -v python3 >/dev/null 2>&1; then
  exec python3 -m http.server "$PORT"
elif command -v python >/dev/null 2>&1; then
  exec python -m SimpleHTTPServer "$PORT"
else
  echo "Python not found. Open js/index.html directly in a browser."
  exit 1
fi
