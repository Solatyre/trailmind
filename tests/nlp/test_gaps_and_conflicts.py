"""Gap detection (who/when/why/how), overlap and contradiction, via parse-preview."""
from __future__ import annotations

from tests.helpers import assert_dump_shape, tasks_matching


def _preview(client, now, text):
    r = client.post("/api/dumps/0/parse-preview", json={"transcript": text}, headers=now)
    assert r.status_code == 200, r.text
    dump = r.json()
    assert_dump_shape(dump)
    return dump


def _gaps(dump, kind):
    return [g for g in dump["gaps"] if g["kind"] == kind]


def test_missing_when_gap_for_landlord_email(client, now):
    dump = _preview(client, now, "Email the landlord about the deposit.")
    task = tasks_matching(dump, "landlord")[0]
    when_gaps = [g for g in _gaps(dump, "when") if task["id"] in g["task_ids"]]
    assert when_gaps, f"expected a 'when' gap for the landlord email: {dump['gaps']}"
    gap = when_gaps[0]
    assert gap["resolved"] is False
    assert isinstance(gap["question"], str) and gap["question"]
    assert gap["options"] is None or isinstance(gap["options"], list)
    assert gap["id"] in task["gap_ids"], "task must reference the gap it is part of"


def test_gap_ids_are_one_based_and_cross_reference_tasks(client, now):
    dump = _preview(client, now, "Email the landlord about the deposit. Call Sarah at 2pm.")
    assert [g["id"] for g in dump["gaps"]] == list(range(1, len(dump["gaps"]) + 1))
    for task in dump["tasks"]:
        for gid in task["gap_ids"]:
            gap = next(g for g in dump["gaps"] if g["id"] == gid)
            assert task["id"] in gap["task_ids"]


def test_overlap_between_two_2pm_tasks(client, now):
    dump = _preview(client, now, "Call Sarah at 2pm. Dentist appointment at 2pm.")
    sarah = tasks_matching(dump, "sarah")[0]
    dentist = tasks_matching(dump, "dentist")[0]
    overlaps = _gaps(dump, "overlap")
    assert overlaps, f"expected overlap gap: {dump['gaps']}"
    assert any({sarah["id"], dentist["id"]} <= set(g["task_ids"]) for g in overlaps)


def test_no_overlap_when_times_are_disjoint(client, now):
    dump = _preview(client, now, "Call Sarah at 2pm. Dentist appointment at 4pm.")
    assert _gaps(dump, "overlap") == []


def test_friday_vs_thursday_contradiction(client, now):
    dump = _preview(
        client,
        now,
        "Send the grant report by Thursday. Send the grant report by Friday.",
    )
    contradictions = _gaps(dump, "contradiction")
    assert contradictions, f"expected contradiction gap: {dump['gaps']}"
    assert len(contradictions[0]["task_ids"]) == 2


def test_why_or_how_gaps_for_thesis_style_tasks(client, now):
    dump = _preview(
        client,
        now,
        "Finish the literature review chapter. Rewrite the methods section. "
        "Submit the thesis draft to Dr Patel. Fix the figures. Book the viva room. "
        "Reply to the examiner comments.",
    )
    assert len(dump["tasks"]) >= 6
    assert _gaps(dump, "why") or _gaps(dump, "how"), "expected why/how gaps on thesis tasks"
