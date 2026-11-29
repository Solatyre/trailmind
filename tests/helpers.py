"""Shape validators and parsers shared by the API, NLP and static suites.

Every shape here is taken from SPEC.md (v1, frozen).
"""
from __future__ import annotations

import math
import re
from typing import Any

CATEGORIES = {"work", "personal", "health", "admin", "social", "idea"}
TONES = {"calm", "urgent", "overwhelmed", "panicked"}
STATUSES = {"todo", "done"}
GAP_KINDS = {"who", "when", "why", "how", "overlap", "contradiction"}
NODE_TYPES = {"person", "task", "deadline", "emotion", "idea"}
EDGE_KINDS = {"involves", "due", "feels", "relates"}
STRESS_LEVELS = {"calm", "elevated", "overwhelmed"}
SLOTS = {"hat", "outfit", "glasses", "companion", "backdrop"}
DEMO_KEYS = {"peak-district", "thesis-sprint", "founder-commute"}

NAIVE_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")
NODE_ID = re.compile(r"^(p:.+|t:\d+|d:.+|e:.+|i:\d+)$")
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


# ---------------------------------------------------------------- JSON shapes
def assert_error_envelope(response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body.keys()) == {"error"}, f"error envelope must be only 'error': {body}"
    assert body["error"]["code"] == code, body
    assert isinstance(body["error"]["message"], str) and body["error"]["message"], body


def assert_stress_shape(stress: dict) -> None:
    assert set(stress) >= {"score", "level", "cues"}, stress
    assert isinstance(stress["score"], int) and 0 <= stress["score"] <= 100, stress
    assert stress["level"] in STRESS_LEVELS, stress
    assert isinstance(stress["cues"], list) and all(isinstance(c, str) for c in stress["cues"])


def assert_task_shape(task: dict) -> None:
    assert isinstance(task["id"], int), task
    assert isinstance(task["text"], str) and task["text"], task
    assert task["category"] in CATEGORIES, task
    assert task["who"] is None or isinstance(task["who"], str), task
    assert task["when_iso"] is None or NAIVE_ISO.match(task["when_iso"]), task
    assert task["when_label"] is None or isinstance(task["when_label"], str), task
    assert isinstance(task["duration_min"], int) and task["duration_min"] > 0, task
    assert task["priority"] in (1, 2, 3), task
    assert task["tone"] in TONES, task
    assert task["status"] in STATUSES, task
    assert isinstance(task["gap_ids"], list) and all(isinstance(g, int) for g in task["gap_ids"])


def assert_gap_shape(gap: dict) -> None:
    assert isinstance(gap["id"], int), gap
    assert gap["kind"] in GAP_KINDS, gap
    assert isinstance(gap["task_ids"], list) and all(isinstance(t, int) for t in gap["task_ids"]), gap
    assert isinstance(gap["question"], str) and gap["question"], gap
    assert gap["options"] is None or (
        isinstance(gap["options"], list) and all(isinstance(o, str) for o in gap["options"])
    ), gap
    assert isinstance(gap["resolved"], bool), gap


def assert_dump_shape(dump: dict) -> None:
    for key in ("id", "title", "transcript", "created_at", "tasks", "gaps", "stress", "mindmap", "top3"):
        assert key in dump, f"dump missing {key}: {sorted(dump)}"
    assert isinstance(dump["id"], int), dump
    assert isinstance(dump["title"], str), dump
    assert isinstance(dump["transcript"], str), dump
    assert isinstance(dump["created_at"], str) and dump["created_at"], dump
    assert isinstance(dump["tasks"], list)
    for task in dump["tasks"]:
        assert_task_shape(task)
    assert isinstance(dump["gaps"], list)
    for gap in dump["gaps"]:
        assert_gap_shape(gap)
    assert_stress_shape(dump["stress"])
    assert set(dump["mindmap"]) >= {"nodes", "edges"}, dump["mindmap"]
    assert_mindmap_shape(dump["mindmap"])
    assert isinstance(dump["top3"], list) and all(isinstance(t, int) for t in dump["top3"])
    task_ids = {t["id"] for t in dump["tasks"]}
    gap_ids = {g["id"] for g in dump["gaps"]}
    for task in dump["tasks"]:
        assert set(task["gap_ids"]) <= gap_ids, "task references unknown gap"
    for gap in dump["gaps"]:
        assert set(gap["task_ids"]) <= task_ids, "gap references unknown task"
    assert set(dump["top3"]) <= task_ids, "top3 references unknown task"


def assert_mindmap_shape(mindmap: dict) -> None:
    node_ids = set()
    for node in mindmap["nodes"]:
        assert NODE_ID.match(node["id"]), node
        assert node["type"] in NODE_TYPES, node
        assert isinstance(node["label"], str) and node["label"], node
        node_ids.add(node["id"])
    assert len(node_ids) == len(mindmap["nodes"]), "duplicate mindmap node ids"
    for edge in mindmap["edges"]:
        assert set(edge) >= {"from", "to", "kind"}, edge
        assert edge["kind"] in EDGE_KINDS, edge
        assert edge["from"] in node_ids and edge["to"] in node_ids, f"dangling edge {edge}"


