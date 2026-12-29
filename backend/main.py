from __future__ import annotations
import json, os, shutil, subprocess, tempfile, uuid
from pathlib import Path, PurePosixPath
from typing import Literal
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(tempfile.gettempdir()) / "abliterated-image-studio"
DATA.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD = 20 * 1024 * 1024
ALLOWED = {".png", ".jpg", ".jpeg", ".webp"}
app = FastAPI(title="Abliterated Image Studio", version="0.2.0")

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
        "realesrgan": {"available": bool(real), "binary": real, "description": "General photo and artwork upscaling."},
        "waifu2x": {"available": bool(waifu), "binary": waifu, "description": "Anime and illustration upscaling / denoising."},
        "comfyui": {"available": False, "url": comfy_url(), "description": "Local diffusion workflow engine."},
        "limits": {"max_upload_mb": MAX_UPLOAD // (1024*1024), "recommended_start": "2x upscale; small source images for diffusion."}
    }

def comfy_request(path: str, data: bytes | None = None, content_type: str = "application/json", method: str | None = None):
    req = Request(comfy_url() + path, data=data, headers={"Content-Type": content_type}, method=method)
    try:
        with urlopen(req, timeout=20) as response:
            return response.read(), response.headers.get("Content-Type", "application/octet-stream")
    except HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[-1500:]
        raise HTTPException(e.code, "ComfyUI: " + detail)
    except (URLError, TimeoutError) as e:
        raise HTTPException(503, "Cannot reach ComfyUI at " + comfy_url() + ". " + str(e))

@app.get("/api/health")
def health():
    return {"ok": True, "app": "Abliterated Image Studio", "version": "0.2.0"}

@app.get("/api/capabilities")
def get_capabilities():
    return capabilities()

@app.get("/api/comfyui")
def check_comfyui():
    try:
        body, _ = comfy_request("/system_stats")
        stats = json.loads(body)
        return {"connected": True, "url": comfy_url(), "system": stats}
    except HTTPException as e:
        return {"connected": False, "url": comfy_url(), "message": str(e.detail)}

async def save_upload(file: UploadFile) -> Path:
    ext = Path(file.filename or "image.png").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(400, "Use PNG, JPG, JPEG, or WEBP.")
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Upload exceeds 20 MB.")
    try:
        im = Image.open(__import__("io").BytesIO(data))
        im.verify()
    except Exception:
        raise HTTPException(400, "The uploaded file is not a valid image.")
    path = DATA / (uuid.uuid4().hex + ext)
    path.write_bytes(data)
    return path

@app.post("/api/upscale")
async def upscale(file: UploadFile = File(...), engine: Literal["realesrgan", "waifu2x"] = Form("realesrgan"), scale: Literal[2, 4] = Form(2)):
    source = await save_upload(file)
    output = DATA / f"{source.stem}-upscaled-{scale}x.png"
    selected = capabilities()[engine]
    if not selected["available"]:
        source.unlink(missing_ok=True)
        raise HTTPException(503, f"{engine} is not installed. Install its CLI runtime and put it on PATH, or set its environment variable.")
    binary = selected["binary"]
    args = ([binary, "-i", str(source), "-o", str(output), "-n", "realesrgan-x4plus", "-s", str(scale), "-f", "png"] if engine == "realesrgan"
            else [binary, "-i", str(source), "-o", str(output), "-n", "2", "-s", str(scale), "-f", "png"])
    try:
        result = subprocess.run(args, cwd=str(Path(binary).resolve().parent), capture_output=True, text=True, timeout=900, check=False)
    except subprocess.TimeoutExpired:
        source.unlink(missing_ok=True)
        raise HTTPException(504, "Upscaling exceeded the 15-minute time limit.")
    source.unlink(missing_ok=True)
    if result.returncode != 0 or not output.exists():
        detail = (result.stderr or result.stdout or "No output was created.")[-1200:]
        raise HTTPException(500, "Upscaling failed: " + detail)
    return {"filename": output.name, "download": "/api/output/" + output.name}

@app.post("/api/comfy/upload")
async def comfy_upload(file: UploadFile = File(...), type: Literal["input", "temp", "output"] = Form("input")):
    path = await save_upload(file)
    boundary = "----abliterated" + uuid.uuid4().hex
    content = path.read_bytes()
    filename = path.name
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{filename}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    try:
        result, _ = comfy_request("/upload/image", body, "multipart/form-data; boundary=" + boundary)
        return json.loads(result)
    finally:
        path.unlink(missing_ok=True)


@app.post("/api/comfy/queue")
async def comfy_queue(payload: dict):
    workflow = payload.get("workflow")
    if not isinstance(workflow, dict) or not workflow:
        raise HTTPException(400, "Paste a ComfyUI API-format workflow JSON object.")
    # Optional node overrides make the workflow portable without assuming node IDs.
    overrides = payload.get("overrides", {})
    if not isinstance(overrides, dict):
        raise HTTPException(400, "Overrides must be an object.")
    for node_id, values in overrides.items():
        if node_id not in workflow or not isinstance(values, dict):
            raise HTTPException(400, f"Workflow node {node_id} was not found.")
        inputs = workflow[node_id].get("inputs")
        if not isinstance(inputs, dict):
            raise HTTPException(400, f"Workflow node {node_id} has no inputs object.")
        for key, value in values.items():
            if key not in inputs:
                raise HTTPException(400, f"Node {node_id} has no input named {key}.")
            inputs[key] = value
    body = json.dumps({"prompt": workflow, "client_id": "abliterated-" + uuid.uuid4().hex}).encode()
    result, _ = comfy_request("/prompt", body)
    return json.loads(result)

@app.get("/api/comfy/history/{prompt_id}")
def comfy_history(prompt_id: str):
    if not prompt_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in prompt_id):
        raise HTTPException(400, "Invalid prompt ID.")
    result, _ = comfy_request("/history/" + quote(prompt_id, safe=""))
    return json.loads(result)

@app.get("/api/comfy/view")
def comfy_view(filename: str, subfolder: str = "", folder_type: str = "output"):
    parts = PurePosixPath(subfolder).parts if subfolder else ()
    if (not filename or PurePosixPath(filename).name != filename or filename in {".", ".."}
            or PurePosixPath(subfolder).is_absolute() or any(part in {".", ".."} for part in parts) or chr(92) in subfolder
            or folder_type not in {"output", "temp", "input"}):
        raise HTTPException(400, "Invalid ComfyUI file reference.")
    data, mime = comfy_request("/view?filename=" + quote(filename) + "&subfolder=" + quote(subfolder, safe="/") + "&type=" + quote(folder_type))
    return Response(data, media_type=mime)


@app.get("/api/output/{filename}")
def get_output(filename: str):
    if Path(filename).name != filename:
        raise HTTPException(400, "Invalid filename.")
    path = DATA / filename
    if not path.is_file():
        raise HTTPException(404, "Output not found.")
    return FileResponse(path, filename=filename, media_type="image/png")

app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
