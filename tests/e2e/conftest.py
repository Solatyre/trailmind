"""Playwright fixtures for the e2e suite.

Every e2e test is skipped (not failed) when the `playwright` package is missing or nothing
listens on the TrailMind server address (TRAILMIND_URL, default 127.0.0.1:8006).

Fake microphone: on Windows a short WAV is synthesized offline with System.Speech and fed to
Chromium as its capture device (--use-file-for-fake-audio-capture, played once). When synthesis
is unavailable the browser still launches; dictation tests then skip.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest

from tests.e2e.support import BASE_URL, new_ui, server_up

PS_SPEAK = r"""
param([string]$Out, [string]$Text)
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
try {
    $synth.SetOutputToWaveFile($Out, $fmt)
    $synth.Speak($Text)
} finally {
    $synth.SetOutputToNull()
    $synth.Dispose()
}
"""
DICTATION_TEXT = "Call Sarah at to pm about the route."


@pytest.fixture(scope="session", autouse=True)
def _e2e_available():
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        pytest.skip("playwright is not installed: pip install playwright && python -m playwright install chromium")
    if not server_up():
        pytest.skip(f"TrailMind server not reachable at {BASE_URL}; start it with run.ps1 first")


@pytest.fixture(scope="session")
def fake_mic_wav(tmp_path_factory):
    """A 16 kHz mono WAV of DICTATION_TEXT synthesized with System.Speech, or None if unavailable."""
    if sys.platform != "win32":
        return None
    work = tmp_path_factory.mktemp("fake-mic")
    script = work / "speak.ps1"
    script.write_text(PS_SPEAK, encoding="utf-8")
    out = work / "dictation.wav"
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
             "-Out", str(out), "-Text", DICTATION_TEXT],
            capture_output=True, text=True, timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0 or not out.exists():
        return None
    data = pathlib.Path(out).read_bytes()
    return out if len(data) > 1000 and data[:4] == b"RIFF" else None


@pytest.fixture(scope="session")
def browser(fake_mic_wav):
    from playwright.sync_api import sync_playwright

    args: list[str] = []
    if fake_mic_wav is not None:
        args = [
            "--use-fake-ui-for-media-stream",
            f"--use-file-for-fake-audio-capture={fake_mic_wav}%noloop",
        ]
    with sync_playwright() as pw:
        instance = pw.chromium.launch(args=args)
        yield instance
        instance.close()


@pytest.fixture
def ui(browser):
    handle = new_ui(browser, viewport={"width": 1280, "height": 900})
    yield handle
    handle.context.close()
