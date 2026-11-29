"""Every SPEC.md endpoint: status codes, shapes and the error envelope."""
from __future__ import annotations

import csv
import io
import re

from tests.helpers import (
    DEMO_KEYS,
    assert_dump_shape,
    assert_error_envelope,
    assert_task_shape,
    tasks_matching,
)

LANDLORD = "Email the landlord about the deposit."
OVERLAP = "Call Sarah at 2pm. Dentist appointment at 2pm."
INVESTOR = "Send the investor update to Maya."


def create_dump(client, now, transcript, title=None):
    body = {"transcript": transcript}
    if title is not None:
        body["title"] = title
    r = client.post("/api/dumps", json=body, headers=now)
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ health / root / demos
def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "version": "1"}


def test_root_serves_index_html(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")


def test_demos_lists_three_keyed_transcripts(client):
    r = client.get("/api/demos")
    assert r.status_code == 200
    body = r.json()
    assert {d["key"] for d in body} == DEMO_KEYS
    assert len(body) == 3
    for demo in body:
        assert isinstance(demo["title"], str) and demo["title"]
        assert isinstance(demo["transcript"], str) and len(demo["transcript"]) > 40


# ------------------------------------------------------------------ dumps
def test_create_dump_returns_dump_plus_companion(client, now):
    body = create_dump(client, now, LANDLORD, title="Flat")
    assert_dump_shape(body)
    assert body["title"] == "Flat"
    assert body["transcript"] == LANDLORD
    assert isinstance(body["id"], int) and body["id"] > 0
    assert isinstance(body["companion"]["unlocked_now"], list)
    assert "companion" in body


def test_create_dump_without_title_still_has_string_title(client, now):
    body = create_dump(client, now, LANDLORD)
    assert isinstance(body["title"], str)


def test_list_dumps_contains_created_dump_with_task_count(client, now):
    created = create_dump(client, now, OVERLAP, title="Listed")
    r = client.get("/api/dumps")
    assert r.status_code == 200
    items = r.json()
    assert isinstance(items, list)
    match = [i for i in items if i["id"] == created["id"]]
    assert len(match) == 1
    item = match[0]
    assert set(item) >= {"id", "title", "created_at", "task_count"}
    assert item["title"] == "Listed"
    assert item["task_count"] == len(created["tasks"])


def test_get_dump_matches_created_and_omits_companion(client, now):
    created = create_dump(client, now, OVERLAP)
    r = client.get(f"/api/dumps/{created['id']}")
    assert r.status_code == 200
    body = r.json()
    assert_dump_shape(body)
    assert "companion" not in body
    assert body["transcript"] == OVERLAP
    assert [t["text"] for t in body["tasks"]] == [t["text"] for t in created["tasks"]]


def test_get_unknown_dump_is_404_envelope(client):
    assert_error_envelope(client.get("/api/dumps/999999"), 404, "not_found")


def test_parse_preview_is_non_persisting_and_uses_1_based_ids(client, now):
    before = client.get("/api/dumps").json()
    r = client.post(
        "/api/dumps/0/parse-preview", json={"transcript": OVERLAP}, headers=now
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert_dump_shape(body)
    assert "companion" not in body
    assert [t["id"] for t in body["tasks"]] == list(range(1, len(body["tasks"]) + 1))
    assert [g["id"] for g in body["gaps"]] == list(range(1, len(body["gaps"]) + 1))
    after = client.get("/api/dumps").json()
    assert len(after) == len(before), "parse-preview must not persist"


# ------------------------------------------------------------------ PATCH tasks
def test_patch_task_status_and_fields(client, now):
    dump = create_dump(client, now, LANDLORD)
    task_id = dump["tasks"][0]["id"]

    r = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    assert r.status_code == 200, r.text
    assert_task_shape(r.json())
    assert r.json()["status"] == "done"

    r = client.patch(
        f"/api/tasks/{task_id}",
        json={
            "text": "Email landlord about deposit",
            "category": "admin",
            "who": "Landlord",
            "when_iso": "2026-11-30T10:00:00",
            "priority": 2,
        },
    )
    assert r.status_code == 200, r.text
    patched = r.json()
    assert_task_shape(patched)
    assert patched["text"] == "Email landlord about deposit"
    assert patched["category"] == "admin"
    assert patched["who"] == "Landlord"
    assert patched["when_iso"] == "2026-11-30T10:00:00"
    assert patched["priority"] == 2

    persisted = client.get(f"/api/dumps/{dump['id']}").json()
    stored = next(t for t in persisted["tasks"] if t["id"] == task_id)
    assert stored["status"] == "done"
    assert stored["when_iso"] == "2026-11-30T10:00:00"


def test_patch_unknown_task_is_404_envelope(client):
    assert_error_envelope(client.patch("/api/tasks/999999", json={"status": "done"}), 404, "not_found")


def test_patch_invalid_status_and_priority_are_422(client, now):
    dump = create_dump(client, now, LANDLORD)
    task_id = dump["tasks"][0]["id"]
    assert_error_envelope(
        client.patch(f"/api/tasks/{task_id}", json={"status": "maybe"}), 422, "validation_error"
    )
    assert_error_envelope(
        client.patch(f"/api/tasks/{task_id}", json={"priority": 9}), 422, "validation_error"
    )


# ------------------------------------------------------------------ answer gaps
def test_answer_gap_resolves_it_and_returns_dump(client, now):
    dump = create_dump(client, now, LANDLORD)
    gap = next(g for g in dump["gaps"] if g["kind"] == "when")
    r = client.post(
        f"/api/dumps/{dump['id']}/answer",
        json={"gap_id": gap["id"], "answer": "Friday at 10am"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert_dump_shape(body)
    answered = next(g for g in body["gaps"] if g["id"] == gap["id"])
    assert answered["resolved"] is True


def test_answer_on_unknown_dump_is_404_envelope(client):
    assert_error_envelope(
        client.post("/api/dumps/999999/answer", json={"gap_id": 1, "answer": "x"}),
        404,
        "not_found",
    )


# ------------------------------------------------------------------ schedule / resolve
def test_schedule_shape_and_conflict_count(client, now):
    dump = create_dump(client, now, OVERLAP)
    r = client.get(f"/api/dumps/{dump['id']}/schedule")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) >= {"blocks", "conflicts"}
    for block in body["blocks"]:
        assert set(block) >= {"task_id", "start_iso", "end_iso", "conflict"}
        assert isinstance(block["conflict"], bool)
    assert body["conflicts"] == sum(1 for b in body["blocks"] if b["conflict"])
    assert body["conflicts"] >= 1


def test_resolve_overlaps_clears_conflicts(client, now):
    dump = create_dump(client, now, OVERLAP)
    r = client.post(f"/api/dumps/{dump['id']}/resolve-overlaps")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) >= {"blocks", "moved", "conflicts"}
    assert body["conflicts"] == 0
    assert len(body["moved"]) >= 1
    for move in body["moved"]:
        assert set(move) >= {"task_id", "from_iso", "to_iso"}
    after = client.get(f"/api/dumps/{dump['id']}/schedule").json()
    assert after["conflicts"] == 0


# ------------------------------------------------------------------ exports
def test_export_csv_header_and_row_count(client, now):
    dump = create_dump(client, now, "Email the landlord. Call Sarah at 2pm.")
    r = client.get(f"/api/dumps/{dump['id']}/export.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0] == ["Task", "Category", "Who", "When", "Priority", "Tone", "Status"]
    assert len(rows) - 1 == len(dump["tasks"])
    assert all(len(row) == 7 for row in rows)


def test_export_md_is_notion_table(client, now):
    dump = create_dump(client, now, "Email the landlord. Call Sarah at 2pm.")
    r = client.get(f"/api/dumps/{dump['id']}/export.md")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/markdown")
    lines = [ln for ln in r.text.splitlines() if ln.strip().startswith("|")]
    assert len(lines) >= len(dump["tasks"]) + 2  # header + separator + rows
    header = lines[0].lower()
    assert "task" in header and "category" in header
    assert re.search(r"-{3,}", lines[1]), f"second line must be the Notion separator row: {lines[1]}"


def test_export_ics_content_type(client, now):
    dump = create_dump(client, now, OVERLAP)
    r = client.get(f"/api/dumps/{dump['id']}/export.ics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/calendar")
    assert b"BEGIN:VCALENDAR" in r.content


def test_export_unknown_dump_is_404(client):
    for suffix in ("export.ics", "export.csv", "export.md"):
        assert_error_envelope(client.get(f"/api/dumps/999999/{suffix}"), 404, "not_found")


# ------------------------------------------------------------------ drafts
def test_drafts_shape_and_uri_formats(client, now):
    dump = create_dump(client, now, INVESTOR)
    task = tasks_matching(dump, "investor")[0]
    r = client.post(
        "/api/drafts",
        json={"dump_id": dump["id"], "task_id": task["id"], "tone": "friendly"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) >= {"email", "sms", "mailto", "sms_uri"}
    assert set(body["email"]) >= {"to_hint", "subject", "body"}
    assert isinstance(body["email"]["subject"], str) and body["email"]["subject"]
    assert isinstance(body["email"]["body"], str) and body["email"]["body"]
    assert isinstance(body["sms"]["body"], str) and body["sms"]["body"]
    assert body["mailto"].startswith("mailto:?subject=")
    assert "&body=" in body["mailto"]
    assert body["sms_uri"].startswith("sms:?&body=")
    assert " " not in body["mailto"] and " " not in body["sms_uri"], "URIs must be percent-encoded"


def test_drafts_accept_all_three_tones(client, now):
    dump = create_dump(client, now, INVESTOR)
    task = tasks_matching(dump, "investor")[0]
    for tone in ("friendly", "concise", "formal"):
        r = client.post(
            "/api/drafts", json={"dump_id": dump["id"], "task_id": task["id"], "tone": tone}
        )
        assert r.status_code == 200, (tone, r.text)


def test_drafts_invalid_tone_is_422(client, now):
    dump = create_dump(client, now, INVESTOR)
    task = tasks_matching(dump, "investor")[0]
    assert_error_envelope(
        client.post("/api/drafts", json={"dump_id": dump["id"], "task_id": task["id"], "tone": "rude"}),
        422,
        "validation_error",
    )


# ------------------------------------------------------------------ handoff
def test_handoff_round_trip(client, now):
    dump = create_dump(client, now, OVERLAP, title="Hand me over")
    r = client.post(f"/api/dumps/{dump['id']}/handoff")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) >= {"url", "svg", "bytes"}
    assert isinstance(body["bytes"], int) and body["bytes"] > 0
    assert "<svg" in body["svg"]
    m = re.match(r"^http://(127\.0\.0\.1|localhost|\d{1,3}(\.\d{1,3}){3}):8006/#h=([A-Za-z0-9_-]+)$", body["url"])
    assert m, f"unexpected handoff url: {body['url']}"
    payload = m.group(3)

    imported = client.post("/api/handoff/import", json={"payload": payload})
    assert imported.status_code == 200, imported.text
    imp = imported.json()
    assert_dump_shape(imp)
    assert imp["transcript"] == OVERLAP


# ------------------------------------------------------------------ companion shape
def test_companion_state_shape_and_formulas(client):
    r = client.get("/api/companion")
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"xp", "dumps", "level", "next_unlock_in", "unlocked", "equipped", "catalog"}
    assert set(body["equipped"]) >= {"hat", "outfit", "glasses", "companion", "backdrop"}
    assert body["level"] == 1 + body["dumps"] // 2
    assert body["next_unlock_in"] == 2 - (body["dumps"] % 2)


def test_companion_equip_null_unequips(client, now):
    # Make sure at least one item is unlocked, then equip and unequip it.
    while client.get("/api/companion").json()["dumps"] < 2:
        create_dump(client, now, LANDLORD)
    state = client.get("/api/companion").json()
    item = state["unlocked"][0]
    r = client.post("/api/companion/equip", json={"slot": item["slot"], "item_id": item["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["equipped"][item["slot"]] == item["id"]
    r = client.post("/api/companion/equip", json={"slot": item["slot"], "item_id": None})
    assert r.status_code == 200, r.text
    assert r.json()["equipped"][item["slot"]] is None


# ------------------------------------------------------------------ error envelope
def test_validation_error_uses_envelope_not_fastapi_default(client):
    r = client.post("/api/dumps", json={})
    assert_error_envelope(r, 422, "validation_error")
    assert "detail" not in r.json()


def test_unknown_api_route_uses_envelope(client):
    assert_error_envelope(client.get("/api/this-does-not-exist"), 404, "not_found")
