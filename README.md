# Abliterated Image Studio

A local-first image enhancement and diffusion-workflow interface for macOS, including older Intel Macs.

## Features

- Local browser UI; files are processed on your machine.
- Real-ESRGAN NCNN Vulkan and waifu2x NCNN Vulkan CLI adapters for 2x/4x upscaling.
- ComfyUI connection check, image upload, API workflow submission, progress polling, and generated-image preview/download.
- Optional workflow node overrides for positive/negative prompt text, source image, inpaint mask, and KSampler denoise.
- PNG/JPG/WEBP input validation, 20 MB upload cap, subprocess timeout, and temporary processing storage.

## Hardware reality

The interface is lightweight. AI model inference is not. For a 2015 Intel MacBook Pro with 8 GB RAM:
- Try 2x upscaling first and keep source images modest in size.
- NCNN Vulkan availability depends on the exact binary, macOS version, and graphics driver; if it fails, use a CPU-capable build.
- Diffusion editing through ComfyUI may be extremely slow or fail from memory pressure. Use small SD 1.5-class workflows and low resolutions. Modern large diffusion models are not realistic on this machine.
- No model weights are bundled or automatically downloaded.

## Install and run

Requires Python 3.10+ and macOS. From the repository directory:

```bash
chmod +x run-mac.sh
./run-mac.sh
```

Open http://127.0.0.1:8765.

The launcher creates a local virtual environment and installs the Python dependencies when needed. You can override the interpreter with `PYTHON_BIN=/path/to/python3 ./run-mac.sh`.

## Optional upscalers

Install the compatible command-line binary and put it on PATH, or set:
- `REALESRGAN_BIN=/absolute/path/to/realesrgan-ncnn-vulkan`
- `WAIFU2X_BIN=/absolute/path/to/waifu2x-ncnn-vulkan`

The app detects installed binaries; it does not download model packs for them.

## ComfyUI editing setup

1. Install and launch ComfyUI separately on this Mac (or another trusted machine on your local network).
2. Set `COMFYUI_URL` if it is not at `http://127.0.0.1:8188`.
3. In ComfyUI, enable Dev mode in Settings and export a workflow using **Save (API Format)**.
4. Paste that JSON into the workflow field or load the JSON file.
5. Optionally enter node IDs for CLIP positive/negative text nodes, source LoadImage node, LoadImageMask node, and KSampler node. The app updates those inputs before queueing.
6. For img2img, use a workflow with LoadImage → VAE Encode → KSampler → VAE Decode → SaveImage. For inpainting, use an appropriate mask-aware workflow with LoadImageMask and the required inpaint conditioning nodes.
7. Queue it. The app polls ComfyUI and displays returned SaveImage outputs.

Node IDs and input names vary by workflow. Leave overrides blank to run the workflow exactly as exported. The app does not pretend to install checkpoints, custom nodes, or model weights.

## API

- `GET /api/health`
- `GET /api/capabilities`
- `GET /api/comfyui`
- `POST /api/upscale`
- `POST /api/comfy/upload`
- `POST /api/comfy/queue`
- `GET /api/comfy/history/{prompt_id}`
- `GET /api/comfy/view?filename=...&subfolder=...&type=output`

## Privacy and responsible use

The app binds to localhost by default. ComfyUI receives images only when you explicitly submit a workflow. Use consenting adults and fictional subjects. Do not create sexual imagery of minors or non-consensual intimate imagery of real people.

## Status

Functional local UI, upscaler adapters, and generic ComfyUI API workflow runner. Actual inference requires separately installed engines, model weights, and (where relevant) custom nodes. Hardware-specific inference has not been benchmarked on your Mac yet.

## Install local binaries and model weights (Intel Mac)

The Git repository contains the installer, not third-party binary archives or multi-gigabyte weights. This avoids bloating every clone and respects upstream distribution terms. The installer fetches the official release packages directly into ignored local folders.

```bash
chmod +x download-assets-mac.sh
./download-assets-mac.sh
```

This downloads:
- Real-ESRGAN NCNN Vulkan macOS Intel-compatible package (binary plus included model data).
- waifu2x NCNN Vulkan macOS package (binary plus included model data).

The installer targets x86_64-compatible macOS release packages. Actual Vulkan availability and performance depend on the Mac's macOS version and graphics driver; use the CLI's CPU fallback if available or if Vulkan initialization fails.

### Optional diffusion checkpoint

The SD 1.5 FP16 ComfyUI checkpoint is approximately 2.13 GB. It is not downloaded by default because this 8 GB Intel Mac is a poor diffusion host and disk space is limited. If you still want to experiment:

```bash
./download-assets-mac.sh --include-sd15
```

It is saved under `models/checkpoints/`. Review the model card and CreativeML OpenRAIL-M license before use. The checkpoint alone does not install ComfyUI, custom nodes, VAE files, or an inpainting model.

Downloaded binaries and checkpoints are excluded by `.gitignore` and remain on the local machine. They are not stored in the GitHub repository.
