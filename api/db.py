"""SQLite persistence (stdlib sqlite3) and the wardrobe unlock engine."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Iterator, List, Optional

from .nlp.models import G, T

DEFAULT_DB = Path(__file__).resolve().parent / "data" / "trailmind.sqlite3"
SLOTS = ["hat", "outfit", "glasses", "companion", "backdrop"]

# Fixed unlock order: item k unlocks at dumps = 2k.
_CATALOG_ROWS = [
    ("trail-cap", "hat", "Trail Cap"),
    ("rain-jacket", "outfit", "Rain Jacket"),
    ("round-specs", "glasses", "Round Specs"),
    ("fox-friend", "companion", "Fox Friend"),
    ("misty-peak", "backdrop", "Misty Peak"),
    ("wool-beanie", "hat", "Wool Beanie"),
    ("fleece-hoodie", "outfit", "Fleece Hoodie"),
    ("sunglasses", "glasses", "Sunglasses"),
    ("owl-buddy", "companion", "Owl Buddy"),
    ("pine-forest", "backdrop", "Pine Forest"),
    ("sun-hat", "hat", "Sun Hat"),
    ("explorer-scarf", "outfit", "Explorer Scarf"),
    ("star-goggles", "glasses", "Star Goggles"),
    ("mountain-goat", "companion", "Mountain Goat"),
    ("starry-camp", "backdrop", "Starry Camp"),
]
CATALOG: List[dict] = [
    {"id": i, "slot": s, "name": n, "unlock_at_dumps": 2 * (k + 1)}
    for k, (i, s, n) in enumerate(_CATALOG_ROWS)
]
_BY_ID = {c["id"]: c for c in CATALOG}

# ---- Wardrobe tabs (Hats / Bags / Glasses / Colors) layered on top of the legacy catalog ----
# Extra items live outside CATALOG so the "every 2nd dump unlocks the next catalog item" contract
# is untouched. They unlock purely from the persisted dump count (unlock_at_dumps; 0 = from start).
EQUIP_SLOTS = SLOTS + ["bag", "color"]
SLOT_CATEGORY = {"hat": "hats", "bag": "bags", "glasses": "glasses", "color": "colors"}
CATEGORY_SLOT = {v: k for k, v in SLOT_CATEGORY.items()}
EXTRA_ITEMS: List[dict] = [
    {"id": "trail-beanie", "slot": "hat", "name": "Trail Beanie", "unlock_at_dumps": 0},
    {"id": "meadow-cap", "slot": "hat", "name": "Meadow Cap", "unlock_at_dumps": 0},
    {"id": "mug-hat", "slot": "hat", "name": "Mug Hat", "unlock_at_dumps": 3},
    {"id": "orange-pack", "slot": "bag", "name": "Orange Pack", "unlock_at_dumps": 0},
    {"id": "cozy-hoodie", "slot": "bag", "name": "Cozy Hoodie", "unlock_at_dumps": 0},
    {"id": "trail-raincoat", "slot": "bag", "name": "Trail Raincoat", "unlock_at_dumps": 0},
    {"id": "cozy-scarf", "slot": "bag", "name": "Explorer Scarf", "unlock_at_dumps": 0},
    {"id": "camp-lantern", "slot": "bag", "name": "Camp Lantern", "unlock_at_dumps": 3},
    {"id": "day-pack", "slot": "bag", "name": "Day Pack", "unlock_at_dumps": 5},
    {"id": "starter-specs", "slot": "glasses", "name": "Round Glasses", "unlock_at_dumps": 0},
    {"id": "trail-shades", "slot": "glasses", "name": "Trail Shades", "unlock_at_dumps": 5},
    {"id": "cozy-headphones", "slot": "glasses", "name": "Cozy Headphones", "unlock_at_dumps": 7},
]
_EXTRA_BY_ID = {e["id"]: e for e in EXTRA_ITEMS}
# Mascot fur swatches: all unlocked from the start.
DEFAULT_COLOR = "sand"
COLORS: List[dict] = [
    {"id": "sand", "name": "Sand", "hex": "#E8D2A6"},
    {"id": "sage", "name": "Sage", "hex": "#A9C5A0"},
    {"id": "peach", "name": "Peach", "hex": "#F6B79A"},
    {"id": "sky", "name": "Sky", "hex": "#A8D0E6"},
    {"id": "honey", "name": "Honey", "hex": "#F2C14E"},
]
_COLOR_IDS = {c["id"] for c in COLORS}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS dumps (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL, transcript TEXT NOT NULL,
  created_at TEXT NOT NULL, anchor TEXT NOT NULL,
  mode TEXT NOT NULL DEFAULT 'babble'
);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dump_id INTEGER NOT NULL REFERENCES dumps(id) ON DELETE CASCADE,
  pos INTEGER NOT NULL, text TEXT NOT NULL, category TEXT NOT NULL,
  who TEXT, when_iso TEXT, when_label TEXT, timed INTEGER NOT NULL DEFAULT 0,
  duration_min INTEGER NOT NULL, priority INTEGER NOT NULL, tone TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'todo', why TEXT, how TEXT
);
CREATE INDEX IF NOT EXISTS idx_tasks_dump ON tasks(dump_id);
CREATE TABLE IF NOT EXISTS gaps (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dump_id INTEGER NOT NULL REFERENCES dumps(id) ON DELETE CASCADE,
  kind TEXT NOT NULL, task_ids TEXT NOT NULL, question TEXT NOT NULL,
  options TEXT, resolved INTEGER NOT NULL DEFAULT 0, answer TEXT
);
CREATE INDEX IF NOT EXISTS idx_gaps_dump ON gaps(dump_id);
CREATE TABLE IF NOT EXISTS companion (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  xp INTEGER NOT NULL DEFAULT 0, dumps INTEGER NOT NULL DEFAULT 0,
  equipped TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS unlocked_items (
  item_id TEXT PRIMARY KEY, dumps_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS vocab (
  word TEXT PRIMARY KEY, weight INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL DEFAULT ''
);
INSERT OR IGNORE INTO companion (id, xp, dumps, equipped) VALUES (1, 0, 0, '{}');
"""

