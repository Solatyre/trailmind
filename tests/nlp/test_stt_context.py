"""SPEC v1.3 context-aware speech-to-text: api.stt_context is pure stdlib and deterministic.

vocabulary() reads a temp database through the existing `client` fixture (dumps are created via
POST /api/dumps). build_prompt() and correct() are pure functions and need no database.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

from api import db
from api.stt_context import build_prompt, correct, vocabulary

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
VOCAB = ["Sarah", "Maya", "Priya"]
NOW = {"X-TrailMind-Now": "2026-11-28T08:00:00"}  # same anchor as tests/conftest.py


def _dump(client, transcript: str) -> None:
    r = client.post("/api/dumps", json={"transcript": transcript}, headers=NOW)
    assert r.status_code == 200, r.text


def _assert_corrections_shape(corrections) -> None:
    assert isinstance(corrections, list)
    for c in corrections:
        assert set(c) == {"from", "to", "reason"}, c
        assert c["reason"] in {"vocab", "time", "homophone"}, c
        assert isinstance(c["from"], str) and isinstance(c["to"], str)


# ------------------------------------------------------------------ importability (SPEC: stdlib only)
def test_stt_context_imports_without_numpy_or_faster_whisper():
    script = (
        "import sys\n"
        "sys.modules['numpy'] = None\n"
        "sys.modules['faster_whisper'] = None\n"
        "import api.stt_context as s\n"
        "print('ok' if callable(s.correct) and callable(s.build_prompt) and callable(s.vocabulary) else 'bad')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=120
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok", proc.stdout


# ------------------------------------------------------------------ vocabulary()
def test_vocabulary_includes_people_and_task_words(client):
    _dump(client, "Call Priya about the grant.")
    with db.connect() as conn:
        words = vocabulary(conn)
    assert isinstance(words, list)
    assert all(isinstance(w, str) for w in words)
    assert "Priya" in words


def test_vocabulary_is_deduplicated(client):
    _dump(client, "Call Priya about the grant.")
    _dump(client, "Text Priya about lunch.")
    _dump(client, "Email Priya the draft.")
    with db.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO vocab(word, weight, updated_at) VALUES (?, ?, ?)",
            ("Priya", 4, "2026-11-28T08:00:00"),
        )
        conn.commit()
        words = vocabulary(conn)
    assert words.count("Priya") == 1, words
    assert len(words) == len(set(words)), "vocabulary must not contain duplicates"


def test_vocabulary_orders_by_frequency_then_alphabetical(client):
    # Priya appears in three dumps, Abe and Zed once each: Priya first, then Abe before Zed.
    _dump(client, "Call Priya about the grant.")
    _dump(client, "Text Priya about lunch.")
    _dump(client, "Email Priya the draft.")
    _dump(client, "Email Zed about the route.")
    _dump(client, "Email Abe about the route.")
    with db.connect() as conn:
        words = vocabulary(conn)
    assert "Priya" in words and "Abe" in words and "Zed" in words, words
    assert words.index("Priya") < words.index("Abe") < words.index("Zed"), words


def test_vocabulary_is_capped_at_60(client):
    with db.connect() as conn:
        conn.executemany(
            "INSERT INTO vocab(word, weight, updated_at) VALUES (?, ?, ?)",
            [(f"Learned{i:03d}", 1, "2026-11-28T08:00:00") for i in range(80)],
        )
        conn.commit()
        words = vocabulary(conn)
    assert len(words) == 60, len(words)


def test_vocabulary_includes_learned_words(client):
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO vocab(word, weight, updated_at) VALUES (?, ?, ?)",
            ("Thaddeus", 5, "2026-11-28T08:00:00"),
        )
        conn.commit()
        words = vocabulary(conn)
    assert "Thaddeus" in words


def test_vocabulary_is_deterministic(client):
    _dump(client, "Call Priya about the grant.")
    _dump(client, "Email Zed about the route.")
    with db.connect() as conn:
        first = vocabulary(conn)
        second = vocabulary(conn)
    assert first == second


# ------------------------------------------------------------------ build_prompt()
def test_build_prompt_length_is_capped_at_800():
    context = "".join(f"word{i:03d} " for i in range(500))  # far more than 600 chars of preceding speech
    prompt = build_prompt(context, VOCAB)
    assert isinstance(prompt, str)
    assert len(prompt) <= 800, len(prompt)


def test_build_prompt_length_capped_even_with_large_vocab():
    vocab = [f"Person{i:02d}" for i in range(60)]
    prompt = build_prompt("Some preceding speech about the week.", vocab)
    assert len(prompt) <= 800, len(prompt)


def test_build_prompt_includes_names():
    prompt = build_prompt("", VOCAB)
    for name in VOCAB:
        assert name in prompt, prompt


def test_build_prompt_keeps_most_recent_context_last():
    context = "alpha " * 300 + "the very last sentence mentions Maya tomorrow."
    prompt = build_prompt(context, VOCAB)
    assert prompt.rstrip().endswith("tomorrow."), prompt
    assert "the very last sentence mentions Maya tomorrow." in prompt


def test_build_prompt_keeps_short_context_whole():
    context = "Short earlier sentence about the tent."
    prompt = build_prompt(context, VOCAB)
    assert context in prompt


def test_build_prompt_trims_context_at_word_boundary():
    context = "".join(f"word{i:03d} " for i in range(500))
    prompt = build_prompt(context, VOCAB)
    # The last whole word of the context must survive, and the prompt must not end mid-word.
    assert prompt.rstrip().endswith("word499"), prompt[-40:]


def test_build_prompt_is_deterministic():
    context = "Text Maya about the tent. " * 40
    assert build_prompt(context, VOCAB) == build_prompt(context, VOCAB)


# ------------------------------------------------------------------ correct(): vocab / time / homophone
def test_correct_spec_example_vocab_and_time():
    text, corrections = correct("call with Sara at to pm", VOCAB)
    assert text == "call with Sarah at 2pm", text
    _assert_corrections_shape(corrections)
    assert len(corrections) == 2, corrections
    reasons = sorted(c["reason"] for c in corrections)
    assert reasons == ["time", "vocab"], corrections
    vocab_fix = next(c for c in corrections if c["reason"] == "vocab")
    assert vocab_fix["from"] == "Sara" and vocab_fix["to"] == "Sarah", vocab_fix
    time_fix = next(c for c in corrections if c["reason"] == "time")
    assert time_fix["to"] == "2pm", time_fix


def test_correct_for_pm_becomes_4pm():
    text, corrections = correct("see you at for pm", VOCAB)
    assert text == "see you at 4pm", text
    assert [c["reason"] for c in corrections] == ["time"], corrections


def test_correct_half_passed_becomes_half_past():
    text, corrections = correct("Ring Maya at half passed two", VOCAB)
    assert text == "Ring Maya at half past two", text
    assert any(c["reason"] == "time" for c in corrections), corrections


def test_correct_quarter_too_becomes_quarter_to():
    text, corrections = correct("Meet Priya at quarter too five", VOCAB)
    assert text == "Meet Priya at quarter to five", text
    assert any(c["reason"] == "time" for c in corrections), corrections


def test_correct_meat_with_becomes_meet_with():
    text, corrections = correct("I will meat with Priya tomorrow", VOCAB)
    assert text == "I will meet with Priya tomorrow", text
    assert any(c["reason"] == "homophone" for c in corrections), corrections


def test_correct_buy_friday_becomes_by_friday():
    text, corrections = correct("finish the draft buy Friday", VOCAB)
    assert text == "finish the draft by Friday", text
    assert any(c["reason"] == "homophone" for c in corrections), corrections


def test_correct_right_to_person_becomes_write_to():
    text, corrections = correct("send it right to Maya", VOCAB)
    assert text == "send it write to Maya", text
    assert any(c["reason"] == "homophone" for c in corrections), corrections


def test_correct_two_pm_with_dots_becomes_2pm():
    text, corrections = correct("Call Sarah at 2 p.m. about the route", VOCAB)
    assert "2pm" in text and "2 p.m." not in text, text
    assert any(c["to"] == "2pm" for c in corrections), corrections


# ------------------------------------------------------------------ correct(): guards that must NOT change
GUARD_CASES = [
    "I need to finish the report",
    "I want to go",
    "meat pie for dinner",
    "mail the parcel",
    "Maybe we can go for a walk",
    "Call Priya at 2pm",
]


def test_correct_guard_cases_are_unchanged():
    for sentence in GUARD_CASES:
        text, corrections = correct(sentence, VOCAB)
        assert text == sentence, f"changed {sentence!r} -> {text!r}"
        assert corrections == [], f"{sentence!r}: {corrections}"


def test_correct_returns_tuple_and_well_formed_corrections():
    result = correct("call with Sara at to pm", VOCAB)
    assert isinstance(result, tuple) and len(result) == 2
    _assert_corrections_shape(result[1])


# ------------------------------------------------------------------ determinism
def test_correct_is_deterministic():
    sample = "call with Sara at to pm, meat with Maya buy Friday"
    first = correct(sample, VOCAB, context="Planning my week.")
    second = correct(sample, VOCAB, context="Planning my week.")
    assert first == second
