# Abliterated Image Studio

A local-first image editing and enhancement studio designed for low-resource Macs, including Intel Macs.

## Current implementation

- Local web UI with image preview and drag/drop upload.
- Backend health and capability detection.
- Real-ESRGAN NCNN Vulkan and waifu2x NCNN Vulkan command-line upscaling adapters.
- ComfyUI connection check for image-to-image, inpainting, and outpainting workflows.
- CPU-conscious defaults, file-size limits, subprocess timeouts, and no cloud upload.

## Important hardware note

The app itself is lightweight. AI processing speed depends on the installed model runtime. On a 2015 Intel MacBook Pro with 8 GB RAM, start with 2x upscaling and small images. Diffusion-based editing may be too slow or memory-intensive. The app does not claim that a model is installed merely because its adapter exists.

## Requirements

- macOS 10.15+ (check your Python distribution compatibility)
- Python 3.10+
- Optional: `realesrgan-ncnn-vulkan` or `waifu2x-ncnn-vulkan` on PATH
- Optional: ComfyUI running locally for diffusion image-to-image and inpainting

## Run

```bash
chmod +x run-mac.sh
./run-mac.sh
```

Open http://127.0.0.1:8765.

## Configure optional runtimes

Set environment variables before launching:

- `REALESRGAN_BIN`: path to Real-ESRGAN NCNN Vulkan executable
- `WAIFU2X_BIN`: path to waifu2x NCNN Vulkan executable
- `COMFYUI_URL`: ComfyUI base URL (default `http://127.0.0.1:8188`)

The app checks these tools at runtime. Missing tools are shown as unavailable; no model downloads happen automatically.

## Safety and privacy

Files are processed locally and stored in a temporary working directory during jobs. Use consenting adult subjects and fictional characters. Do not create sexual imagery of minors or non-consensual intimate imagery of real people.

## Project status

Early MVP. The upscaling adapters are implemented; ComfyUI is detected as an external workflow engine, while direct workflow submission and mask editing are planned next. No upstream model weights are bundled.
