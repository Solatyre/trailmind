"""SPEC v1.3 endpoints: learned vocabulary (PATCH learning, GET/DELETE /api/stt/vocab), transcribe
validation (mode, context length, empty body) and the extended /api/stt/status.

No Whisper model is ever loaded here (tests/conftest.py stubs the loader). The empty-body and
validation cases are answered before any audio is decoded.
"""
from __future__ import annotations

from tests.helpers import assert_error_envelope

TRANSCRIPT = "Email the landlord about the deposit."


def _first_task_id(client, now) -> int:
    r = client.post("/api/dumps", json={"transcript": TRANSCRIPT}, headers=now)
    assert r.status_code == 200, r.text
    tasks = r.json()["tasks"]
    assert tasks, "fixture dump must contain at least one task"
    return tasks[0]["id"]


def _vocab_words(client) -> dict:
    r = client.get("/api/stt/vocab")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"words"}, body
    return {item["word"]: item["weight"] for item in body["words"]}


# ------------------------------------------------------------------ learning from PATCH
def test_patch_text_adds_learned_capitalised_word(client, now):
    task_id = _first_task_id(client, now)
    r = client.patch(f"/api/tasks/{task_id}", json={"text": "Text Thaddeus about the tent"}, headers=now)
    assert r.status_code == 200, r.text
    words = _vocab_words(client)
    assert "Thaddeus" in words, words
    assert isinstance(words["Thaddeus"], int) and words["Thaddeus"] >= 1


def test_patch_who_adds_learned_name(client, now):
    task_id = _first_task_id(client, now)
    r = client.patch(f"/api/tasks/{task_id}", json={"who": "Siobhan"}, headers=now)
    assert r.status_code == 200, r.text
    assert "Siobhan" in _vocab_words(client)


def test_patch_status_only_does_not_add_words(client, now):
    task_id = _first_task_id(client, now)
    before = _vocab_words(client)
    r = client.patch(f"/api/tasks/{task_id}", json={"status": "done"}, headers=now)
    assert r.status_code == 200, r.text
    assert _vocab_words(client) == before


# ------------------------------------------------------------------ GET / DELETE /api/stt/vocab
def test_get_vocab_shape(client, now):
    task_id = _first_task_id(client, now)
    client.patch(f"/api/tasks/{task_id}", json={"text": "Text Thaddeus about the tent"}, headers=now)
    body = client.get("/api/stt/vocab").json()
    assert set(body) == {"words"}, body
    assert isinstance(body["words"], list) and body["words"]
    for item in body["words"]:
        assert set(item) == {"word", "weight"}, item
        assert isinstance(item["word"], str) and item["word"]
        assert isinstance(item["weight"], int)


def test_delete_vocab_word_removes_it(client, now):
    task_id = _first_task_id(client, now)
    client.patch(f"/api/tasks/{task_id}", json={"text": "Text Thaddeus about the tent"}, headers=now)
    assert "Thaddeus" in _vocab_words(client)

    r = client.delete("/api/stt/vocab/Thaddeus")
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True}
    assert "Thaddeus" not in _vocab_words(client)


# ------------------------------------------------------------------ POST /api/transcribe validation
def test_transcribe_rejects_bad_mode_with_422_envelope(client):
    # Validation must run before the availability check, so this is 422 whether or not a model exists.
    r = client.post("/api/transcribe?mode=bogus", content=b"")
    assert_error_envelope(r, 422, "validation_error")


def test_transcribe_rejects_context_over_1000_chars(client):
    assert_error_envelope(
        client.post("/api/transcribe", params={"context": "a" * 1001}, content=b""), 422, "validation_error"
    )


def test_transcribe_accepts_context_at_1000_chars_boundary(client):
    # Exactly 1000 chars is allowed: the request must not fail validation (it may still be 503 if no engine).
    r = client.post("/api/transcribe", params={"context": "a" * 1000, "mode": "live"}, content=b"")
    assert r.status_code != 422, r.text


def test_transcribe_empty_body_returns_empty_text_or_503(client):
    r = client.post("/api/transcribe", content=b"")
    if r.status_code == 200:
        body = r.json()
        assert body.get("text") == "", body
        assert body.get("offline") is True, body
    else:
        assert_error_envelope(r, 503, "stt_unavailable")


# ------------------------------------------------------------------ GET /api/stt/status
def test_stt_status_has_final_model_fields(client):
    body = client.get("/api/stt/status").json()
    for key in ("available", "loaded", "engine", "model", "offline", "error", "db_bytes"):
        assert key in body, body
    assert isinstance(body["final_model"], str) and body["final_model"], body
    assert isinstance(body["final_model_available"], bool), body
