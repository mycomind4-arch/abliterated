#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then echo "Python 3 was not found."; exit 1; fi
"$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)' || { echo "Python 3.10+ is required."; exit 1; }
if [ ! -d .venv ]; then "$PYTHON_BIN" -m venv .venv; fi
source .venv/bin/activate
python -m pip install --disable-pip-version-check -r requirements.txt
if [ -z "${REALESRGAN_BIN:-}" ]; then
  FOUND="$(find "$PWD/runtime/realesrgan" -type f -name 'realesrgan-ncnn-vulkan' -print -quit 2>/dev/null || true)"
  [ -z "$FOUND" ] || export REALESRGAN_BIN="$FOUND"
fi
if [ -z "${WAIFU2X_BIN:-}" ]; then
  FOUND="$(find "$PWD/runtime/waifu2x" -type f -name 'waifu2x-ncnn-vulkan' -print -quit 2>/dev/null || true)"
  [ -z "$FOUND" ] || export WAIFU2X_BIN="$FOUND"
fi
export HOST=127.0.0.1 PORT=8765
echo "Abliterated Image Studio: http://$HOST:$PORT"
exec python -m uvicorn backend.main:app --host "$HOST" --port "$PORT"
