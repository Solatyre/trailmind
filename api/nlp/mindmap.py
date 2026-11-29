"""Adaptive, meaning-based 3-level nested mind-map builder and top-3 selector."""
from __future__ import annotations

import re
from typing import Dict, List, Optional

from .models import G, T

TONE_RANK = {"panicked": 0, "urgent": 1, "overwhelmed": 2, "calm": 3}

_CAT_LABELS = {
    "work": "Work & Study",
    "health": "Health & Care",
    "admin": "Admin & Bills",
    "social": "People & Replies",
    "personal": "Personal Errands",
    "idea": "Open Ideas",
}

_RAMBLE_LEAD = re.compile(
    r"^(?:(?:honestly|basically|literally|well|so|like|anyway|actually)\s*,?\s*)*"
    r"(?:i\s+(?:just\s+)?feel\s+like\s+(?:maybe\s+)?(?:i\s+(?:should|need\s+to|have\s+to)\s+)?|"
    r"honestly\s+i\s+don'?t\s+even\s+know\s+(?:if\s+|how\s+|where\s+|what\s+)?|"
    r"i\s+(?:guess|suppose|think)\s+(?:maybe\s+)?(?:i\s+(?:should|need\s+to)\s+)?|"
    r"maybe\s+i\s+(?:should|could)\s+|"
    r"i\s+(?:have|'ve)\s+got\s+(?:to\s+)?|"
    r"i\s+(?:need|have|want|ought)\s+to\s+)+",
    re.I,
)
_INLINE_FILLER = re.compile(
    r"(?:^|[\s,;]+)(?:um+|uh+|er+|erm+|ah+|hmm+|you\s+know|i\s+mean|kind\s+of|sort\s+of|basically|honestly|literally)(?=$|[\s,;:.!?])",
    re.I,
)
_OUT_OF_CONTROL = re.compile(
    r"\b(?:waiting on|weather|traffic|rain(?:ing|ed)?|delayed|cancelled|canceled|can'?t control|out of my control|other people)\b",
    re.I,
)


def people_of(who) -> List[str]:
    return [p.strip() for p in re.split(r"\s+(?:and|&)\s+|,\s*", who or "") if p.strip()]


def task_group(t: T) -> str:
    """Classify a task in vent mode as 'out_of_control' or 'what_i_can_do'."""
    if t.category == "idea" or _OUT_OF_CONTROL.search(t.text or ""):
        return "out_of_control"
    return "what_i_can_do"


def _distill_label(text: str) -> str:
    """Strip spoken filler, hesitation, and circular rambling while preserving names, deadlines, blockers, and actions."""
    raw = (text or "").strip()
    if not raw:
        return "Next step"
    s = _INLINE_FILLER.sub(" ", raw)
    s = re.sub(r"\s+", " ", s).strip(" ,.;:!?-")
    s2 = _RAMBLE_LEAD.sub("", s).strip(" ,.;:!?-")
    out = s2 if len(s2) >= 4 else s
    out = re.sub(r"\s+", " ", out).strip(" ,.;:!?-")
    if not out:
        out = raw
    return out[:1].upper() + out[1:]


def _theme_label(title: str, mode: str, stress: dict) -> str:
    if mode == "vent":
        return "Off My Chest"
    words = [w for w in re.split(r"\s+", (title or "").strip()) if w]
    if words and not (len(words) >= 2 and words[0].lower() == "brain" and words[1].lower() == "dump"):
        return " ".join(words)
    if stress.get("level") == "overwhelmed":
        return "Heavy Day Plan"
    return "Today's Plan"


def select_top3(tasks: List[T]) -> List[int]:
    todo = [t for t in tasks if t.status == "todo"]
    todo.sort(key=lambda t: (t.priority, 0 if t.when_iso else 1, t.when_iso or "",
                             TONE_RANK.get(t.tone, 3), t.pos, t.id))
    return [t.id for t in todo[:3]]


def build_mindmap(
    tasks: List[T],
    gaps: List[G],
    stress: dict,
    mode: str = "babble",
    title: str = "",
) -> Dict[str, list]:
    """Build an adaptive 3-level nested hierarchy with meaning-based distillation (no arbitrary node/word caps)."""
    nodes: List[dict] = []
    edges: List[dict] = []
    seen = set()

    def add_node(
        nid: str,
        typ: str,
        label: str,
        level: int,
        parent_id: Optional[str],
        task_id: Optional[int] = None,
        category: Optional[str] = None,
    ) -> None:
        if nid in seen:
            return
        seen.add(nid)
        item = {
            "id": nid,
            "type": typ,
            "label": label,
            "level": level,
            "parent_id": parent_id,
            "task_id": task_id,
        }
        if category is not None:
            item["category"] = category
        nodes.append(item)

    def add_edge(a: str, b: str, kind: str) -> None:
        if a not in seen or b not in seen:
            return
        e = {"from": a, "to": b, "kind": kind}
        if e not in edges:
            edges.append(e)

    root_id = "e:theme"
    add_node(root_id, "emotion", _theme_label(title, mode, stress), level=0, parent_id=None)

    ranked = sorted(
        tasks,
        key=lambda t: (0 if t.status == "todo" else 1, t.priority, 0 if t.when_iso else 1, t.pos, t.id),
    )

    if mode == "vent":
        groups = [
            ("p:out-of-control", "Out of control", [t for t in ranked if task_group(t) == "out_of_control"]),
            ("p:what-i-can-do", "What I can do", [t for t in ranked if task_group(t) == "what_i_can_do"]),
        ]
        for gid, glabel, gtasks in groups:
            add_node(gid, "person", glabel, level=1, parent_id=root_id)
            add_edge(root_id, gid, "relates")
            for t in gtasks:
                tid = f"i:{t.id}" if t.category == "idea" else f"t:{t.id}"
                add_node(tid, "idea" if t.category == "idea" else "task",
                         _distill_label(t.text), level=2, parent_id=gid,
                         task_id=t.id, category=t.category)
                add_edge(gid, tid, "involves")
        return {"nodes": nodes, "edges": edges}

    cats: List[str] = []
    for t in ranked:
        if t.category not in cats:
            cats.append(t.category)

    for cat in cats:
        gid = f"p:{cat}"
        add_node(gid, "person", _CAT_LABELS.get(cat, "Next Steps"), level=1, parent_id=root_id, category=cat)
        add_edge(root_id, gid, "relates")

    for t in ranked:
        gid = f"p:{t.category}"
        tid = f"i:{t.id}" if t.category == "idea" else f"t:{t.id}"
        add_node(tid, "idea" if t.category == "idea" else "task",
                 _distill_label(t.text), level=2, parent_id=gid,
                 task_id=t.id, category=t.category)
        add_edge(gid, tid, "involves")

    return {"nodes": nodes, "edges": edges}
