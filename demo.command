#!/bin/bash
# Start a local model service if the user's own Ollama is not running.
set -euo pipefail
cd "$(dirname "$0")"
export OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_NO_CLOUD=1
command -v ollama >/dev/null || { echo 'Install Ollama and qwen3.5:4b first. See README.md.'; exit 1; }
if ! curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
  ollama serve &
  model_pid=$!
  trap 'kill "$model_pid" 2>/dev/null || true' EXIT
  for i in {1..30}; do
    if curl --noproxy '*' -fsS --max-time 1 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then break; fi
    sleep 1
  done
fi
if ! ollama show qwen3.5:4b >/dev/null 2>&1; then
  echo 'Start Ollama, run ollama pull qwen3.5:4b, then launch this script again.'
  exit 1
fi
echo 'Select Qwen3.5 4B under the design brief and click Generate model.'
./start.command
