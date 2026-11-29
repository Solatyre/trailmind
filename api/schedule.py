"""Day timeline, conflict flags, auto-resolve on a 15-minute grid, RFC 5545 export."""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional, Set

from .nlp.models import ISO_FMT, T, is_booking
from .nlp.timeparse import parse_iso

DAY_START_H = 9
DAY_END_H = 18
GRID_MIN = 15


class Block:
    __slots__ = ("task_id", "start", "end", "priority")

    def __init__(self, task_id: int, start: datetime, end: datetime, priority: int = 2):
        self.task_id, self.start, self.end, self.priority = task_id, start, end, priority


def build_blocks(tasks: Iterable[T]) -> List[Block]:
    """Blocks for plain timed tasks only (booking-style tasks are placed by booking_blocks)."""
    out = []
    for t in tasks:
        if t.status == "todo" and t.when_iso and t.timed and not is_booking(t):
            s = parse_iso(t.when_iso)
            out.append(Block(t.id, s, s + timedelta(minutes=t.duration_min), t.priority))
    out.sort(key=lambda b: (b.start, b.task_id))
    return out


def _first_open(day: datetime, before: Optional[datetime], dur: timedelta,
                placed: List[Block]) -> Optional[datetime]:
    cur = day.replace(hour=DAY_START_H, minute=0, second=0, microsecond=0)
    limit = day.replace(hour=DAY_END_H, minute=0, second=0, microsecond=0)
    while cur + dur <= limit:
        if before is not None and cur + dur > before:
            return None
        if _free(cur, dur, placed):
            return cur
        cur += timedelta(minutes=GRID_MIN)
    return None


def booking_blocks(tasks: Iterable[T], placed: List[Block],
                   anchor: Optional[datetime] = None) -> List[Block]:
    """15-minute 'do it' blocks for booking tasks: first open slot before the referenced time,
    else the first open slot on the anchor day. They never clash with `placed` or each other."""
    dur = timedelta(minutes=GRID_MIN)
    taken = list(placed)
    out: List[Block] = []
    bookings = [t for t in tasks if t.status == "todo" and t.when_iso and is_booking(t)]
    bookings.sort(key=lambda t: (t.when_iso, t.id))
    for t in bookings:
        ref = parse_iso(t.when_iso)
        start = _first_open(ref, ref, dur, taken)
        if start is None and anchor is not None:
            start = _first_open(anchor, None, dur, taken)
        if start is None:
            start = _first_open(ref, None, dur, taken)
        if start is None:
            start = ref
        b = Block(t.id, start, start + dur, t.priority)
        taken.append(b)
        out.append(b)
    return out


def _clash(a: Block, b: Block) -> bool:
    return a.start < b.end and b.start < a.end


def conflict_pairs(blocks: List[Block]) -> List[tuple]:
    return [(a, b) for i, a in enumerate(blocks) for b in blocks[i + 1:] if _clash(a, b)]


def blocks_json(blocks: List[Block]) -> List[dict]:
    bad: Set[int] = set()
    for a, b in conflict_pairs(blocks):
        bad.update((a.task_id, b.task_id))
    return [
        {"task_id": b.task_id, "start_iso": b.start.strftime(ISO_FMT),
         "end_iso": b.end.strftime(ISO_FMT), "conflict": b.task_id in bad}
        for b in sorted(blocks, key=lambda b: (b.start, b.task_id))
    ]


def schedule_json(tasks: Iterable[T], anchor: Optional[datetime] = None) -> dict:
    tasks = list(tasks)
    blocks = build_blocks(tasks)
    out = blocks_json(blocks + booking_blocks(tasks, blocks, anchor))
    return {"blocks": out, "conflicts": sum(1 for b in out if b["conflict"])}


def _free(start: datetime, dur: timedelta, placed: List[Block]) -> bool:
    end = start + dur
    return not any(start < p.end and p.start < end for p in placed)


def _find_slot(block: Block, placed: List[Block]) -> datetime:
    dur = block.end - block.start
    day0 = block.start.replace(hour=DAY_START_H, minute=0, second=0, microsecond=0)
    # Same day: first look from the original start onward, then from the top of the day.
    for day_offset in range(0, 60):
        day = day0 + timedelta(days=day_offset)
        limit = day.replace(hour=DAY_END_H)
        starts = []
        cur = day
        while cur + dur <= limit:
            starts.append(cur)
            cur += timedelta(minutes=GRID_MIN)
        if day_offset == 0:
            later = [s for s in starts if s >= block.start]
            starts = later + [s for s in starts if s < block.start]
        for s in starts:
            if _free(s, dur, placed):
                return s
    return block.start


