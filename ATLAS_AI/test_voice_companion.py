import http.client
import json
import threading
from importlib.metadata import version
import time
import unittest

from main import validate_worker_url
from voice_companion import (
    CLOUDFLARED_SHA256,
    CLOUDFLARED_VERSION,
    MAX_AUDIO_BYTES,
    TUNNEL_RE,
    LimitedThreadingHTTPServer,
    LocalWhisper,
    VoiceCompanion,
    build_tunnel_command,
    origin_matches_host,
    valid_audio_type,
)


class FakeTranscriber:
    def __init__(self):
        self.audio = None
        self.content_type = None
        self.language = None

    def transcribe(self, audio, content_type, language=""):
        self.audio = audio
        self.content_type = content_type
        self.language = language
        return "નમસ્તે, ATLAS"


class VoiceCompanionSecurityTests(unittest.TestCase):
    def setUp(self):
        self.callback_messages = []
        self.status_messages = []
        self.companion = VoiceCompanion(
            lambda message: self.callback_messages.append(message) or {"answer": "Echo: " + message},
            self.status_messages.append,
            allowed_email="owner@example.com",
        )
        self.companion.pairing_code = "A1B2C3D4E5F60708"
        self.companion.pairing_expires = time.monotonic() + 60
        self.companion.transcriber = FakeTranscriber()
        self.server = LimitedThreadingHTTPServer(("127.0.0.1", 0), self.companion._handler_type())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.host, self.port = self.server.server_address
        self.origin = f"https://{self.host}:{self.port}"
        self.cookie = None

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(self.host, self.port, timeout=5)
        request_headers = {"Origin": self.origin}
        if headers:
            request_headers.update(headers)
        connection.request(method, path, body=body, headers=request_headers)
        response = connection.getresponse()
        raw = response.read()
        result_headers = dict(response.getheaders())
        connection.close()
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except json.JSONDecodeError:
            payload = {}
        return response.status, result_headers, payload

    def pair_phone(self):
        body = json.dumps({"code": self.companion.pairing_code}).encode("utf-8")
        status, headers, payload = self.request(
            "POST", "/api/pair", body,
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200, payload)
        self.assertTrue(payload.get("paired"))
        set_cookie = headers.get("Set-Cookie", "")
        self.assertIn("Secure", set_cookie)
        self.assertIn("HttpOnly", set_cookie)
        self.assertIn("SameSite=Strict", set_cookie)
        self.cookie = set_cookie.split(";", 1)[0]
        return self.cookie

    def test_pyav_is_pinned_to_the_faster_whisper_compatible_release(self):
        self.assertEqual(version('av'), '18.1.0')

    def test_official_windows_tunnel_checksum_is_pinned(self):
        self.assertEqual(CLOUDFLARED_VERSION, "2026.11.2")
        self.assertEqual(CLOUDFLARED_SHA256, "555b46c85582461d189cac30d14ad05480d612613801be9f110b8ce08c5b2113")

    def test_accepts_supported_mobile_audio_types(self):
        self.assertTrue(valid_audio_type("audio/webm;codecs=opus"))
        self.assertTrue(valid_audio_type("audio/mp4"))
        self.assertTrue(valid_audio_type("audio/wav"))

    def test_rejects_unexpected_content_types(self):
        self.assertFalse(valid_audio_type("application/json"))
        self.assertFalse(valid_audio_type("video/mp4"))
        self.assertFalse(valid_audio_type(""))

    def test_origin_must_be_https_and_same_host(self):
        self.assertTrue(origin_matches_host("https://private.trycloudflare.com", "private.trycloudflare.com"))
        self.assertFalse(origin_matches_host("http://private.trycloudflare.com", "private.trycloudflare.com"))
        self.assertFalse(origin_matches_host("https://attacker.example", "private.trycloudflare.com"))
        self.assertFalse(origin_matches_host("", "private.trycloudflare.com"))

    def test_tunnel_url_parser_only_accepts_quick_tunnel_hostnames(self):
        self.assertIsNotNone(TUNNEL_RE.search("INF Connected: https://quiet-otter.trycloudflare.com"))
        self.assertIsNone(TUNNEL_RE.search("https://example.com"))
        self.assertIsNone(TUNNEL_RE.search("http://quiet-otter.trycloudflare.com"))

    def test_tunnel_command_enforces_email_gate(self):
        command = build_tunnel_command("cloudflared.exe", 43125, "Owner@Example.com")
        self.assertEqual(command[-2:], ["--allowed-mail", "owner@example.com"])
        self.assertIn("http://127.0.0.1:43125", command)
        with self.assertRaises(ValueError):
            build_tunnel_command("cloudflared.exe", 0, "owner@example.com")
        with self.assertRaises(ValueError):
            build_tunnel_command("cloudflared.exe", 43125, "")

    def test_voice_companion_requires_a_valid_access_email(self):
        with self.assertRaises(ValueError):
            VoiceCompanion(lambda message: {"answer": message}, allowed_email="not-an-email")
        VoiceCompanion(lambda message: {"answer": message}, allowed_email="owner@example.com")

    def test_pairing_issues_secure_cookie_and_authenticates_phone(self):
        cookie = self.pair_phone()
        status, _headers, payload = self.request("GET", "/api/session", headers={"Cookie": cookie})
        self.assertEqual(status, 200)
        self.assertTrue(payload.get("authorized"))
        self.assertTrue(payload.get("paired"))

    def test_second_phone_cannot_pair_to_existing_session(self):
        self.pair_phone()
        body = json.dumps({"code": "A1B2C3D4E5F60708"}).encode("utf-8")
        status, _headers, payload = self.request("POST", "/api/pair", body, {"Content-Type": "application/json"})
        self.assertEqual(status, 409)
        self.assertIn("already paired", payload.get("error", "").lower())

    def test_wrong_origin_is_rejected_before_pairing(self):
        body = json.dumps({"code": "A1B2C3D4E5F60708"}).encode("utf-8")
        status, _headers, _payload = self.request(
            "POST", "/api/pair", body,
            {"Origin": "https://attacker.invalid", "Content-Type": "application/json"},
        )
        self.assertEqual(status, 403)
        self.assertEqual(self.companion.pair_attempts, 0)

    def test_pairing_locks_after_five_incorrect_codes(self):
        for _ in range(5):
            body = json.dumps({"code": "NOT-THE-CODE"}).encode("utf-8")
            status, _headers, _payload = self.request("POST", "/api/pair", body, {"Content-Type": "application/json"})
            self.assertEqual(status, 401)
        body = json.dumps({"code": self.companion.pairing_code}).encode("utf-8")
        status, _headers, payload = self.request("POST", "/api/pair", body, {"Content-Type": "application/json"})
        self.assertEqual(status, 429)
        self.assertIn("locked", payload.get("error", "").lower())

    def test_unauthenticated_phone_cannot_upload_audio_or_send_chat(self):
        status, _headers, _payload = self.request(
            "POST", "/api/voice", b"not-audio",
            {"Content-Type": "audio/webm"},
        )
        self.assertEqual(status, 401)
        status, _headers, _payload = self.request(
            "POST", "/api/chat", b'{"message":"hello"}',
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, 401)

    def test_authenticated_audio_is_sent_to_local_transcriber(self):
        cookie = self.pair_phone()
        audio = b"fake mobile audio payload"
        status, _headers, payload = self.request(
            "POST", "/api/voice", audio,
            {
                "Cookie": cookie,
                "Content-Type": "audio/webm;codecs=opus",
                "X-Atlas-Language": "gu",
            },
        )
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload.get("transcript"), "નમસ્તે, ATLAS")
        self.assertEqual(self.companion.transcriber.audio, audio)
        self.assertEqual(self.companion.transcriber.language, "gu")

    def test_authenticated_chat_reaches_agent_callback(self):
        cookie = self.pair_phone()
        body = json.dumps({"message": "Hello ATLAS"}).encode("utf-8")
        status, _headers, payload = self.request(
            "POST", "/api/chat", body,
            {"Cookie": cookie, "Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload.get("answer"), "Echo: Hello ATLAS")
        self.assertEqual(self.callback_messages, ["Hello ATLAS"])

    def test_stop_invalidates_existing_phone_cookie(self):
        cookie = self.pair_phone()
        self.companion.session_token = ""
        self.companion.session_expires = 0
        status, _headers, payload = self.request("GET", "/api/session", headers={"Cookie": cookie})
        self.assertEqual(status, 200)
        self.assertFalse(payload.get("authorized"))

    def test_transcriber_rejects_empty_and_oversize_audio_before_model_load(self):
        recognizer = LocalWhisper()
        with self.assertRaises(ValueError):
            recognizer.transcribe(b"", "audio/webm")
        with self.assertRaises(ValueError):
            recognizer.transcribe(b"x" * (MAX_AUDIO_BYTES + 1), "audio/webm")


class WorkerUrlValidationTests(unittest.TestCase):
    def test_valid_worker_url_is_normalized(self):
        self.assertEqual(
            validate_worker_url("  https://atlas.example.workers.dev/  "),
            "https://atlas.example.workers.dev",
        )

    def test_rejects_missing_placeholder_insecure_or_path_urls(self):
        for value in ("", "https://YOUR-WORKER.workers.dev", "http://atlas.example.workers.dev",
                      "https://atlas.example.workers.dev/api", "https://user:pass@atlas.example.workers.dev"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_worker_url(value)


if __name__ == "__main__":
    unittest.main()
