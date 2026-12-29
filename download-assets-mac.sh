#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
RUNTIME="$ROOT/runtime"
mkdir -p "$RUNTIME/realesrgan" "$RUNTIME/waifu2x" "$ROOT/models/checkpoints"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing required command: $1"; exit 1; }; }
need curl
need unzip
need find

echo "[1/3] Downloading Intel-compatible Real-ESRGAN macOS package..."
curl -fL --retry 3 --connect-timeout 20 \
  "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-macos.zip" \
  -o "$TMP/realesrgan.zip"
unzip -oq "$TMP/realesrgan.zip" -d "$RUNTIME/realesrgan"
REAL_BIN="$(find "$RUNTIME/realesrgan" -type f -name 'realesrgan-ncnn-vulkan' -print -quit)"
if [ -z "$REAL_BIN" ]; then echo "Real-ESRGAN binary was not found in the archive."; exit 1; fi
chmod +x "$REAL_BIN"

echo "[2/3] Downloading waifu2x macOS package (includes its model files)..."
curl -fL --retry 3 --connect-timeout 20 \
  "https://github.com/nihui/waifu2x-ncnn-vulkan/releases/download/20250915/waifu2x-ncnn-vulkan-20250915-macos.zip" \
  -o "$TMP/waifu2x.zip"
unzip -oq "$TMP/waifu2x.zip" -d "$RUNTIME/waifu2x"
WAIFU_BIN="$(find "$RUNTIME/waifu2x" -type f -name 'waifu2x-ncnn-vulkan' -print -quit)"
if [ -z "$WAIFU_BIN" ]; then echo "waifu2x binary was not found in the archive."; exit 1; fi
chmod +x "$WAIFU_BIN"

echo "[3/3] Optional Stable Diffusion 1.5 FP16 checkpoint"
if [ "${1:-}" = "--include-sd15" ]; then
  echo "Downloading ~2.13 GB SD 1.5 FP16 checkpoint; ensure sufficient disk space."
  curl -fL --retry 3 --connect-timeout 20 \
    "https://huggingface.co/Comfy-Org/stable-diffusion-1.5/resolve/main/v1-5-pruned-emaonly-fp16.safetensors" \
    -o "$ROOT/models/checkpoints/v1-5-pruned-emaonly-fp16.safetensors"
  echo "Review the model card and license before use: https://huggingface.co/Comfy-Org/stable-diffusion-1.5"
else
  echo "Skipped SD 1.5 checkpoint. Re-run with --include-sd15 to download it."
fi

cat > "$ROOT/runtime/installed-paths.env" <<EOF
REALESRGAN_BIN=$REAL_BIN
WAIFU2X_BIN=$WAIFU_BIN
EOF
echo "Installed local runtimes. These files are intentionally not committed to Git."
echo "Launch with: ./run-mac.sh"
