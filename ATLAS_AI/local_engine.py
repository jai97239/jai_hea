from __future__ import annotations
import atexit, hashlib, os, shutil, subprocess, threading, time, zipfile
from pathlib import Path
import requests

ROOT = Path(os.getenv("APPDATA", str(Path.home()))) / "ATLAS" / "engine"
MODEL = ROOT / "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
MODEL_URL = "https://huggingface.co/jc-builds/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
MODEL_SHA256 = "85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9"
SERVER_DIR = ROOT / "server"
SERVER_PORT = 8091
_server = None
_lock = threading.Lock()

def _download(url: str, target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".part")
    with requests.get(url, stream=True, timeout=(30, 180)) as response:
        response.raise_for_status()
        with open(temp, "wb") as out:
            for chunk in response.iter_content(1024 * 1024):
                if chunk:
                    out.write(chunk)
    temp.replace(target)

def _server_exe() -> Path:
    found = list(SERVER_DIR.rglob("llama-server.exe")) if SERVER_DIR.exists() else []
    if found:
        return found[0]
    SERVER_DIR.mkdir(parents=True, exist_ok=True)
    meta = requests.get("https://api.github.com/repos/ggml-org/llama.cpp/releases/latest",
                        headers={"Accept":"application/vnd.github+json"}, timeout=30)
    meta.raise_for_status()
    assets = meta.json().get("assets", [])
    candidates = [a for a in assets if a["name"].lower().endswith(".zip")
                  and "win" in a["name"].lower() and "cpu" in a["name"].lower()
                  and ("x64" in a["name"].lower() or "x86_64" in a["name"].lower())
                  and "cudart" not in a["name"].lower()]
    if not candidates:
        raise RuntimeError("Could not find the official Windows x64 CPU runtime in the latest llama.cpp release.")
    asset = max(candidates, key=lambda a: a.get("size", 0))
    archive = ROOT / "llama-runtime.zip"
    _download(asset["browser_download_url"], archive)
    with zipfile.ZipFile(archive) as z:
        z.extractall(SERVER_DIR)
    archive.unlink(missing_ok=True)
    found = list(SERVER_DIR.rglob("llama-server.exe"))
    if not found:
        raise RuntimeError("The downloaded llama.cpp package did not contain llama-server.exe.")
    return found[0]

def _model_file() -> Path:
    if MODEL.exists() and MODEL.stat().st_size > 2_000_000_000:
        return MODEL
    _download(MODEL_URL, MODEL)
    digest = hashlib.sha256()
    with open(MODEL, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != MODEL_SHA256:
        MODEL.unlink(missing_ok=True)
        raise RuntimeError("Local model checksum verification failed; the incomplete or altered download was deleted.")
    return MODEL

def _start():
    global _server
    if _server and _server.poll() is None:
        return
    exe = _server_exe()
    model = _model_file()
    _server = subprocess.Popen(
        [str(exe), "-m", str(model), "--host", "127.0.0.1", "--port", str(SERVER_PORT),
         "--ctx-size", "4096", "--n-gpu-layers", "0", "--threads", str(max(2, (os.cpu_count() or 4)-1))],
        cwd=str(exe.parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    atexit.register(_stop)
    deadline = time.time() + 240
    while time.time() < deadline:
        if _server.poll() is not None:
            raise RuntimeError("The local AI engine stopped while starting. Try restarting ATLAS.")
        try:
            r = requests.get(f"http://127.0.0.1:{SERVER_PORT}/health", timeout=2)
            if r.ok:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise RuntimeError("The local AI engine took too long to start. Check that your PC has enough free RAM.")

def _stop():
    global _server
    if _server and _server.poll() is None:
        _server.terminate()
        try:
            _server.wait(timeout=8)
        except subprocess.TimeoutExpired:
            _server.kill()

def ask(prompt: str, system: str) -> str:
    with _lock:
        _start()
        response = requests.post(
            f"http://127.0.0.1:{SERVER_PORT}/v1/chat/completions",
            json={"model":"atlas-local","messages":[{"role":"system","content":system},
                  {"role":"user","content":prompt}],"temperature":0.7,"max_tokens":1800},
            timeout=300)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