_ready: set = set()
_lock = threading.Lock()


def db_path() -> Path:
    env = os.environ.get("TRAILMIND_DB")
    return Path(env) if env else DEFAULT_DB


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    key = str(path.resolve())
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists()
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        with _lock:
            if key not in _ready or not existed:
                conn.executescript(_SCHEMA)
                try:
                    conn.execute("ALTER TABLE dumps ADD COLUMN mode TEXT NOT NULL DEFAULT 'babble'")
                except sqlite3.OperationalError:
                    pass
                conn.commit()
                _ready.add(key)
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with connect():
        pass


# ---------- dumps / tasks / gaps ----------

def insert_dump(conn, title: str, transcript: str, created_at: str, anchor: str,
                mode: str = "babble") -> int:
    cur = conn.execute(
        "INSERT INTO dumps (title, transcript, created_at, anchor, mode) VALUES (?, ?, ?, ?, ?)",
        (title, transcript, created_at, anchor, mode))
    return int(cur.lastrowid)


def get_dump_row(conn, dump_id: int):
    return conn.execute("SELECT * FROM dumps WHERE id = ?", (dump_id,)).fetchone()


def list_dumps(conn) -> List[dict]:
    rows = conn.execute(
        "SELECT d.id, d.title, d.created_at, "
        "(SELECT COUNT(*) FROM tasks t WHERE t.dump_id = d.id) AS task_count "
        "FROM dumps d ORDER BY d.id DESC").fetchall()
    return [dict(r) for r in rows]


def delete_dump(conn, dump_id: int) -> bool:
    """Delete a dump and its tasks/gaps (explicitly, so it works even if FK cascade is off)."""
    if get_dump_row(conn, dump_id) is None:
        return False
    conn.execute("DELETE FROM gaps WHERE dump_id = ?", (dump_id,))
    conn.execute("DELETE FROM tasks WHERE dump_id = ?", (dump_id,))
    conn.execute("DELETE FROM dumps WHERE id = ?", (dump_id,))
    return True


def insert_task(conn, dump_id: int, t: T) -> int:
    """Append one task at the end of a dump (pos = max + 1); returns the real id."""
    pos = conn.execute("SELECT COALESCE(MAX(pos), 0) + 1 FROM tasks WHERE dump_id = ?",
                       (dump_id,)).fetchone()[0]
    t.pos = int(pos)
    cur = conn.execute(
        "INSERT INTO tasks (dump_id, pos, text, category, who, when_iso, when_label, timed, "
        "duration_min, priority, tone, status, why, how) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (dump_id, t.pos, t.text, t.category, t.who, t.when_iso, t.when_label, int(t.timed),
         t.duration_min, t.priority, t.tone, t.status, t.why, t.how))
    t.id = int(cur.lastrowid)
    return t.id


def _task(r) -> T:
    return T(
        id=r["id"], pos=r["pos"], text=r["text"], category=r["category"], who=r["who"],
        when_iso=r["when_iso"], when_label=r["when_label"], timed=bool(r["timed"]),
        duration_min=r["duration_min"], priority=r["priority"], tone=r["tone"],
        status=r["status"], why=r["why"], how=r["how"])