def tasks_matching(dump: dict, *needles: str) -> list[dict]:
    """Tasks whose text contains every needle (case-insensitive)."""
    out = []
    for task in dump["tasks"]:
        text = task["text"].lower()
        if all(n.lower() in text for n in needles):
            out.append(task)
    return out


# ------------------------------------------------------------------ ICS
def ics_unfold(raw: str) -> list[str]:
    """RFC 5545 unfolding: CRLF followed by a space/tab continues the previous line."""
    logical: list[str] = []
    for line in raw.split("\r\n"):
        if line == "":
            continue
        if line[0] in (" ", "\t") and logical:
            logical[-1] += line[1:]
        else:
            logical.append(line)
    return logical


# ------------------------------------------------------------------ QR / SVG
_ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
_TOKEN_RE = re.compile(r"[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _path_boxes(d: str) -> list[tuple[float, float, float, float]]:
    """Axis-aligned bounding boxes of each subpath (supports M/L/H/V/Z, absolute and relative)."""
    toks = _TOKEN_RE.findall(d)
    boxes: list[tuple[float, float, float, float]] = []
    pts: list[tuple[float, float]] = []
    x = y = sx = sy = 0.0
    cmd = None
    i = 0

    def take(n: int) -> list[float]:
        nonlocal i
        chunk = toks[i : i + n]
        if len(chunk) != n or any(c.isalpha() for c in chunk):
            raise ValueError(f"malformed path data near token {i}: {d[:80]}")
        i += n
        return [float(c) for c in chunk]

    def flush() -> None:
        if pts:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            boxes.append((min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)))
        pts.clear()

    while i < len(toks):
        tok = toks[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in "Zz":
                x, y = sx, sy
            continue
        if cmd is None:
            raise ValueError("path data starts without a command")
        rel = cmd.islower()
        if cmd in "Mm":
            a, b = take(2)
            if rel:
                a, b = a + x, b + y
            flush()
            x, y = sx, sy = a, b
            pts.append((x, y))
            cmd = "L" if not rel else "l"
        elif cmd in "Ll":
            a, b = take(2)
            if rel:
                a, b = a + x, b + y
            x, y = a, b
            pts.append((x, y))
        elif cmd in "Hh":
            (a,) = take(1)
            x = x + a if rel else a
            pts.append((x, y))
        elif cmd in "Vv":
            (b,) = take(1)
            y = y + b if rel else b
            pts.append((x, y))
        else:
            raise ValueError(f"unsupported path command {cmd!r}; matrix checks assume rectangle modules")
    flush()
    return boxes


def _is_dark(attrs: dict) -> bool:
    fill = attrs.get("fill", "#000000").strip().lower()
    return fill not in ("#fff", "#ffffff", "white", "none")


def svg_module_grid(svg: str) -> tuple[int, set[tuple[int, int]]]:
    """Return (modules_per_side, dark_cells) with the quiet zone stripped.

    Assumes the QR SVG is drawn in unit-module viewBox coordinates with a 4-module quiet zone.
    Cells are returned in module coordinates INCLUDING the quiet-zone offset.
    """
    vb = re.search(r'viewBox="\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*"', svg)
    assert vb, "svg has no viewBox"
    width, height = float(vb.group(3)), float(vb.group(4))
    boxes: list[tuple[float, float, float, float]] = []
    for m in re.finditer(r"<rect\b[^>]*>", svg):
        attrs = dict(_ATTR_RE.findall(m.group(0)))
        if not _is_dark(attrs):
            continue
        boxes.append(
            (
                float(attrs.get("x", 0)),
                float(attrs.get("y", 0)),
                float(attrs.get("width", 0)),
                float(attrs.get("height", 0)),
            )
        )
    for m in re.finditer(r"<path\b[^>]*>", svg):
        attrs = dict(_ATTR_RE.findall(m.group(0)))
        if _is_dark(attrs) and "d" in attrs:
            boxes.extend(_path_boxes(attrs["d"]))
    cells: set[tuple[int, int]] = set()
    for x, y, w, h in boxes:
        if w >= width - 1e-6 and h >= height - 1e-6:
            continue  # full-size background
        for cx in range(math.floor(x), math.ceil(x + w)):
            for cy in range(math.floor(y), math.ceil(y + h)):
                cells.add((cx, cy))
    assert abs(width - height) < 1e-6, f"QR viewBox is not square: {width}x{height}"
    side = int(round(width))
    return side - 8, cells  # 4-module quiet zone on each side


VALID_QR_SIDES = {21 + 4 * k for k in range(40)}  # versions 1..40
