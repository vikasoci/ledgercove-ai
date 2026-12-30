#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ] || [ ! -f web/dist/index.html ]; then
  echo "Run the initial setup in README.md first."
  exit 1
fi
echo "LedgerCove will be available at http://127.0.0.1:8765"
if [ -x .tools/ollama-bin/ollama ] && ! curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  mkdir -p .local
  HOME="$PWD/.local" OLLAMA_MODELS="$PWD/.models/ollama" OLLAMA_NO_CLOUD=1 OLLAMA_NUM_PARALLEL=1 .tools/ollama-bin/ollama serve >.local/ollama.log 2>&1 &
  model_pid=$!
  trap 'kill "$model_pid" 2>/dev/null || true' EXIT
fi
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8765 --no-access-log
