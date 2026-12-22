#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  python3.11 -m venv .venv
fi
if [[ ! -f .venv/.installed || requirements.txt -nt .venv/.installed ]]; then
  .venv/bin/python -m pip install -r requirements.txt
  touch .venv/.installed
fi
if [[ ! -f web/dist/index.html || web/package-lock.json -nt web/dist/index.html || -n "$(find web/src -newer web/dist/index.html -print -quit)" ]]; then
  (cd web && npm ci && npm run build)
fi
echo "Open http://127.0.0.1:8175 in your browser. Press Ctrl+C to stop."
exec .venv/bin/python -m uvicorn pinform.api:app --host 127.0.0.1 --port 8175
