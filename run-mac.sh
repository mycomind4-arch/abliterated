#!/bin/bash
set -e
cd "$(dirname "$0")"
PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! "$PYTHON_BIN" -c 'import fastapi, uvicorn, PIL' >/dev/null 2>&1; then
  "$PYTHON_BIN" -m venv .venv
  source .venv/bin/activate
  python -m pip install --upgrade pip
  pip install -r requirements.txt
else
  echo "Using existing Python environment."
fi
if [ -f .venv/bin/activate ]; then source .venv/bin/activate; fi
export HOST=127.0.0.1
export PORT=8765
exec python -m uvicorn backend.main:app --host "$HOST" --port "$PORT"
