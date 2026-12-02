from __future__ import annotations

import hashlib
import http.cookies
import json
import os
import queue
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


MAX_AUDIO_BYTES = 24 * 1024 * 1024
PAIRING_TTL_SECONDS = 10 * 60
SESSION_TTL_SECONDS = 12 * 60 * 60
MAX_PAIR_ATTEMPTS = 5
AUDIO_TYPES = {
    "audio/webm", "audio/ogg", "audio/mp4", "audio/wav",
    "audio/x-wav", "audio/mpeg", "video/webm",
}
TUNNEL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.I)


PHONE_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#101722"><meta name="referrer" content="no-referrer">
<title>ATLAS • Private Voice</title>
<style>
:root{color-scheme:dark;--bg:#0b111a;--panel:#151f2d;--line:#27364a;--text:#edf3fb;--muted:#9aabc0;--blue:#5b9cff;--green:#35c99a;--red:#ff6e75}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at top,#1a2b42 0%,var(--bg) 55%);color:var(--text);font:16px system-ui,-apple-system,Segoe UI,sans-serif;min-height:100vh}
main{max-width:560px;margin:0 auto;padding:24px 18px calc(32px + env(safe-area-inset-bottom))}
header{display:flex;align-items:center;justify-content:space-between;margin:10px 0 28px}
.brand{font-size:24px;font-weight:800;letter-spacing:.14em}.tag{font-size:11px;color:var(--muted);letter-spacing:.12em}
.card{background:#121c2aee;border:1px solid var(--line);border-radius:22px;padding:22px;margin-bottom:16px;box-shadow:0 18px 50px #0003}
h1{font-size:23px;margin:0 0 8px}p{color:var(--muted);line-height:1.5;margin:8px 0 16px}
input,select,textarea,button{font:inherit}input,select,textarea{width:100%;padding:14px;border-radius:12px;border:1px solid var(--line);background:#0b1420;color:var(--text);margin:8px 0}
button{border:0;border-radius:14px;padding:15px 18px;font-weight:700;cursor:pointer}
.primary{background:var(--blue);color:#081321;width:100%}.secondary{background:#26364b;color:var(--text);width:100%}
.mic{width:160px;height:160px;border-radius:50%;background:linear-gradient(145deg,#68aaff,#3675d5);color:#071629;font-size:17px;display:flex;align-items:center;justify-content:center;margin:22px auto;box-shadow:0 12px 45px #3675d566}
.mic.recording{background:linear-gradient(145deg,#ff9297,#ec4654);color:#25060a;animation:pulse 1.3s infinite}
@keyframes pulse{50%{box-shadow:0 0 0 18px #ff647522,0 12px 45px #ff647255}}
.status{text-align:center;color:var(--muted);font-size:14px;min-height:24px}.hidden{display:none!important}
.label{font-size:12px;letter-spacing:.1em;color:var(--muted);font-weight:700}
.message{white-space:pre-wrap;overflow-wrap:anywhere;background:#0b1420;border:1px solid var(--line);padding:14px;border-radius:14px;line-height:1.55;margin-top:8px}
.row{display:flex;gap:10px}.row>*{flex:1}.small{font-size:12px;color:var(--muted)}.foot{text-align:center;color:#74869b;font-size:12px;padding:12px}
</style></head>
<body><main>
<header><div><div class="brand">ATLAS</div><div class="tag">PRIVATE VOICE LINK</div></div><div class="tag">PC-PAIRED</div></header>
<section id="pair" class="card">
<h1>Connect your phone</h1><p>Enter the one-time code displayed in ATLAS on your computer. Only one phone can pair with this session.</p>
<label class="label" for="pairCode">PAIRING CODE</label><input id="pairCode" autocomplete="one-time-code" autocapitalize="characters" maxlength="16" placeholder="Enter code from your PC">
<button class="primary" id="pairButton">Pair this phone</button><div id="pairStatus" class="status" role="status"></div>
</section>
<section id="voice" class="card hidden">
<h1>Talk to ATLAS</h1><p>Tap once to start speaking and tap again to finish. Your audio is transcribed on your computer before the text is sent to ATLAS.</p>
<label class="label" for="language">SPEECH LANGUAGE</label>
<select id="language"><option value="">Auto-detect</option><option value="en">English</option><option value="hi">Hindi</option><option value="gu">Gujarati</option></select>
<button id="mic" class="mic" aria-label="Start or stop recording">Tap to speak</button>
<div id="status" class="status" role="status">Microphone is off</div>
<div id="transcriptWrap" class="hidden"><label class="label" for="transcript">WHAT ATLAS HEARD — EDIT IF NEEDED</label><textarea id="transcript" rows="4"></textarea><button class="primary" id="send">Send to ATLAS</button></div>
<div id="answerWrap" class="hidden"><div class="label">ATLAS RESPONSE</div><div id="answer" class="message"></div><div class="row" style="margin-top:12px"><button class="secondary" id="speakAnswer">Read aloud</button><button class="secondary" id="stopSpeak">Stop audio</button></div></div>
<label style="display:flex;gap:9px;align-items:center;margin-top:18px;color:var(--muted);font-size:13px"><input type="checkbox" id="autoSpeak" checked style="width:auto;margin:0"> Speak ATLAS replies aloud</label>
<div class="small" style="margin-top:16px">First voice use downloads the local speech model once on this PC. Audio is held temporarily for transcription and deleted afterwards. The transcript and your message are sent to your configured ATLAS cloud agent.</div>
</section>
<div class="foot">This link works only while your computer's private voice session is running.</div>
</main>
<script>
const $=id=>document.getElementById(id);
let recorder=null,stream=null,chunks=[],recordTimer=null,recording=false;
async function api(path,options={}){const r=await fetch(path,{credentials:"same-origin",cache:"no-store",...options});let data={};try{data=await r.json()}catch{}if(!r.ok)throw new Error(data.error||("Request failed ("+r.status+")"));return data}
function showPair(){ $("pair").classList.remove("hidden");$("voice").classList.add("hidden"); }
function showVoice(){ $("pair").classList.add("hidden");$("voice").classList.remove("hidden"); }
async function checkSession(){try{const s=await api("/api/session");if(s.authorized)showVoice();else showPair();if(s.paired&&!s.authorized)$("pairStatus").textContent="A phone is already paired. Reset the session from your computer to replace it.";}catch(e){showPair();$("pairStatus").textContent=e.message}}
$("pairButton").addEventListener("click",async()=>{const code=$("pairCode").value.trim();if(!code){$("pairStatus").textContent="Enter the code shown on your computer.";return;}$("pairButton").disabled=true;$("pairStatus").textContent="Pairing…";try{await api("/api/pair",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({code})});showVoice();$("status").textContent="Phone securely paired. Microphone is off.";}catch(e){$("pairStatus").textContent=e.message;}finally{$("pairButton").disabled=false;}});
async function startRecording(){if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia)throw new Error("This browser cannot access the microphone. Open the HTTPS link in Chrome or Safari.");stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});let mime="";for(const t of ["audio/webm;codecs=opus","audio/webm","audio/mp4","audio/ogg;codecs=opus"])if(window.MediaRecorder&&MediaRecorder.isTypeSupported(t)){mime=t;break;}recorder=new MediaRecorder(stream,mime?{mimeType:mime}:undefined);chunks=[];recorder.ondataavailable=e=>{if(e.data&&e.data.size)chunks.push(e.data)};recorder.onstop=finishRecording;recorder.start(500);recording=true;$("mic").classList.add("recording");$("mic").textContent="Tap to finish";$("status").textContent="Listening…";$("transcriptWrap").classList.add("hidden");$("answerWrap").classList.add("hidden");recordTimer=setTimeout(()=>stopRecording(),90000);}
function stopRecording(){if(!recording)return;recording=false;clearTimeout(recordTimer);$("mic").classList.remove("recording");$("mic").textContent="Tap to speak";$("status").textContent="Transcribing on your computer…";if(recorder&&recorder.state!=="inactive")recorder.stop();if(stream){stream.getTracks().forEach(t=>t.stop());stream=null;}}
async function finishRecording(){try{const type=(recorder&&recorder.mimeType)||"audio/webm";const blob=new Blob(chunks,{type});if(!blob.size)throw new Error("No audio was captured. Check microphone permission and try again.");if(blob.size>24*1024*1024)throw new Error("Recording is too large. Try a shorter message.");const result=await api("/api/voice",{method:"POST",headers:{"Content-Type":type,"X-Atlas-Language":$("language").value},body:blob});$("transcript").value=result.transcript||"";$("transcriptWrap").classList.remove("hidden");$("status").textContent="Review the words, then send them to ATLAS.";$("transcript").focus();}catch(e){$("status").textContent=e.message;}finally{chunks=[];recorder=null;}}
$("mic").addEventListener("click",async()=>{try{if(recording)stopRecording();else await startRecording();}catch(e){$("status").textContent=e.message;}});
$("send").addEventListener("click",async()=>{const text=$("transcript").value.trim();if(!text){$("status").textContent="There is no text to send.";return;}$("send").disabled=true;$("status").textContent="ATLAS is thinking…";$("answerWrap").classList.add("hidden");try{const result=await api("/api/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({message:text})});$("answer").textContent=result.answer||"No answer returned."; $("answerWrap").classList.remove("hidden");$("status").textContent="Done. You can speak again.";if($("autoSpeak").checked)readAnswer();}catch(e){$("status").textContent=e.message;}finally{$("send").disabled=false;}});
function readAnswer(){if(!("speechSynthesis" in window)){$("status").textContent="Speech playback is not supported in this browser.";return;}speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance($("answer").textContent);utterance.lang=$("language").value||"en-IN";speechSynthesis.speak(utterance);}
$("speakAnswer").addEventListener("click",readAnswer);$("stopSpeak").addEventListener("click",()=>speechSynthesis.cancel());
document.addEventListener("visibilitychange",()=>{if(document.hidden&&recording)stopRecording()});
checkSession();
</script></body></html>"""


def valid_audio_type(value: str) -> bool:
    return (value or "").split(";", 1)[0].strip().lower() in AUDIO_TYPES


def origin_matches_host(origin: str, host: str) -> bool:
    if not origin or not host:
        return False
    try:
        parsed = urlsplit(origin)
        return parsed.scheme == "https" and parsed.netloc.lower() == host.lower()
    except ValueError:
        return False


def _app_data_dir() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    path = root / "ATLAS"
    path.mkdir(parents=True, exist_ok=True)
    return path


CLOUDFLARED_VERSION = "2026.11.2"
CLOUDFLARED_SHA256 = "555b46c85582461d189cac30d14ad05480d612613801be9f110b8ce08c5b2113"


def ensure_cloudflared(status_callback=None) -> Path:
    """Install a pinned official Cloudflare Windows x64 release with a checked SHA-256."""
    binary_dir = _app_data_dir() / "bin"
    binary_dir.mkdir(parents=True, exist_ok=True)
    target = binary_dir / "cloudflared.exe"

    def status(message):
        if status_callback:
            status_callback(message)

    if target.exists() and target.stat().st_size > 5_000_000:
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if secrets.compare_digest(digest.lower(), CLOUDFLARED_SHA256):
            return target

    status("Downloading the verified Cloudflare Tunnel client…")
    url = (
        "https://github.com/cloudflare/cloudflared/releases/download/"
        + CLOUDFLARED_VERSION + "/cloudflared-windows-amd64.exe"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "ATLAS-Private-Voice/1.0"})
    digest = hashlib.sha256()
    total = 0
    temporary = target.with_suffix(".download")
    try:
        with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > 100 * 1024 * 1024:
                    raise RuntimeError("Cloudflare client download exceeded the safety size limit.")
                digest.update(chunk)
                output.write(chunk)
        if total < 5_000_000:
            raise RuntimeError("Cloudflare client download was incomplete.")
        if not secrets.compare_digest(digest.hexdigest().lower(), CLOUDFLARED_SHA256):
            raise RuntimeError("Cloudflare client checksum verification failed. The download was discarded.")
        with temporary.open("rb") as binary:
            if binary.read(2) != b"MZ":
                raise RuntimeError("Downloaded Cloudflare client is not a Windows executable.")
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
    return target

class LocalWhisper:
    """Offline multilingual speech recognition; phone audio stays on this PC for transcription."""

    def __init__(self):
        self._model = None
        self._lock = threading.Lock()

    def transcribe(self, audio: bytes, content_type: str, language: str = "") -> str:
        if not audio or len(audio) > MAX_AUDIO_BYTES:
            raise ValueError("Audio is empty or larger than 24 MB.")
        if not valid_audio_type(content_type):
            raise ValueError("Unsupported audio format. Use a current version of Chrome or Safari.")
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError("The local speech engine is missing from this build. Update ATLAS to the latest voice-enabled version.") from exc

        suffix = ".webm"
        lower_type = (content_type or "").lower()
        if "mp4" in lower_type:
            suffix = ".mp4"
        elif "ogg" in lower_type:
            suffix = ".ogg"
        elif "wav" in lower_type:
            suffix = ".wav"
        elif "mpeg" in lower_type:
            suffix = ".mp3"

        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(prefix="atlas_voice_", suffix=suffix, delete=False) as temp:
                temp.write(audio)
                temp_path = temp.name
            with self._lock:
                if self._model is None:
                    model_dir = _app_data_dir() / "models"
                    model_dir.mkdir(parents=True, exist_ok=True)
                    self._model = WhisperModel(
                        "base",
                        device="cpu",
                        compute_type="int8",
                        download_root=str(model_dir),
                    )
                segments, _info = self._model.transcribe(
                    temp_path,
                    language=language or None,
                    beam_size=5,
                    vad_filter=True,
                    condition_on_previous_text=False,
                    without_timestamps=True,
                )
                text = " ".join(segment.text.strip() for segment in segments).strip()
            if not text:
                raise RuntimeError("I couldn't make out the speech. Try speaking closer to the phone or reducing background noise.")
            return text[:16000]
        finally:
            if temp_path:
                try:
                    Path(temp_path).unlink(missing_ok=True)
                except OSError:
                    pass


class LimitedThreadingHTTPServer(ThreadingHTTPServer):
    """Bound concurrent public-tunnel requests before they reach the local handler."""

    daemon_threads = True
    request_queue_size = 16

    def __init__(self, server_address, request_handler):
        self._request_slots = threading.BoundedSemaphore(8)
        super().__init__(server_address, request_handler)

    def process_request(self, request, client_address):
        if not self._request_slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._request_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_slots.release()


def build_tunnel_command(executable: str, local_port: int, allowed_email: str) -> list[str]:
    email = (allowed_email or '').strip().lower()
    parts = email.split('@')
    if not isinstance(local_port, int) or not 1 <= local_port <= 65535:
        raise ValueError('The local phone server port is invalid.')
    if len(parts) != 2 or not parts[0] or '.' not in parts[1] or any(ch.isspace() for ch in email):
        raise ValueError('A valid email address is required for phone-link access verification.')
    return [str(executable), 'tunnel', '--no-autoupdate', '--url', 'http://127.0.0.1:' + str(local_port), '--allowed-mail', email]

class VoiceCompanion:
    """A one-phone, one-session HTTPS voice companion for the Windows desktop app."""

    def __init__(self, agent_callback, status_callback=None, allowed_email: str = ""):
        self.agent_callback = agent_callback
        self.allowed_email = (allowed_email or "").strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", self.allowed_email):
            raise ValueError("Set your email address in ATLAS Settings. Cloudflare will send a one-time access PIN before the phone page opens.")
        self.status_callback = status_callback
        self.transcriber = LocalWhisper()
        self.server = None
        self.server_thread = None
        self.tunnel = None
        self.url = ""
        self.pairing_code = secrets.token_hex(8).upper()
        self.pairing_expires = time.monotonic() + PAIRING_TTL_SECONDS
        self.pair_attempts = 0
        self.pair_locked = False
        self.session_token = ""
        self.session_expires = 0.0
        self._lock = threading.RLock()
        self._stop = threading.Event()

    def _status(self, message):
        if self.status_callback:
            self.status_callback(message)

    def start(self):
        self.server = LimitedThreadingHTTPServer(("127.0.0.1", 0), self._handler_type())
        self.server.daemon_threads = True
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        local_port = self.server.server_address[1]
        try:
            binary = ensure_cloudflared(self._status)
            tunnel_command = build_tunnel_command(binary, local_port, self.allowed_email)
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            failures = []

            for attempt in range(1, 4):
                if self._stop.is_set():
                    raise RuntimeError("Phone-link startup was cancelled.")
                self._status(
                    "Opening your HTTPS phone link…"
                    if attempt == 1 else
                    "Retrying secure phone-link creation (" + str(attempt) + "/3)…"
                )
                output = queue.Queue()
                process = subprocess.Popen(
                    tunnel_command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    creationflags=creation_flags,
                )
                self.tunnel = process

                def read_output(proc=process, target=output):
                    if proc.stdout:
                        for line in proc.stdout:
                            target.put(line)

                threading.Thread(target=read_output, daemon=True).start()
                deadline = time.monotonic() + 35
                observed = []
                tunnel_url = ""

                while time.monotonic() < deadline and not self._stop.is_set():
                    try:
                        line = output.get(timeout=0.25)
                    except queue.Empty:
                        if process.poll() is not None:
                            break
                        continue
                    clean_line = line.strip()
                    if clean_line:
                        observed.append(clean_line[-1000:])
                        observed = observed[-16:]
                    match = TUNNEL_RE.search(line)
                    if match:
                        tunnel_url = match.group(0)
                        break
                    if process.poll() is not None:
                        break

                if tunnel_url and process.poll() is None and not self._stop.is_set():
                    self.url = tunnel_url
                    self._status("Secure phone link is ready.")
                    return self.url, self.pairing_code

                exit_code = process.poll()
                # Drain anything already written so the failure message is actionable.
                while True:
                    try:
                        extra = output.get_nowait().strip()
                    except queue.Empty:
                        break
                    if extra:
                        observed.append(extra[-1000:])
                        observed = observed[-16:]

                if exit_code is None:
                    try:
                        process.terminate()
                        process.wait(timeout=3)
                    except Exception:
                        try:
                            process.kill()
                        except Exception:
                            pass

                detail = "\n".join(observed[-8:]) or "cloudflared exited without diagnostic output"
                failures.append(
                    "Attempt " + str(attempt) +
                    " (exit " + str(exit_code if exit_code is not None else "timeout") +
                    "): " + detail
                )
                self.tunnel = None
                if self._stop.is_set():
                    raise RuntimeError("Phone-link startup was cancelled.")
                if attempt < 3:
                    time.sleep(1.5)

            raise RuntimeError(
                "Cloudflare could not create a temporary phone link after three attempts.\n\n"
                + "\n\n".join(failures)
            )
        except Exception:
            self.stop()
            raise
    def stop(self):
        self._stop.set()
        if self.tunnel:
            try:
                self.tunnel.terminate()
                self.tunnel.wait(timeout=4)
            except Exception:
                try:
                    self.tunnel.kill()
                except Exception:
                    pass
            self.tunnel = None
        if self.server:
            try:
                self.server.shutdown()
                self.server.server_close()
            except Exception:
                pass
            self.server = None
        with self._lock:
            self.session_token = ""
            self.session_expires = 0.0
        self.url = ""

    def _authenticated(self, handler):
        cookie = http.cookies.SimpleCookie()
        try:
            cookie.load(handler.headers.get("Cookie", ""))
            supplied = cookie.get("atlas_phone")
            token = supplied.value if supplied else ""
        except Exception:
            token = ""
        with self._lock:
            return bool(
                self.session_token
                and time.monotonic() < self.session_expires
                and secrets.compare_digest(token, self.session_token)
            )

    def _handler_type(self):
        companion = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "ATLAS-Private-Voice"
            sys_version = ""

            def log_message(self, _format, *_args):
                return

            def _headers(self, content_type):
                self.send_header("Content-Type", content_type)
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.send_header("Pragma", "no-cache")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")

            def _json(self, data, status=200, extra_headers=None):
                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self._headers("application/json; charset=utf-8")
                if extra_headers:
                    for key, value in extra_headers.items():
                        self.send_header(key, value)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                try:
                    self.wfile.write(raw)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def _origin_ok(self):
                return origin_matches_host(self.headers.get("Origin", ""), self.headers.get("Host", ""))

            def _body(self, maximum):
                length_header = self.headers.get("Content-Length", "")
                if not length_header.isdigit():
                    raise ValueError("A valid Content-Length header is required.")
                length = int(length_header)
                if length < 1 or length > maximum:
                    raise ValueError("Request body is empty or exceeds the allowed size.")
                return self.rfile.read(length)

            def do_GET(self):
                if self.path == "/":
                    raw = PHONE_PAGE.encode("utf-8")
                    self.send_response(200)
                    self._headers("text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                if self.path == "/api/session":
                    authorized = companion._authenticated(self)
                    with companion._lock:
                        paired = bool(companion.session_token)
                    self._json({"paired": paired, "authorized": authorized})
                    return
                self._json({"error": "Not found"}, 404)

            def do_POST(self):
                if not self._origin_ok():
                    self._json({"error": "Request origin was not accepted."}, 403)
                    return
                if self.path == "/api/pair":
                    self._pair()
                    return
                if not companion._authenticated(self):
                    self._json({"error": "This phone is not paired. Pair it from the code shown on your PC."}, 401)
                    return
                if self.path == "/api/voice":
                    self._voice()
                elif self.path == "/api/chat":
                    self._chat()
                else:
                    self._json({"error": "Not found"}, 404)

            def _pair(self):
                try:
                    raw = self._body(1024)
                    payload = json.loads(raw.decode("utf-8"))
                    code = str(payload.get("code", "")).strip().upper()
                except Exception:
                    self._json({"error": "Enter the pairing code shown in ATLAS on your PC."}, 400)
                    return
                with companion._lock:
                    if companion.pair_locked or companion.pair_attempts >= MAX_PAIR_ATTEMPTS:
                        companion.pair_locked = True
                        self._json({"error": "Pairing is locked after too many attempts. Restart Phone Mic from your PC to create a fresh code."}, 429)
                        return
                    if time.monotonic() >= companion.pairing_expires:
                        self._json({"error": "This pairing code expired. Restart Phone Mic on your PC."}, 410)
                        return
                    if companion.session_token and time.monotonic() < companion.session_expires:
                        if companion._authenticated(self):
                            self._json({"paired": True})
                        else:
                            self._json({"error": "A phone is already paired. Reset Phone Mic on your PC to replace it."}, 409)
                        return
                    companion.pair_attempts += 1
                    valid = secrets.compare_digest(code, companion.pairing_code)
                    if not valid:
                        remaining = max(0, MAX_PAIR_ATTEMPTS - companion.pair_attempts)
                        if remaining == 0:
                            companion.pair_locked = True
                        self._json({"error": "Incorrect pairing code. " + str(remaining) + " attempts remain."}, 401)
                        return
                    companion.session_token = secrets.token_urlsafe(32)
                    companion.session_expires = time.monotonic() + SESSION_TTL_SECONDS
                    companion.pairing_code = ""
                    cookie = "atlas_phone=" + companion.session_token + "; Path=/; Max-Age=" + str(SESSION_TTL_SECONDS) + "; Secure; HttpOnly; SameSite=Strict"
                    self._json({"paired": True}, 200, {"Set-Cookie": cookie})
                    companion._status("Phone paired. Your phone microphone session is authenticated.")

            def _voice(self):
                content_type = self.headers.get("Content-Type", "")
                if not valid_audio_type(content_type):
                    self._json({"error": "Unsupported audio format."}, 415)
                    return
                try:
                    audio = self._body(MAX_AUDIO_BYTES)
                    language = self.headers.get("X-Atlas-Language", "")[:5].lower()
                    if language not in ("", "en", "hi", "gu"):
                        language = ""
                    companion._status("Transcribing phone audio locally…")
                    transcript = companion.transcriber.transcribe(audio, content_type, language)
                    self._json({"transcript": transcript, "transcription": "local"})
                except ValueError as exc:
                    self._json({"error": str(exc)}, 413)
                except Exception as exc:
                    self._json({"error": str(exc)[:500]}, 500)
                finally:
                    companion._status("Phone voice session is ready.")

            def _chat(self):
                try:
                    raw = self._body(32768)
                    payload = json.loads(raw.decode("utf-8"))
                    message = str(payload.get("message", "")).strip()
                    if not message or len(message) > 16000:
                        self._json({"error": "Message must contain 1–16,000 characters."}, 400)
                        return
                    companion._status("Sending your message to ATLAS…")
                    result = companion.agent_callback(message)
                    self._json({"answer": str(result.get("answer", ""))[:30000]})
                except Exception as exc:
                    self._json({"error": str(exc)[:500]}, 502)
                finally:
                    companion._status("Phone voice session is ready.")

        return Handler