def resolve_overlaps(blocks: List[Block], pinned: Optional[Set[int]] = None):
    """Keep non-conflicting blocks, move clashing ones to open grid slots.

    Returns (final_blocks, moved) where moved = [(task_id, from, to)].
    """
    pinned = pinned or set()
    order = sorted(blocks, key=lambda b: (b.task_id not in pinned, b.start, b.priority, b.task_id))
    placed: List[Block] = []
    todo: List[Block] = []
    for b in order:
        (todo if any(_clash(b, p) for p in placed) else placed).append(b)
    moved = []
    for b in todo:
        new_start = _find_slot(b, placed)
        nb = Block(b.task_id, new_start, new_start + (b.end - b.start), b.priority)
        placed.append(nb)
        moved.append((b.task_id, b.start, new_start))
    placed.sort(key=lambda b: (b.start, b.task_id))
    return placed, moved


# ---------- RFC 5545 ----------

BS = chr(92)
CR, LF = chr(13), chr(10)
CRLF = CR + LF
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def ics_escape(s: str) -> str:
    s = _CTRL.sub("", s or "")
    s = s.replace(BS, BS + BS).replace(";", BS + ";").replace(",", BS + ",")
    return s.replace(CRLF, BS + "n").replace(LF, BS + "n").replace(CR, BS + "n")


def fold(line: str) -> str:
    """Fold at 75 octets (UTF-8 safe); continuation lines start with one space."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts, cur, cur_len, limit = [], "", 0, 75
    for ch in line:
        n = len(ch.encode("utf-8"))
        if cur_len + n > limit:
            parts.append(cur)
            cur, cur_len, limit = "", 0, 74
        cur += ch
        cur_len += n
    parts.append(cur)
    return "\r\n ".join(parts)


def _ics_dt(iso: str) -> str:
    return parse_iso(iso).strftime("%Y%m%dT%H%M%S")


def build_ics(dump_id: int, title: str, created_at: str, tasks: Iterable[T]) -> str:
    stamp = parse_iso(created_at).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TrailMind//Offline Brain Dump//EN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{ics_escape(title)}",
    ]
    for t in tasks:
        if t.status != "todo" or not t.when_iso:
            continue
        start = parse_iso(t.when_iso)
        end = start + timedelta(minutes=t.duration_min)
        desc = [f"Category: {t.category}"]
        if t.who:
            desc.append(f"With: {t.who}")
        desc.append(f"Tone: {t.tone}")
        lines += [
            "BEGIN:VEVENT",
            f"UID:trailmind-{dump_id}-{t.id}@trailmind.local",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{start.strftime('%Y%m%dT%H%M%S')}",
            f"DTEND:{end.strftime('%Y%m%dT%H%M%S')}",
            f"SUMMARY:{ics_escape(t.text)}",
            f"DESCRIPTION:{ics_escape(chr(10).join(desc))}",
            f"CATEGORIES:{ics_escape(t.category.upper())}",
            f"PRIORITY:{ {1: 1, 2: 5, 3: 9}.get(t.priority, 5) }",
            "STATUS:CONFIRMED",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(l) for l in lines) + "\r\n"


# ---------- CSV / Markdown ----------

def _when(t: T) -> str:
    return t.when_iso.replace("T", " ")[:16] if t.when_iso else ""


def _csv_safe(s: str) -> str:
    s = s or ""
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def build_csv(tasks: Iterable[T]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["Task", "Category", "Who", "When", "Priority", "Tone", "Status"])
    for t in tasks:
        w.writerow([_csv_safe(t.text), t.category, _csv_safe(t.who or ""), _when(t),
                    t.priority, t.tone, t.status])
    return buf.getvalue()


def _md(s: str) -> str:
    return (s or "").replace(BS, BS + BS).replace("|", BS + "|").replace(CR, " ").replace(LF, " ")


def build_md(tasks: Iterable[T]) -> str:
    rows = ["| Task | Category | Who | When | Priority | Tone | Status |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for t in tasks:
        rows.append(f"| {_md(t.text)} | {t.category} | {_md(t.who or '')} | {_when(t)} | "
                    f"{t.priority} | {t.tone} | {t.status} |")
    return "\n".join(rows) + "\n"
