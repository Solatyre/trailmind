"""Offline time-phrase parser (regex and rules).

Understands: 2pm, 2:30 pm, 14:00, at 5, half past two, quarter to five, noon,
tomorrow morning, tonight, weekdays (by Friday, next Tuesday), explicit dates
(28 November), "in 2 hours", "end of day". All results are naive local datetimes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional, Tuple

from .models import ISO_FMT

NUM_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
WD = {
    "monday": 0, "mon": 0, "tuesday": 1, "tues": 1, "tue": 1, "wednesday": 2,
    "wed": 2, "thursday": 3, "thurs": 3, "thur": 3, "thu": 3, "friday": 4,
    "fri": 4, "saturday": 5, "sunday": 6,
}
WD_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8, "aug": 8, "september": 9,
    "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
MON_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
POD = {"morning": (9, 0), "afternoon": (14, 0), "evening": (18, 0), "night": (21, 0)}
MINUTE_WORDS = {"quarter": 15, "half": 30, "five": 5, "ten": 10, "twenty": 20,
                "twenty five": 25, "twenty-five": 25}

_NUM = "|".join(sorted(NUM_WORDS, key=len, reverse=True))
_WD = "|".join(sorted(WD, key=len, reverse=True))
_MON = "|".join(sorted(MONTHS, key=len, reverse=True))

RE_REL_CLOCK = re.compile(
    rf"\b(?P<m>quarter|half|five|ten|twenty[- ]five|twenty)\s+(?P<d>past|to|after|till|until)\s+"
    rf"(?P<h>\d{{1,2}}|{_NUM})\b(?:\s*(?P<ap>am|pm))?"
)
RE_HALF_BRIT = re.compile(rf"\bhalf\s+(?P<h>{_NUM})\b(?!\s+(?:an?|the)\b)")
RE_12 = re.compile(r"\b(?P<h>\d{1,2})(?::(?P<mi>[0-5]\d))?\s?(?P<ap>am|pm)\b")
RE_24 = re.compile(r"(?<![\d:.])(?P<h>[01]?\d|2[0-3]):(?P<mi>[0-5]\d)(?![\d:])")
RE_AT = re.compile(rf"\bat\s+(?P<h>\d{{1,2}}|{_NUM})\b(?![:\d.%])")
RE_WORDCLOCK = re.compile(r"\b(?P<w>noon|midday|lunchtime|lunch time|eod|end of (?:the )?day)\b")
RE_REL = re.compile(
    rf"\bin\s+(?P<n>\d+|an?|{_NUM}|half an?)\s+(?P<u>minutes?|mins?|hours?|hrs?|days?|weeks?|months?)\b"
)
RE_WEEKDAY = re.compile(rf"\b(?:(?P<mod>next|this|on|by|before|until|every)\s+)?(?P<wd>{_WD})\b")
RE_DM = re.compile(rf"\b(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?(?P<mon>{_MON})\b")
RE_MD = re.compile(rf"\b(?P<mon>{_MON})\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\b")
RE_POD = re.compile(r"\b(?P<p>morning|afternoon|evening|night)\b")

RE_DURATION = re.compile(
    r"(?<!\bin )\b(?P<n>\d+(?:\.\d+)?|an?|one|two|three|four|five|six|half an?)\s*[- ]?"
    r"(?P<u>minutes?|mins?|hours?|hrs?)\b"
)
_DUR_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
              "half a": 0.5, "half an": 0.5}


@dataclass
class TimeHit:
    dt: datetime
    label: str
    timed: bool


def _num(tok: str) -> int:
    tok = tok.strip()
    return int(tok) if tok.isdigit() else NUM_WORDS[tok]


def _ctx(t: str) -> Optional[str]:
    if re.search(r"\b(afternoon|evening|tonight|night)\b", t):
        return "pm"
    if re.search(r"\bmorning\b", t):
        return "am"
    return None


def _h24(h: int, ap: Optional[str]) -> int:
    if h > 12:
        return h % 24
    if ap == "am":
        return 0 if h == 12 else h
    if ap == "pm":
        return 12 if h == 12 else h + 12
    if h == 12:
        return 12
    return h + 12 if 1 <= h <= 6 else h


def _find_clock(t: str) -> Optional[Tuple[int, int]]:
    ctx = _ctx(t)
    m = RE_REL_CLOCK.search(t)
    if m:
        mins = MINUTE_WORDS[m.group("m").replace("  ", " ")]
        h = _h24(_num(m.group("h")), m.group("ap") or ctx)
        if m.group("d") in ("past", "after"):
            return h % 24, mins
        total = h * 60 - mins
        return (total // 60) % 24, total % 60
    m = RE_12.search(t)
    if m:
        h = int(m.group("h"))
        if 1 <= h <= 12:
            return _h24(h, m.group("ap")), int(m.group("mi") or 0)
    m = RE_24.search(t)
    if m:
        raw = m.group("h")
        h = int(raw)
        # "2:30" (no leading zero, 1-6) is almost always afternoon when spoken.
        if len(raw) == 1 or (h <= 12 and raw[0] != "0"):
            h = _h24(h, ctx) if h <= 12 else h
        return h, int(m.group("mi"))
    m = RE_HALF_BRIT.search(t)
    if m:
        return _h24(_num(m.group("h")), ctx), 30
    m = RE_AT.search(t)
    if m:
        raw = m.group("h")
        h = _num(raw)
        if 1 <= h <= 23:
            return _h24(h, ctx), 0
    m = RE_WORDCLOCK.search(t)
    if m:
        w = m.group("w")
        if w in ("noon", "midday"):
            return 12, 0
        if w.startswith("lunch"):
            return 12, 30
        return 17, 0
    return None


def _next_weekday(anchor_d: date, wd: int, mod: Optional[str]) -> date:
    delta = (wd - anchor_d.weekday()) % 7
    if mod == "next":
        delta = delta or 7
    return anchor_d + timedelta(days=delta)


def _find_date(t: str, anchor: datetime) -> Tuple[Optional[date], Optional[Tuple[int, int]]]:
    """Return (date, implied clock) for the first date-ish phrase."""
    a = anchor.date()
    if re.search(r"\btonight\b", t):
        return a, (19, 0)
    if re.search(r"\bday after tomorrow\b", t):
        return a + timedelta(days=2), None
    if re.search(r"\btomorrow\b", t):
        return a + timedelta(days=1), None
    m = re.search(r"\bthis (morning|afternoon|evening)\b", t)
    if m:
        return a, POD[m.group(1)]
    if re.search(r"\btoday\b", t):
        return a, None
    if re.search(r"\b(?:this|the|next|at the) weekend\b", t):
        mod = "next" if re.search(r"\bnext weekend\b", t) else None
        return _next_weekday(a, 5, mod), None
    if re.search(r"\bthis week\b", t):
        return a + timedelta(days=7), None
    if re.search(r"\bnext week\b", t):
        return a + timedelta(days=(7 - a.weekday()) or 7), None
    if re.search(r"\b(?:2|two)\s+weeks?\b|\bfortnight\b", t):
        return a + timedelta(days=14), None
    if re.search(r"\b(?:this|next)\s+month\b", t):
        return a + timedelta(days=30), None
    m = RE_DM.search(t) or RE_MD.search(t)
    if m:
        month = MONTHS[m.group("mon")]
        day = int(m.group("d"))
        for year in (a.year, a.year + 1):
            try:
                d = date(year, month, day)
            except ValueError:
                break
            if d >= a:
                return d, None
    m = RE_WEEKDAY.search(t)
    if m:
        return _next_weekday(a, WD[m.group("wd")], m.group("mod")), None
    return None, None


def label_for(dt: datetime, anchor: datetime, timed: bool) -> str:
    delta = (dt.date() - anchor.date()).days
    if delta == 0:
        day = "today"
    elif delta == 1:
        day = "tomorrow"
    elif 2 <= delta <= 6:
        day = WD_NAMES[dt.weekday()]
    else:
        day = f"{WD_NAMES[dt.weekday()][:3]} {dt.day} {MON_ABBR[dt.month - 1]}"
    return f"{day} {dt:%H:%M}" if timed else day


def parse_when(text: str, anchor: datetime) -> Optional[TimeHit]:
    t = text.lower()
    m = RE_REL.search(t)
    if m:
        raw = m.group("n")
        n = 0.5 if raw.startswith("half") else (1 if raw in ("a", "an") else _num(raw))
        unit = m.group("u")
        if unit.startswith("min"):
            dt, timed = anchor + timedelta(minutes=n), True
        elif unit.startswith(("hour", "hr")):
            dt, timed = anchor + timedelta(hours=n), True
        else:
            mult = 30 if unit.startswith("month") else (7 if unit.startswith("week") else 1)
            days = n * mult
            dt, timed = datetime.combine(anchor.date() + timedelta(days=int(days)), datetime.min.time().replace(hour=9)), False
        dt = dt.replace(second=0, microsecond=0)
        if timed:  # snap to the next 5 minutes so output is tidy and deterministic
            dt += timedelta(minutes=(-dt.minute) % 5)
        return TimeHit(dt, label_for(dt, anchor, timed), timed)

    clock = _find_clock(t)
    d, implied = _find_date(t, anchor)
    if clock is None and implied is not None:
        clock = implied
    if clock is None:
        pm = RE_POD.search(t)
        if pm and not re.search(r"\b(?:morning|afternoon|evening|night)s?\b\s+(?:routine|walk|run)\b", t):
            clock = POD[pm.group("p")]
    if clock is None and d is None:
        return None
    if clock is None:
        dt = datetime(d.year, d.month, d.day, 9, 0)
        return TimeHit(dt, label_for(dt, anchor, False), False)
    h, mi = clock
    if d is None:
        dt = datetime(anchor.year, anchor.month, anchor.day, h, mi)
        if dt < anchor:
            dt += timedelta(days=1)
    else:
        dt = datetime(d.year, d.month, d.day, h, mi)
    return TimeHit(dt, label_for(dt, anchor, True), True)


def parse_duration(text: str) -> Optional[int]:
    m = RE_DURATION.search(text.lower())
    if not m:
        return None
    raw = m.group("n")
    if raw in _DUR_WORDS:
        n = _DUR_WORDS[raw]
    elif raw.replace(".", "", 1).isdigit():
        n = float(raw)
    else:
        n = NUM_WORDS.get(raw, 1)
    mins = int(round(n * (60 if m.group("u").startswith(("hour", "hr")) else 1)))
    return max(5, min(mins, 480))


def fmt(dt: datetime) -> str:
    return dt.strftime(ISO_FMT)


def parse_iso(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(microsecond=0, tzinfo=None)
