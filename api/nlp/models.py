"""Plain data containers shared by the NLP engine, scheduler and DB layer."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

ISO_FMT = "%Y-%m-%dT%H:%M:%S"
KIND_ORDER = ["overlap", "contradiction", "who", "when", "why", "how"]


@dataclass
class T:
    """A task. `timed` is internal (explicit clock time vs. date-only deadline)."""

    id: int
    pos: int
    text: str
    category: str = "personal"
    who: Optional[str] = None
    when_iso: Optional[str] = None
    when_label: Optional[str] = None
    timed: bool = False
    duration_min: int = 30
    priority: int = 2
    tone: str = "calm"
    status: str = "todo"
    why: Optional[str] = None
    how: Optional[str] = None
    gap_ids: List[int] = field(default_factory=list)

    def public(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "category": self.category,
            "who": self.who,
            "when_iso": self.when_iso,
            "when_label": self.when_label,
            "duration_min": self.duration_min,
            "priority": self.priority,
            "tone": self.tone,
            "status": self.status,
            "gap_ids": list(self.gap_ids),
        }


_BOOKING_RE = re.compile(
    r"\b(?:book|reserve|order|arrange|schedule|organi[sz]e|sort\s+out)\b[^.]*?\bfor\b"
    r"[^.]*?(?:\d|\b(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?\b|"
    r"\b(?:tomorrow|tonight|today|noon|midnight|next|morning|afternoon|evening)\b)", re.I)


def is_booking(t: "T") -> bool:
    """'Book X for <time>': the time is when the thing happens, not when the user does the task."""
    return bool(t.when_iso) and bool(_BOOKING_RE.search(t.text or ""))


@dataclass
class G:
    """A gap. `id` is 0 for drafts that are not persisted yet."""

    kind: str
    task_ids: List[int]
    question: str
    options: Optional[List[str]] = None
    resolved: bool = False
    id: int = 0
    answer: Optional[str] = None

    @property
    def key(self) -> tuple:
        return (self.kind, tuple(sorted(self.task_ids)))

    def public(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "task_ids": list(self.task_ids),
            "question": self.question,
            "options": list(self.options) if self.options is not None else None,
            "resolved": bool(self.resolved),
        }


def sort_gaps(gaps: List[G]) -> List[G]:
    return sorted(
        gaps,
        key=lambda g: (g.resolved, KIND_ORDER.index(g.kind), tuple(g.task_ids), g.id),
    )
