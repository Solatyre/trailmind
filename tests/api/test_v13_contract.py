"""SPEC v1.3 contract checks that go through the HTTP API (TestClient, temp SQLite).

Anchor: X-TrailMind-Now 2026-11-28T08:00:00 (via the `now` fixture in tests/conftest.py).
"""
from __future__ import annotations


def _demo_transcript(client, key: str) -> str:
    demos = client.get("/api/demos").json()
    return next(d["transcript"] for d in demos if d["key"] == key)


def test_thesis_sprint_flags_seminar_and_supervisor_double_booking(client, now):
    """The demo says 'I double booked myself': the research methods seminar and the supervisor meeting are both
    Tuesday 10:00, so the dump must carry an overlap gap that references both tasks."""
    r = client.post("/api/dumps", json={"transcript": _demo_transcript(client, "thesis-sprint")}, headers=now)
    assert r.status_code == 200, r.text
    dump = r.json()

    seminar = next(t for t in dump["tasks"] if "research methods seminar" in t["text"].lower())
    meeting = next(t for t in dump["tasks"] if "supervisor meeting" in t["text"].lower())
    assert seminar["when_iso"] == meeting["when_iso"] == "2026-12-01T10:00:00", (seminar, meeting)

    overlaps = [
        g for g in dump["gaps"]
        if g["kind"] == "overlap" and {seminar["id"], meeting["id"]} <= set(g["task_ids"])
    ]
    assert overlaps, f"expected an overlap gap for the double booking, got gaps: {dump['gaps']}"


def test_vent_mode_draft_gating_mindmap_cap_and_coaching_gaps(client, now):
    # 1. No explicit communication verbs -> draft_task_ids == []
    r_no_comm = client.post(
        "/api/dumps",
        json={"transcript": "Buy printer ink and finish the literature review by Friday.", "mode": "babble"},
        headers=now,
    )
    assert r_no_comm.status_code == 200, r_no_comm.text
    d_no_comm = r_no_comm.json()
    assert d_no_comm["mode"] == "babble"
    assert d_no_comm["draft_task_ids"] == []
    assert "!" not in d_no_comm.get("validation", "")
    node_ids = {n["id"] for n in d_no_comm["mindmap"]["nodes"]}
    for node in d_no_comm["mindmap"]["nodes"]:
        assert node["level"] in (0, 1, 2), node
        if node.get("parent_id"):
            assert node["parent_id"] in node_ids, node
    labels_no_comm = [n["label"] for n in d_no_comm["mindmap"]["nodes"]]
    assert any("literature review by Friday" in lbl for lbl in labels_no_comm), labels_no_comm
    for g in d_no_comm["gaps"]:
        assert "!" not in g["question"]
        assert len(g["question"].split()) < 14, g

    # 2. Explicit communication verb -> draft_task_ids non-empty
    r_comm = client.post(
        "/api/dumps",
        json={"transcript": "Um, I just feel like maybe I should email Dr Patel about the draft, you know, and buy printer ink.", "mode": "babble"},
        headers=now,
    )
    assert r_comm.status_code == 200, r_comm.text
    d_comm = r_comm.json()
    assert len(d_comm["draft_task_ids"]) >= 1
    comm_labels = [n["label"].lower() for n in d_comm["mindmap"]["nodes"]]
    assert any("dr patel" in lbl and "um" not in lbl and "you know" not in lbl for lbl in comm_labels), comm_labels

    # 3. Vent mode -> validation, Out of control / What I can do branches
    r_vent = client.post(
        "/api/dumps",
        json={
            "transcript": "I am so overwhelmed and behind, my head is spinning and I can't cope with everything.",
            "mode": "vent",
        },
        headers=now,
    )
    assert r_vent.status_code == 200, r_vent.text
    d_vent = r_vent.json()
    assert d_vent["mode"] == "vent"
    assert d_vent.get("validation") and "!" not in d_vent["validation"]
    labels = {n["label"] for n in d_vent["mindmap"]["nodes"]}
    assert "Out of control" in labels or "What I can do" in labels, labels