def insert_tasks(conn, dump_id: int, tasks: List[T]) -> Dict[int, int]:
    """Insert parsed tasks; returns {position-id: real-id} and rewrites t.id in place."""
    mapping: Dict[int, int] = {}
    for t in tasks:
        cur = conn.execute(
            "INSERT INTO tasks (dump_id, pos, text, category, who, when_iso, when_label, timed, "
            "duration_min, priority, tone, status, why, how) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (dump_id, t.pos, t.text, t.category, t.who, t.when_iso, t.when_label, int(t.timed),
             t.duration_min, t.priority, t.tone, t.status, t.why, t.how))
        mapping[t.id] = int(cur.lastrowid)
        t.id = int(cur.lastrowid)
    return mapping


def get_tasks(conn, dump_id: int) -> List[T]:
    rows = conn.execute("SELECT * FROM tasks WHERE dump_id = ? ORDER BY pos, id", (dump_id,)).fetchall()
    return [_task(r) for r in rows]


def get_task(conn, task_id: int):
    r = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return (_task(r), r["dump_id"]) if r else (None, None)


_TASK_COLS = {"text", "category", "who", "when_iso", "when_label", "timed", "duration_min",
              "priority", "tone", "status", "why", "how"}


def update_task(conn, task_id: int, **fields) -> None:
    fields = {k: v for k, v in fields.items() if k in _TASK_COLS}
    if not fields:
        return
    if "timed" in fields:
        fields["timed"] = int(bool(fields["timed"]))
    cols = ", ".join(f"{k} = ?" for k in fields)  # column names come from a fixed whitelist
    conn.execute(f"UPDATE tasks SET {cols} WHERE id = ?", (*fields.values(), task_id))


# ---------- learned speech vocabulary ----------

def vocab_learn(conn, words: List[str]) -> None:
    """Upsert learned words (weight += 1). Case-insensitive: an existing spelling keeps its casing."""
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    for w in words:
        w = w.strip()
        if not w:
            continue
        row = conn.execute("SELECT word FROM vocab WHERE lower(word) = lower(?)", (w,)).fetchone()
        if row:
            conn.execute("UPDATE vocab SET weight = weight + 1, updated_at = ? WHERE word = ?",
                         (now, row["word"]))
        else:
            conn.execute("INSERT INTO vocab (word, weight, updated_at) VALUES (?, 1, ?)", (w, now))


def vocab_list(conn) -> List[dict]:
    rows = conn.execute("SELECT word, weight FROM vocab ORDER BY weight DESC, lower(word)").fetchall()
    return [{"word": r["word"], "weight": r["weight"]} for r in rows]


def vocab_delete(conn, word: str) -> None:
    conn.execute("DELETE FROM vocab WHERE lower(word) = lower(?)", (word,))


def _gap(r) -> G:
    return G(kind=r["kind"], task_ids=json.loads(r["task_ids"]), question=r["question"],
             options=json.loads(r["options"]) if r["options"] else None,
             resolved=bool(r["resolved"]), id=r["id"], answer=r["answer"])


def get_gaps(conn, dump_id: int) -> List[G]:
    rows = conn.execute("SELECT * FROM gaps WHERE dump_id = ? ORDER BY id", (dump_id,)).fetchall()
    return [_gap(r) for r in rows]


def get_gap(conn, gap_id: int):
    r = conn.execute("SELECT * FROM gaps WHERE id = ?", (gap_id,)).fetchone()
    return (_gap(r), r["dump_id"]) if r else (None, None)


def insert_gap(conn, dump_id: int, g: G) -> int:
    cur = conn.execute(
        "INSERT INTO gaps (dump_id, kind, task_ids, question, options, resolved, answer) "
        "VALUES (?,?,?,?,?,?,?)",
        (dump_id, g.kind, json.dumps(g.task_ids), g.question,
         json.dumps(g.options) if g.options is not None else None, int(g.resolved), g.answer))
    g.id = int(cur.lastrowid)
    return g.id


def update_gap(conn, gap_id: int, **fields) -> None:
    allowed = {"question", "options", "resolved", "answer"}
    sets, vals = [], []
    for k, v in fields.items():
        if k not in allowed:
            continue
        sets.append(f"{k} = ?")
        vals.append(json.dumps(v) if k == "options" and v is not None else (int(v) if k == "resolved" else v))
    if sets:
        conn.execute(f"UPDATE gaps SET {', '.join(sets)} WHERE id = ?", (*vals, gap_id))


