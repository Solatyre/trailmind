"""Weighted-lexicon stress scorer (punctuation, caps and repetition aware)."""
from __future__ import annotations

import re

from .lexicon import STRESS_CUES

_REPEAT_WORD = re.compile(r"\b([a-z']{2,})(?:\s+\1\b)+", re.I)
_CAPS = re.compile(r"\b[A-Z]{3,}\b")


def level_for(score: int) -> str:
    if score >= 65:
        return "overwhelmed"
    if score >= 35:
        return "elevated"
    return "calm"


def score_stress(text: str) -> dict:
    total = 0.0
    cues = []
    for rx, label, weight in STRESS_CUES:
        n = len(rx.findall(text))
        if n:
            cues.append(label if n == 1 else f"{label} x{n}")
            total += weight + (n - 1) * weight * 0.6
    bangs = text.count("!")
    if bangs:
        total += min(15, 3 * bangs)
        cues.append(f"{bangs} exclamation mark{'s' if bangs != 1 else ''}")
    caps = [w for w in _CAPS.findall(text) if w != "ASAP"]
    if caps:
        total += min(10, 2 * len(caps))
        cues.append("shouting (caps)")
    reps = _REPEAT_WORD.findall(text)
    if reps:
        total += min(10, 5 * len(reps))
        cues.append("repetition")
    score = max(0, min(100, int(round(total))))
    return {"score": score, "level": level_for(score), "cues": cues}
