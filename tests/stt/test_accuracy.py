"""SPEC v1.3 accuracy check: context-aware transcription vs blind transcription on synthesized clips.

Opt-in: runs only with `-m stt` (see tests/conftest.py). Skips when not on Windows, when faster-whisper
or numpy is missing, or when the base model is not cached locally. Tests never download a model.

Clips are synthesized offline with Windows System.Speech (16 kHz mono WAV). Each clip is transcribed
in-process twice: without context, and with context + vocab containing the names.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

import pytest

pytestmark = pytest.mark.stt

import api.stt as stt  # noqa: E402  (numpy and faster_whisper are imported lazily inside stt)

# conftest.py replaces stt._get_model with a stub per test; keep the real loader for this module.
_REAL_GET_MODEL = stt._get_model

CLIPS = [
    ("Text Maya about the tent", ["Maya"]),
    ("Call Sarah at two pm about the route", ["Sarah"]),
    ("Email Doctor Patel about the draft by Friday", ["Patel"]),
    ("Investor call with Priya at half past ten", ["Priya"]),
    ("Meet with Siobhan and Tom at noon", ["Siobhan", "Tom"]),
]
VOCAB = ["Maya", "Sarah", "Patel", "Priya", "Siobhan", "Tom"]
CONTEXT = "Planning my week and the people I need to contact."
MIN_NAME_ACCURACY = 0.8

PS_SCRIPT = r"""
param([string]$Manifest)
Add-Type -AssemblyName System.Speech
$items = Get-Content -Raw -LiteralPath $Manifest | ConvertFrom-Json
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
try {
    foreach ($item in $items) {
        $synth.SetOutputToWaveFile($item.path, $fmt)
        $synth.Speak($item.text)
        $synth.SetOutputToNull()
    }
} finally {
    $synth.Dispose()
}
"""


def _skip_reason() -> str | None:
    if sys.platform != "win32":
        return "System.Speech clip synthesis needs Windows"
    try:
        import faster_whisper  # noqa: F401
        import numpy  # noqa: F401
    except ImportError:
        return "faster-whisper or numpy not installed (pip install -r api/requirements-stt.txt)"
    if not stt.is_available():
        return "Whisper model not cached locally (tests never download models; run run.ps1 -FetchModel)"
    return None


@pytest.fixture(scope="session")
def clips(tmp_path_factory):
    reason = _skip_reason()
    if reason:
        pytest.skip(reason)
    work = tmp_path_factory.mktemp("stt-clips")
    manifest_items = [
        {"path": str(work / f"clip{i}.wav"), "text": text} for i, (text, _names) in enumerate(CLIPS)
    ]
    manifest = work / "manifest.json"
    manifest.write_text(json.dumps(manifest_items), encoding="utf-8")
    script = work / "synthesize.ps1"
    script.write_text(PS_SCRIPT, encoding="utf-8")

    proc = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            "-Manifest",
            str(manifest),
        ],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if proc.returncode != 0:
        pytest.fail(f"System.Speech synthesis failed: {proc.stderr.strip() or proc.stdout.strip()}")
    audio = []
    for item in manifest_items:
        data = pathlib.Path(item["path"]).read_bytes()
        assert len(data) > 1000 and data[:4] == b"RIFF", f"not a WAV: {item['path']}"
        audio.append(data)
    return audio


@pytest.fixture
def real_stt(monkeypatch):
    """Undo the per-test model stub so transcribe_bytes can load the cached base model."""
    monkeypatch.setattr(stt, "_get_model", _REAL_GET_MODEL)
    return stt


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def _edit_distance(ref: list[str], hyp: list[str]) -> int:
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, start=1):
        cur = [i]
        for j, h in enumerate(hyp, start=1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h)))
        prev = cur
    return prev[-1]


def _name_hits(text: str, names: list[str]) -> int:
    heard = set(_words(text))
    return sum(1 for name in names if name.lower() in heard)


def _run(real, raw: bytes, *, with_context: bool) -> str:
    if with_context:
        result = real.transcribe_bytes(raw, context=CONTEXT, vocab=VOCAB)
    else:
        result = real.transcribe_bytes(raw)
    assert isinstance(result, dict) and "text" in result, result
    return result["text"]


def test_context_improves_or_matches_name_accuracy(clips, real_stt):
    rows = []
    totals = {"ref": 0, "edits_no": 0, "edits_ctx": 0, "names": 0, "hits_no": 0, "hits_ctx": 0, "ref_words": 0}
    for raw, (ref_text, names) in zip(clips, CLIPS):
        no_ctx = _run(real_stt, raw, with_context=False)
        with_ctx = _run(real_stt, raw, with_context=True)

        ref_words = _words(ref_text)
        e_no = _edit_distance(ref_words, _words(no_ctx))
        e_ctx = _edit_distance(ref_words, _words(with_ctx))
        h_no = _name_hits(no_ctx, names)
        h_ctx = _name_hits(with_ctx, names)

        totals["ref_words"] += len(ref_words)
        totals["edits_no"] += e_no
        totals["edits_ctx"] += e_ctx
        totals["names"] += len(names)
        totals["hits_no"] += h_no
        totals["hits_ctx"] += h_ctx
        rows.append((ref_text, no_ctx, with_ctx, e_no / len(ref_words), e_ctx / len(ref_words), h_no, h_ctx, len(names)))

    wer_no = totals["edits_no"] / totals["ref_words"]
    wer_ctx = totals["edits_ctx"] / totals["ref_words"]
    acc_no = totals["hits_no"] / totals["names"]
    acc_ctx = totals["hits_ctx"] / totals["names"]

    print("\nSPEC v1.3 context-aware STT accuracy (synthesized clips, base.en, in-process)")
    print(f"{'reference':<46} {'WER no-ctx':>10} {'WER ctx':>8} {'names no-ctx':>13} {'names ctx':>10}")
    for ref_text, _no, _ctx, w_no, w_ctx, h_no, h_ctx, n in rows:
        print(f"{ref_text[:46]:<46} {w_no:>10.2f} {w_ctx:>8.2f} {f'{h_no}/{n}':>13} {f'{h_ctx}/{n}':>10}")
    print(f"{'TOTAL':<46} {wer_no:>10.2f} {wer_ctx:>8.2f} {f'{totals['hits_no']}/{totals['names']}':>13} "
          f"{f'{totals['hits_ctx']}/{totals['names']}':>10}")
    print(f"name accuracy: without context {acc_no:.2f}, with context {acc_ctx:.2f}")
    for ref_text, no_ctx, with_ctx, *_rest in rows:
        print(f"  ref : {ref_text}\n  no  : {no_ctx}\n  ctx : {with_ctx}")

    assert acc_ctx >= acc_no, f"context lowered name accuracy: {acc_ctx:.2f} < {acc_no:.2f}"
    assert acc_ctx >= MIN_NAME_ACCURACY, f"name accuracy with context {acc_ctx:.2f} < {MIN_NAME_ACCURACY}"
