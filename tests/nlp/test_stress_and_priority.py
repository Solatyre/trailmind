"""Stress scoring thresholds (35 and 65), level-driven tone and priority promotion."""
from __future__ import annotations

import pytest

from tests.helpers import assert_dump_shape

CALM = "Buy oat milk and stamps on the way home."
STRESSED = (
    "URGENT!!! ASAP!!! I am so behind, I can't cope, it's too much and I'm panicking!!! "
    "Email the landlord. Finish the report by Friday."
)
BATTERY = [
    CALM,
    "Water the plants on Sunday.",
    "Reply to Maya when you have a minute.",
    "I'm behind on everything and it's urgent ASAP.",
    STRESSED,
    "Overwhelmed. Too much. Can't cope. Behind. Urgent. ASAP. Panicking!!!",
    "Stuff. Things. More stuff!!! More!!! More!!!",
]


def _preview(client, now, text):
    r = client.post("/api/dumps/0/parse-preview", json={"transcript": text}, headers=now)
    assert r.status_code == 200, r.text
    dump = r.json()
    assert_dump_shape(dump)
    return dump


def _expected_level(score: int) -> str:
    if score >= 65:
        return "overwhelmed"
    if score >= 35:
        return "elevated"
    return "calm"


@pytest.mark.parametrize("text", BATTERY)
def test_level_matches_score_thresholds_35_and_65(client, now, text):
    stress = _preview(client, now, text)["stress"]
    assert 0 <= stress["score"] <= 100
    assert stress["level"] == _expected_level(stress["score"]), stress


def test_calm_transcript_is_calm_and_below_35(client, now):
    stress = _preview(client, now, CALM)["stress"]
    assert stress["level"] == "calm"
    assert stress["score"] < 35


def test_stress_cues_raise_score_above_calm_baseline(client, now):
    calm = _preview(client, now, CALM)["stress"]["score"]
    stressed = _preview(client, now, STRESSED)["stress"]
    assert stressed["score"] > calm
    assert stressed["level"] in ("elevated", "overwhelmed")
    assert stressed["cues"], "stressed transcript should report cues"


def test_peak_district_demo_is_overwhelmed_at_65_or_more(client, now):
    demos = {d["key"]: d for d in client.get("/api/demos").json()}
    stress = _preview(client, now, demos["peak-district"]["transcript"])["stress"]
    assert stress["score"] >= 65
    assert stress["level"] == "overwhelmed"


def test_calm_dump_keeps_calm_tone_on_every_task(client, now):
    dump = _preview(client, now, CALM)
    assert dump["stress"]["level"] == "calm"
    assert all(t["tone"] == "calm" for t in dump["tasks"])


def test_overwhelmed_dump_promotes_priority_and_sets_tone(client, now):
    dump = _preview(client, now, STRESSED)
    assert dump["stress"]["level"] in ("elevated", "overwhelmed")
    assert any(t["tone"] != "calm" for t in dump["tasks"]), "stress should set a non-calm tone"
    if dump["stress"]["level"] == "overwhelmed":
        assert min(t["priority"] for t in dump["tasks"]) == 1, "top priority must be promoted"


def test_pure_venting_and_past_anecdote_produce_zero_tasks_but_keep_stress(client, now):
    transcript = (
        "I'm so tired today. My head is spinning. Honestly everything feels like a lot right now. "
        "I just needed to get this off my chest. I don't even know where to start. "
        "I was walking past the Diamond earlier and it was pouring."
    )
    dump = _preview(client, now, transcript)
    assert dump["tasks"] == [], f"expected zero tasks for pure venting, got {dump['tasks']}"
    assert dump["stress"]["score"] > 0


def test_mixed_venting_and_soft_friend_phrasing_extracts_real_commitments(client, now):
    transcript = (
        "Honestly everything feels like a lot right now, I'm so tired today. "
        "My presentation is on Friday and I haven't started. "
        "Dr Patel wants the draft by Tuesday. "
        "Rent's due Monday. "
        "I've got that dentist thing at 2pm."
    )
    dump = _preview(client, now, transcript)
    texts = [t["text"] for t in dump["tasks"]]
    assert len(texts) == 4, texts
    assert any("presentation" in t.lower() for t in texts)
    assert any("dr patel" in t.lower() and "draft" in t.lower() for t in texts)
    assert any("rent" in t.lower() for t in texts)
    assert any("dentist" in t.lower() for t in texts)
    assert not any("tired" in t.lower() or "feels like a lot" in t.lower() for t in texts)
