from __future__ import annotations
import os, shutil, subprocess, tempfile, uuid
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(tempfile.gettempdir()) / "abliterated-image-studio"
DATA.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD = 20 * 1024 * 1024
ALLOWED = {".png", ".jpg", ".jpeg", ".webp"}

app = FastAPI(title="Abliterated Image Studio", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:8765", "http://localhost:8765"], allow_methods=["*"], allow_headers=["*"])

def find_bin(env_name: str, fallback: str) -> str | None:
    candidate = os.getenv(env_name)
    if candidate and Path(candidate).is_file():
        return candidate
    return shutil.which(candidate or fallback)

def comfy_url() -> str:
    return os.getenv("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")

def capabilities():
    real = find_bin("REALESRGAN_BIN", "realesrgan-ncnn-vulkan")
    waifu = find_bin("WAIFU2X_BIN", "waifu2x-ncnn-vulkan")
    return {
        "realesrgan": {"available": bool(real), "binary": real, "description": "AI upscaling; best first test for photos and general artwork."},
        "waifu2x": {"available": bool(waifu), "binary": waifu, "description": "Upscaling and denoising; especially useful for anime and illustration."},
        "comfyui": {"available": False, "url": comfy_url(), "description": "External diffusion engine for image-to-image and inpainting. Connection is checked separately."},
        "limits": {"max_upload_mb": MAX_UPLOAD // (1024*1024), "recommended_start": "2x upscale, source image under 2048 px on the longest side."}
    }

@app.get("/api/health")
def health():
    return {"ok": True, "app": "Abliterated Image Studio", "version": "0.1.0"}

@app.get("/api/capabilities")
def get_capabilities():
    return capabilities()

@app.get("/api/comfyui")
def check_comfyui():
    import urllib.request
    try:
        with urllib.request.urlopen(comfy_url() + "/system_stats", timeout=2) as response:
            return {"connected": response.status == 200, "url": comfy_url()}
    except Exception:
        return {"connected": False, "url": comfy_url(), "message": "ComfyUI did not respond. Start it locally and check COMFYUI_URL."}

async def save_upload(file: UploadFile) -> Path:
    ext = Path(file.filename or "image.png").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(400, "Use PNG, JPG, JPEG, or WEBP.")
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, f"Upload exceeds {MAX_UPLOAD // (1024*1024)} MB.")
    try:
        image = Image.open(__import__("io").BytesIO(data))
        image.verify()
    except Exception:
        raise HTTPException(400, "The uploaded file is not a valid image.")
    path = DATA / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(data)
    return path

@app.post("/api/upscale")
async def upscale(file: UploadFile = File(...), engine: Literal["realesrgan", "waifu2x"] = Form("realesrgan"), scale: Literal[2, 4] = Form(2)):
    source = await save_upload(file)
    output = DATA / f"{source.stem}-upscaled-{scale}x.png"
    caps = capabilities()
    selected = caps[engine]
    if not selected["available"]:
        source.unlink(missing_ok=True)
        raise HTTPException(503, f"{engine} is not installed. Install its command-line runtime and put it on PATH, or set its environment variable.")
    binary = selected["binary"]
    if engine == "realesrgan":
        args = [binary, "-i", str(source), "-o", str(output), "-n", "realesrgan-x4plus", "-s", str(scale), "-f", "png"]
    else:
        args = [binary, "-i", str(source), "-o", str(output), "-n", "2", "-s", str(scale), "-f", "png"]
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=900, check=False)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Upscaling exceeded the 15-minute time limit.")
    if result.returncode != 0 or not output.exists():
        detail = (result.stderr or result.stdout or "The upscaler returned no output.")[-1200:]
        raise HTTPException(500, f"Upscaling failed: {detail}")
    return {"job_id": source.stem, "filename": output.name, "download": f"/api/output/{output.name}"}

@app.get("/api/output/{filename}")
def get_output(filename: str):
    if Path(filename).name != filename:
        raise HTTPException(400, "Invalid filename.")
    path = DATA / filename
    if not path.is_file():
        raise HTTPException(404, "Output not found.")
    return FileResponse(path, filename=filename, media_type="image/png")

app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
