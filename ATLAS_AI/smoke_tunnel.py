"""Windows CI smoke test: establish and cleanly stop a real Cloudflare Quick Tunnel."""

import re
import sys

from voice_companion import VoiceCompanion


def main():
    companion = VoiceCompanion(
        lambda _message: {"answer": "CI smoke test"},
        allowed_email="atlas-ci@example.com",
    )
    try:
        url, code = companion.start()
        if not re.fullmatch(r"https://[a-z0-9-]+\.trycloudflare\.com", url, re.I):
            raise RuntimeError("Cloudflare returned an unexpected Quick Tunnel URL.")
        if len(code) != 16:
            raise RuntimeError("ATLAS did not create a 16-character one-time pairing code.")
        print("Quick Tunnel established:", url)
        print("Email gate configured and ATLAS pairing code generated.")
    finally:
        companion.stop()


if __name__ == "__main__":
    main()
