import unittest

from voice_companion import TUNNEL_RE, origin_matches_host, valid_audio_type


class VoiceCompanionSecurityTests(unittest.TestCase):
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