# ---------- companion / wardrobe ----------

def _state_row(conn):
    return conn.execute("SELECT * FROM companion WHERE id = 1").fetchone()


def _wardrobe(dumps: int, ids: set, equipped: dict) -> dict:
    """Items grouped by tab. New mockup items first, then legacy catalog items of the same slot."""
    tabs: Dict[str, List[dict]] = {"hats": [], "bags": [], "glasses": [], "colors": []}
    rows = [dict(e, legacy=False) for e in EXTRA_ITEMS] + [dict(c, legacy=True) for c in CATALOG]
    for it in rows:
        cat = SLOT_CATEGORY.get(it["slot"])
        if cat is None:
            continue
        unlocked = (it["id"] in ids) if it["legacy"] else dumps >= it["unlock_at_dumps"]
        tabs[cat].append({
            "id": it["id"], "name": it["name"], "slot": it["slot"], "category": cat,
            "unlock_at_dumps": it["unlock_at_dumps"], "unlocked": unlocked,
            "dumps_left": 0 if unlocked else max(0, it["unlock_at_dumps"] - dumps),
            "equipped": equipped.get(it["slot"]) == it["id"],
        })
    for tab in ("hats", "bags", "glasses"):
        tabs[tab].sort(key=lambda x: (x["unlock_at_dumps"], x["id"]))
    cur = equipped.get("color") or DEFAULT_COLOR
    tabs["colors"] = [{"id": c["id"], "name": c["name"], "hex": c["hex"], "slot": "color",
                       "category": "colors", "unlock_at_dumps": 0, "unlocked": True,
                       "dumps_left": 0, "equipped": c["id"] == cur} for c in COLORS]
    return tabs


def companion_state(conn) -> dict:
    row = _state_row(conn)
    dumps = int(row["dumps"])
    ids = {r["item_id"] for r in conn.execute("SELECT item_id FROM unlocked_items")}
    equipped = {s: None for s in EQUIP_SLOTS}
    equipped["color"] = DEFAULT_COLOR
    equipped.update({k: v for k, v in json.loads(row["equipped"] or "{}").items() if k in EQUIP_SLOTS})
    if equipped.get("color") not in _COLOR_IDS:
        equipped["color"] = DEFAULT_COLOR
    return {
        "xp": int(row["xp"]),
        "dumps": dumps,
        "level": 1 + dumps // 2,
        "next_unlock_in": 2 - (dumps % 2),
        "unlocked": [dict(c) for c in CATALOG if c["id"] in ids],
        "equipped": equipped,
        "catalog": [dict(c) for c in CATALOG],
        "color": equipped["color"],
        "fur_color": equipped["color"],
        "colors": [dict(c, unlocked=True) for c in COLORS],
        "wardrobe": _wardrobe(dumps, ids, equipped),
    }


def record_dump(conn) -> List[dict]:
    """A dump was persisted: +10 XP, and unlock every catalog item now earned."""
    row = _state_row(conn)
    dumps = int(row["dumps"]) + 1
    conn.execute("UPDATE companion SET dumps = ?, xp = xp + 10 WHERE id = 1", (dumps,))
    have = {r["item_id"] for r in conn.execute("SELECT item_id FROM unlocked_items")}
    fresh = []
    for c in CATALOG:
        if c["unlock_at_dumps"] <= dumps and c["id"] not in have:
            conn.execute("INSERT INTO unlocked_items (item_id, dumps_at) VALUES (?, ?)", (c["id"], dumps))
            fresh.append(dict(c))
    return fresh


def add_xp(conn, amount: int) -> None:
    conn.execute("UPDATE companion SET xp = xp + ? WHERE id = 1", (amount,))


def get_item(item_id: str) -> Optional[dict]:
    return _BY_ID.get(item_id) or _EXTRA_BY_ID.get(item_id)


def get_color(color_id: str) -> Optional[dict]:
    return next((c for c in COLORS if c["id"] == color_id), None)


def equip(conn, slot: str, item_id: Optional[str]) -> None:
    row = _state_row(conn)
    equipped = json.loads(row["equipped"] or "{}")
    equipped[slot] = item_id
    conn.execute("UPDATE companion SET equipped = ? WHERE id = 1", (json.dumps(equipped),))


def is_unlocked(conn, item_id: str) -> bool:
    extra = _EXTRA_BY_ID.get(item_id)
    if extra is not None:
        return int(_state_row(conn)["dumps"]) >= extra["unlock_at_dumps"]
    return conn.execute("SELECT 1 FROM unlocked_items WHERE item_id = ?", (item_id,)).fetchone() is not None
