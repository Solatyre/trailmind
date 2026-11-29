"""SPEC v1.2 endpoints: DELETE dump, add task, voice_stress on create, STT status and transcribe.

The transcribe test only sends an empty body; no Whisper model is ever loaded here
(tests/conftest.py stubs the model loader).
"""
from __future__ import annotations

from tests.helpers import assert_dump_shape, assert_error_envelope, assert_task_shape

TRANSCRIPT = "Email the landlord about the deposit."


def _create(client, now, transcript=TRANSCRIPT, **extra):
    body = {"transcript": transcript, **extra}
    r = client.post("/api/dumps", json=body, headers=now)
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ DELETE /api/dumps/{id}
def test_delete_dump_returns_ok_and_removes_it(client, now):
    dump = _create(client, now)
    r = client.delete(f"/api/dumps/{dump['id']}")
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "deleted_id": dump["id"]}
    assert_error_envelope(client.get(f"/api/dumps/{dump['id']}"), 404, "not_found")
    ids = [d["id"] for d in client.get("/api/dumps").json()]
    assert dump["id"] not in ids


def test_delete_unknown_dump_is_404_envelope(client):
    assert_error_envelope(client.delete("/api/dumps/999999"), 404, "not_found")


def test_delete_twice_second_is_404(client, now):
    dump = _create(client, now)
    assert client.delete(f"/api/dumps/{dump['id']}").status_code == 200
    assert_error_envelope(client.delete(f"/api/dumps/{dump['id']}"), 404, "not_found")


# ------------------------------------------------------------------ POST /api/dumps/{id}/tasks
def test_add_task_returns_201_with_task_shape(client, now):
    dump = _create(client, now)
    r = client.post(
        f"/api/dumps/{dump['id']}/tasks",
        json={"title": "Buy batteries for the torch", "priority": 2},
        headers=now,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert set(body) >= {"task", "dump"}, body
    task = body["task"]
    assert_task_shape(task)
    assert task["text"] == "Buy batteries for the torch"
    assert task["priority"] == 2

    returned_ids = {t["id"] for t in body["dump"]["tasks"]}
    assert task["id"] in returned_ids, "response dump must contain the new task"

    listed = client.get(f"/api/dumps/{dump['id']}").json()["tasks"]
    assert task["id"] in {t["id"] for t in listed}, "added task must persist on the dump"


def test_add_task_accepts_text_alias_and_when_text(client, now):
    dump = _create(client, now)
    r = client.post(
        f"/api/dumps/{dump['id']}/tasks",
        json={"text": "Call the dentist", "when_text": "tomorrow morning", "duration_min": 15},
        headers=now,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert set(body) >= {"task", "dump"}, body
    task = body["task"]
    assert_task_shape(task)
    assert task["text"] == "Call the dentist"
    assert task["duration_min"] == 15
    assert task["id"] in {t["id"] for t in body["dump"]["tasks"]}, "response dump must contain the new task"


def test_add_task_to_unknown_dump_is_404(client, now):
    assert_error_envelope(
        client.post("/api/dumps/999999/tasks", json={"title": "Orphan"}, headers=now), 404, "not_found"
    )


def test_add_task_without_title_is_422(client, now):
    dump = _create(client, now)
    assert_error_envelope(
        client.post(f"/api/dumps/{dump['id']}/tasks", json={"priority": 1}, headers=now), 422, "validation_error"
    )


# ------------------------------------------------------------------ POST /api/dumps voice_stress
def test_create_dump_with_voice_stress_raises_stress_and_flags_voice(client, now):
    dump = _create(client, now, voice_stress=70)
    assert_dump_shape(dump)
    stress = dump["stress"]
    assert stress["score"] >= 70, stress
    assert stress["level"] == "overwhelmed", stress
    assert stress["voice_detected"] is True, stress
    assert "rushed vocal tone" in stress["cues"], stress


def test_create_dump_without_voice_stress_has_no_voice_flag(client, now):
    dump = _create(client, now)
    assert not dump["stress"].get("voice_detected"), dump["stress"]


def test_voice_stress_out_of_range_is_422(client, now):
    assert_error_envelope(
        client.post("/api/dumps", json={"transcript": TRANSCRIPT, "voice_stress": 101}, headers=now),
        422,
        "validation_error",
    )


# ------------------------------------------------------------------ GET /api/stt/status
def test_stt_status_shape(client):
    r = client.get("/api/stt/status")
    assert r.status_code == 200, r.text
    body = r.json()
    # v1.3 is additive: final_model and final_model_available join the v1.2 keys.
    assert set(body) == {
        "available", "loaded", "engine", "model", "offline", "error", "db_bytes",
        "final_model", "final_model_available",
    }, body
    assert isinstance(body["final_model_available"], bool)
    assert isinstance(body["final_model"], str) and body["final_model"]
    assert isinstance(body["available"], bool)
    assert isinstance(body["loaded"], bool)
    assert body["engine"] == "faster-whisper"
    assert isinstance(body["model"], str) and body["model"]
    assert body["offline"] is True
    assert body["error"] is None or isinstance(body["error"], str)
    assert isinstance(body["db_bytes"], int) and body["db_bytes"] >= 0


# ------------------------------------------------------------------ POST /api/transcribe (empty body only)
def test_transcribe_empty_body_is_empty_text_or_503(client):
    r = client.post("/api/transcribe", content=b"")
    if r.status_code == 503:
        assert r.json()["error"]["code"] == "stt_unavailable", r.text
        return
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["text"] == "", body
    assert body["offline"] is True, body
