"""Gap generator: overlap, contradiction, who / when / why / how."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set

from . import lexicon as L
from . import timeparse as tp
from .models import G, T, is_booking, sort_gaps
from .parser import first_verb


def short(text: str, n: int = 28) -> str:
    t = re.sub(r"\s+", " ", text).strip(" .,!?")
    t = re.sub(r"^(?:i have an? )", "", t, flags=re.I)
    t = t[:1].lower() + t[1:] if t[:2].islower() or not t[1:2].isupper() else t
    if len(t) <= n:
        return t
    cut = t[: n - 1].rstrip()
    if " " in cut and not t[n - 1 : n].isspace():
        cut = cut.rsplit(" ", 1)[0].rstrip()
    return cut + "…"


def deliverable_key(t: T) -> Set[str]:
    who_tokens = {w.lower() for w in re.findall(r"[A-Za-z]+", t.who or "")}
    words = re.findall(r"[a-z]+", t.text.lower())
    return {
        w for w in words
        if len(w) >= 3 and w not in L.STOPWORDS and w not in L.VERBS and w not in who_tokens
        and w not in L.EVENT_WORDS
    }


def _similar(a: Set[str], b: Set[str]) -> bool:
    shared = a & b
    if not shared:
        return False
    return len(shared) >= 2 or len(shared) / max(1, min(len(a), len(b))) >= 0.5


def interval(t: T):
    s = tp.parse_iso(t.when_iso)
    return s, s + timedelta(minutes=t.duration_min)


def find_overlaps(tasks: List[T]) -> List[tuple]:
    timed = [t for t in tasks if t.status == "todo" and t.when_iso and t.timed and not is_booking(t)]
    timed.sort(key=lambda t: (t.when_iso, t.id))
    out = []
    for i, a in enumerate(timed):
        sa, ea = interval(a)
        for b in timed[i + 1:]:
            sb, eb = interval(b)
            if sb >= ea:
                break
            if sa < eb and sb < ea:
                out.append((a, b))
    return out


def find_contradictions(tasks: List[T]) -> List[tuple]:
    dated = [t for t in tasks if t.status == "todo" and t.when_iso]
    keys: Dict[int, Set[str]] = {t.id: deliverable_key(t) for t in dated}
    out = []
    for i, a in enumerate(dated):
        for b in dated[i + 1:]:
            if a.when_iso[:10] != b.when_iso[:10] and _similar(keys[a.id], keys[b.id]):
                out.append((a, b))
    return out


def _day_names(a: T, b: T) -> List[str]:
    da, db = tp.parse_iso(a.when_iso), tp.parse_iso(b.when_iso)
    na, nb = tp.WD_NAMES[da.weekday()], tp.WD_NAMES[db.weekday()]
    if na == nb:
        return [f"{na} {da.day} {tp.MON_ABBR[da.month - 1]}", f"{nb} {db.day} {tp.MON_ABBR[db.month - 1]}"]
    return [na, nb]


def detect_gaps(tasks: List[T]) -> List[G]:
    """Unsaved gap drafts (id 0) for the current task list, in deterministic order."""
    gaps: List[G] = []
    todo = [t for t in tasks if t.status == "todo"]
    for a, b in find_overlaps(tasks):
        sa, sb = short(a.text, 22), short(b.text, 22)
        if sa.lower() == sb.lower():
            sb += " (2)"
        gaps.append(G(
            "overlap", [a.id, b.id],
            f'"{sa}" and "{sb}" clash at {tp.parse_iso(a.when_iso):%H:%M}. Which stays put?',
            [f"Keep {sa}", f"Keep {sb}", "Move one later"],
        ))
    for a, b in find_contradictions(tasks):
        names = _day_names(a, b)
        gaps.append(G(
            "contradiction", [a.id, b.id],
            f'Is "{short(a.text, 26)}" due {names[0]} or {names[1]}?',
            [f"Due on {names[0]}", f"Due on {names[1]}"],
        ))
    people: List[str] = []
    for t in todo:
        for p in re.split(r"\s+(?:and|&)\s+", t.who or ""):
            if p and p not in people:
                people.append(p)
    seen_keys: List[Set[str]] = []
    for t in todo:
        verb = first_verb(t.text)
        if (not t.who and verb in L.COMM_VERBS
                and not any(w in L.ORG_WORDS for w in re.findall(r"[a-z]+", t.text.lower()))):
            gaps.append(G("who", [t.id], f'Who should "{short(t.text, 28)}" go to?', people[:3] or None))
    for t in todo:
        if (not t.when_iso and not t.when_label and t.category != "idea"
                and (t.category in ("work", "admin", "social", "health") or t.priority == 1)):
            gaps.append(G(
                "when", [t.id], f'When does "{short(t.text, 28)}" need to happen?',
                ["Do it today", "Later this week", "Next week instead"],
            ))
    for t in todo:
        verb = first_verb(t.text)
        big = t.category == "work" and (verb in L.BIG_VERBS or L.BIG_NOUNS.search(t.text))
        if not big:
            continue
        key = deliverable_key(t)
        if any(_similar(key, k) for k in seen_keys):
            continue
        seen_keys.append(key)
        if not t.why and not L.WHY_WORDS.search(t.text):
            gaps.append(G(
                "why", [t.id], f'What makes "{short(t.text, 26)}" worth doing first?',
                ["Has a hard deadline", "Someone is waiting", "Unblocks other work"],
            ))
        if not t.how and not L.HOW_WORDS.search(t.text):
            gaps.append(G(
                "how", [t.id], f'What is the smallest first step for "{short(t.text, 24)}"?',
                ["Open a blank doc", "Outline three bullets", "Spend five minutes"],
            ))
    return sort_gaps(gaps)
