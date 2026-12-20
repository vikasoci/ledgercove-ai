#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ] || [ ! -f web/dist/index.html ]; then
  echo "Run the initial setup in README.md first."
  exit 1
fi
echo "LedgerCove will be available at http://127.0.0.1:8765"
exec .venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8765 --no-access-log
