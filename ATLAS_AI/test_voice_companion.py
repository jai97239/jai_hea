import unittest

from voice_companion import CLOUDFLARED_SHA256, CLOUDFLARED_VERSION, TUNNEL_RE, origin_matches_host, valid_audio_type


class VoiceCompanionSecurityTests(unittest.TestCase):
    def test_cloudflared_release_checksum_is_the_published_windows_x64_hash(self):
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


if __name__ == "__main__":
    unittest.main()
