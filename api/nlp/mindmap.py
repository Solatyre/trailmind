"""Mindmap builder and top-3 selector."""
from __future__ import annotations

import re
from typing import Dict, List

from .models import G, T

TONE_RANK = {"panicked": 0, "urgent": 1, "overwhelmed": 2, "calm": 3}


def people_of(who) -> List[str]:
    return [p.strip() for p in re.split(r"\s+(?:and|&)\s+|,\s*", who or "") if p.strip()]


def select_top3(tasks: List[T]) -> List[int]:
    todo = [t for t in tasks if t.status == "todo"]
    todo.sort(key=lambda t: (t.priority, 0 if t.when_iso else 1, t.when_iso or "",
                             TONE_RANK.get(t.tone, 3), t.pos, t.id))
    return [t.id for t in todo[:3]]


def build_mindmap(tasks: List[T], gaps: List[G], stress: dict) -> Dict[str, list]:
    nodes: List[dict] = []
    edges: List[dict] = []
    seen = set()

    def node(nid: str, typ: str, label: str) -> None:
        if nid not in seen:
            seen.add(nid)
            nodes.append({"id": nid, "type": typ, "label": label})

    def edge(a: str, b: str, kind: str) -> None:
        e = {"from": a, "to": b, "kind": kind}
        if e not in edges:
            edges.append(e)

    emo = f"e:{stress['level']}"
    if stress["level"] != "calm":
        node(emo, "emotion", f"{stress['level'].capitalize()} ({stress['score']})")
    for t in tasks:
        tid = f"i:{t.id}" if t.category == "idea" else f"t:{t.id}"
        node(tid, "idea" if t.category == "idea" else "task", t.text if len(t.text) <= 48 else t.text[:47] + "…")
        for p in people_of(t.who):
            pid = f"p:{p.lower()}"
            node(pid, "person", p)
            edge(pid, tid, "involves")
        if t.when_iso:
            did = f"d:{t.when_iso}"
            node(did, "deadline", t.when_label or t.when_iso)
            edge(tid, did, "due")
        if stress["level"] != "calm" and t.tone != "calm" and t.status == "todo":
            edge(emo, tid, "feels")
    byid = {t.id: t for t in tasks}
    for g in gaps:
        if g.kind in ("overlap", "contradiction") and not g.resolved and len(g.task_ids) == 2:
            ids = []
            for i in g.task_ids:
                t = byid.get(i)
                if t:
                    ids.append(f"i:{i}" if t.category == "idea" else f"t:{i}")
            if len(ids) == 2:
                edge(ids[0], ids[1], "relates")
    return {"nodes": nodes, "edges": edges}
