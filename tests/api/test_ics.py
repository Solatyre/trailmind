"""RFC 5545 checks on GET /api/dumps/{id}/export.ics."""
from __future__ import annotations

import re

from tests.helpers import ics_unfold

TIMED = "Call Sarah at 2pm. Dentist appointment at 3pm."
LONG = (
    "Draft the very long quarterly research summary covering every single funding "
    "stream, the reviewer comments from last spring, and the budget table at 4pm."
)


def _ics(client, now, transcript):
    r = client.post("/api/dumps", json={"transcript": transcript}, headers=now)
    assert r.status_code == 200, r.text
    dump_id = r.json()["id"]
    ics = client.get(f"/api/dumps/{dump_id}/export.ics")
    assert ics.status_code == 200, ics.text
    return ics


def _events(lines):
    events, current = [], None
    for line in lines:
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT":
            events.append(current)
            current = None
        elif current is not None and ":" in line:
            name, value = line.split(":", 1)
            current[name.split(";")[0]] = value
    return events


def test_crlf_only_line_endings(client, now):
    raw = _ics(client, now, TIMED).content
    assert raw.count(b"\n") == raw.count(b"\r\n"), "every LF must be part of a CRLF"
    assert raw.endswith(b"\r\n")


def test_calendar_envelope_and_required_properties(client, now):
    raw = _ics(client, now, TIMED).content.decode("utf-8")
    lines = ics_unfold(raw)
    assert lines[0] == "BEGIN:VCALENDAR"
    assert lines[-1] == "END:VCALENDAR"
    assert "VERSION:2.0" in lines
    assert any(line.startswith("PRODID:") for line in lines)

    events = _events(lines)
    assert len(events) >= 2, "two timed tasks should yield two VEVENTs"
    uids = set()
    for ev in events:
        for key in ("UID", "DTSTAMP", "DTSTART", "DTEND"):
            assert key in ev, f"VEVENT missing {key}: {ev}"
        assert ev["UID"], "UID must not be empty"
        uids.add(ev["UID"])
        assert re.match(r"^\d{8}T\d{6}Z?$", ev["DTSTAMP"]), ev["DTSTAMP"]
        assert re.match(r"^\d{8}T\d{6}Z?$", ev["DTSTART"]), ev["DTSTART"]
        assert re.match(r"^\d{8}T\d{6}Z?$", ev["DTEND"]), ev["DTEND"]
        assert ev["DTEND"] > ev["DTSTART"], ev
    assert len(uids) == len(events), "UIDs must be unique per event"


def test_dtstart_matches_anchor_for_2pm(client, now):
    raw = _ics(client, now, "Call Sarah at 2pm.").content.decode("utf-8")
    events = _events(ics_unfold(raw))
    assert events, "expected a VEVENT for a timed call"
    assert any(ev["DTSTART"].startswith("20261128T140000") for ev in events), events


def test_long_lines_are_folded_to_75_octets(client, now):
    raw = _ics(client, now, LONG).content
    physical = raw.split(b"\r\n")
    assert all(len(line) <= 75 for line in physical), [
        len(line) for line in physical if len(line) > 75
    ]
    assert any(line.startswith(b" ") for line in physical), "long SUMMARY should be folded"
    unfolded = "\r\n".join(ics_unfold(raw.decode("utf-8")))
    assert "quarterly research summary" in unfolded


def test_text_values_escape_comma_and_semicolon(client, now):
    raw = _ics(client, now, "Call Sarah at 2pm; then buy milk, eggs, and bread.").content.decode("utf-8")
    for line in ics_unfold(raw):
        if line.startswith(("SUMMARY", "DESCRIPTION")):
            value = line.split(":", 1)[1]
            assert not re.search(r"(?<!\\)[,;]", value), f"unescaped separator in: {line}"
