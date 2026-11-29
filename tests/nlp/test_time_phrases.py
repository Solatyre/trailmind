"""Time-phrase parsing, exercised via POST /api/dumps/0/parse-preview (no module imports needed).

Anchor: X-TrailMind-Now = 2026-11-28T08:00:00 (a Saturday).
Assumption flagged to Lead: bare 'half past two' / 'quarter to five' resolve to the
afternoon (14:30 / 16:45), matching the business-hours default for hours 1-6.
"""
from __future__ import annotations

import datetime as dt

import pytest

from tests.helpers import assert_dump_shape, tasks_matching

ANCHOR_DATE = "2026-11-28"


def _preview(client, now, text):
    r = client.post("/api/dumps/0/parse-preview", json={"transcript": text}, headers=now)
    assert r.status_code == 200, r.text
    body = r.json()
    assert_dump_shape(body)
    return body


def _first_timed(dump):
    timed = [t for t in dump["tasks"] if t["when_iso"]]
    assert timed, f"no timed task in {dump['tasks']}"
    return timed[0]


@pytest.mark.parametrize(
    "phrase, expected",
    [
        ("half past two", "2026-11-28T14:30:00"),
        ("quarter to five", "2026-11-28T16:45:00"),
        ("2pm", "2026-11-28T14:00:00"),
        ("14:00", "2026-11-28T14:00:00"),
        ("noon", "2026-11-28T12:00:00"),
        ("tonight", "2026-11-28T19:00:00"),
        ("tomorrow morning", "2026-11-29T09:00:00"),
    ],
)
def test_time_phrase_resolves_against_anchor(client, now, phrase, expected):
    dump = _preview(client, now, f"Call the vet {phrase}.")
    task = _first_timed(dump)
    assert task["when_iso"] == expected


def test_weekday_resolves_to_a_future_matching_weekday(client, now):
    dump = _preview(client, now, "Send the grant report on Friday.")
    task = _first_timed(dump)
    day = dt.date.fromisoformat(task["when_iso"][:10])
    assert day.weekday() == 4, "Friday must resolve to a Friday"
    assert day >= dt.date.fromisoformat(ANCHOR_DATE)


def test_thursday_resolves_to_thursday(client, now):
    dump = _preview(client, now, "Send the grant report on Thursday.")
    task = _first_timed(dump)
    assert dt.date.fromisoformat(task["when_iso"][:10]).weekday() == 3


def test_default_duration_is_30_and_60_for_calls_and_appointments(client, now):
    dump = _preview(
        client,
        now,
        "Water the plants. Call Sarah at 2pm. Dentist appointment at 3pm.",
    )
    plant = tasks_matching(dump, "plant")[0]
    sarah = tasks_matching(dump, "sarah")[0]
    dentist = tasks_matching(dump, "dentist")[0]
    assert plant["duration_min"] == 30
    assert sarah["duration_min"] == 60
    assert dentist["duration_min"] == 60


def test_naive_iso_format_no_timezone_suffix(client, now):
    dump = _preview(client, now, "Call the vet at 2pm.")
    for task in dump["tasks"]:
        if task["when_iso"] is not None:
            assert "Z" not in task["when_iso"] and "+" not in task["when_iso"]
            assert len(task["when_iso"]) == 19
