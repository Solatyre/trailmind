"""Determinism (same input + X-TrailMind-Now gives same output) and demo transcript expectations."""
from __future__ import annotations

import pytest

from tests.helpers import assert_dump_shape, tasks_matching

NOW_NEXT_WEEK = {"X-TrailMind-Now": "2026-12-05T08:00:00"}


def _preview(client, text, headers):
    r = client.post("/api/dumps/0/parse-preview", json={"transcript": text}, headers=headers)
    assert r.status_code == 200, r.text
    dump = r.json()
    assert_dump_shape(dump)
    return dump


def _demo(client, key):
    demos = {d["key"]: d for d in client.get("/api/demos").json()}
    return demos[key]["transcript"]


def _gap_kinds(dump):
    return {g["kind"] for g in dump["gaps"]}


@pytest.mark.parametrize("key", ["peak-district", "thesis-sprint", "founder-commute"])
def test_parse_preview_is_byte_identical_for_same_input(client, now, key):
    text = _demo(client, key)
    first = client.post("/api/dumps/0/parse-preview", json={"transcript": text}, headers=now)
    second = client.post("/api/dumps/0/parse-preview", json={"transcript": text}, headers=now)
    assert first.status_code == second.status_code == 200
    assert first.content == second.content


def test_now_header_moves_relative_dates(client, now):
    a = _preview(client, "Pay the rent tomorrow morning.", now)
    b = _preview(client, "Pay the rent tomorrow morning.", NOW_NEXT_WEEK)
    assert a["tasks"][0]["when_iso"] == "2026-11-29T09:00:00"
    assert b["tasks"][0]["when_iso"] == "2026-12-06T09:00:00"


def test_persisted_dump_is_deterministic_apart_from_ids_and_timestamps(client, now):
    text = _demo(client, "peak-district")

    def summary():
        r = client.post("/api/dumps", json={"transcript": text}, headers=now)
        assert r.status_code == 200, r.text
        d = r.json()
        tasks = sorted(
            (t["text"], t["when_iso"], t["priority"], t["tone"], t["duration_min"]) for t in d["tasks"]
        )
        gaps = sorted((g["kind"], g["question"]) for g in d["gaps"])
        # Global task ids differ between persisted runs, so map t:<id> / i:<id> to the task's position.
        position = {t["id"]: i for i, t in enumerate(d["tasks"])}

        def normalize(node_id: str) -> str:
            prefix, _, raw = node_id.partition(":")
            if prefix in ("t", "i") and raw.isdigit():
                return f"{prefix}:#{position[int(raw)]}"
            return node_id

        node_ids = [normalize(n["id"]) for n in d["mindmap"]["nodes"]]
        return tasks, gaps, d["stress"], node_ids

    assert summary() == summary()


# --------------------------------------------------------------- demo expectations (SPEC)
def test_peak_district_demo_expectations(client, now):
    dump = _preview(client, _demo(client, "peak-district"), now)
    sarah = tasks_matching(dump, "sarah")
    dentist = tasks_matching(dump, "dentist")
    assert sarah and dentist, [t["text"] for t in dump["tasks"]]
    assert any(t["when_iso"] == "2026-11-28T14:00:00" for t in sarah + dentist)
    assert "overlap" in _gap_kinds(dump), "Sarah vs dentist overlap missing"
    assert "contradiction" in _gap_kinds(dump), "Friday vs Thursday contradiction missing"
    landlord = tasks_matching(dump, "landlord")
    assert landlord, "landlord email missing"
    assert any(
        g["kind"] == "when" and landlord[0]["id"] in g["task_ids"] for g in dump["gaps"]
    ), "landlord email should be missing when"
    assert tasks_matching(dump, "maya"), "text to Maya missing"
    assert dump["stress"]["score"] >= 65


def test_thesis_sprint_demo_expectations(client, now):
    dump = _preview(client, _demo(client, "thesis-sprint"), now)
    assert len(dump["tasks"]) >= 6
    assert {"why", "how"} & _gap_kinds(dump), "why/how gaps missing"


def test_founder_commute_demo_expectations(client, now):
    dump = _preview(client, _demo(client, "founder-commute"), now)
    standup = tasks_matching(dump, "standup")
    call = tasks_matching(dump, "call")
    assert standup and call, [t["text"] for t in dump["tasks"]]
    assert "overlap" in _gap_kinds(dump), "standup vs call overlap missing"
    assert tasks_matching(dump, "investor"), "investor email task missing"
