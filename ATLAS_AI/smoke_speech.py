"""Windows-only speech engine smoke test using the built-in SAPI voice."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from voice_companion import LocalWhisper


def main():
    with tempfile.TemporaryDirectory(prefix="atlas-speech-smoke-") as folder:
        wav_path = Path(folder) / "atlas-speech-check.wav"
        environment = os.environ.copy()
        environment["ATLAS_SPEECH_FIXTURE"] = str(wav_path)
        powershell = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $synth.Rate = -1
    $synth.Volume = 100
    $synth.SetOutputToWaveFile($env:ATLAS_SPEECH_FIXTURE)
    $synth.Speak('Hello Atlas. This is a local speech recognition test.')
}
finally {
    $synth.Dispose()
}
"""
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", powershell],
            check=True,
            timeout=30,
            env=environment,
        )
        if not wav_path.exists() or wav_path.stat().st_size < 8000:
            raise RuntimeError("Windows speech synthesis did not produce a usable WAV file.")
        transcript = LocalWhisper().transcribe(wav_path.read_bytes(), "audio/wav", "en")
        print("Local Whisper transcript:", transcript)
        normalized = transcript.lower()
        if "hello" not in normalized or "atlas" not in normalized:
            raise RuntimeError("Local Whisper did not recognize the expected speech fixture.")


if __name__ == "__main__":
    main()
