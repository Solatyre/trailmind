"""Orchestration: parse -> persist -> gaps -> schedule -> exports, shared by the routes."""
from __future__ import annotations

import base64
import binascii
import json
import os
import re
import zlib
from datetime import datetime
from typing import Dict, List, Optional, Set

from . import db, qr, schedule, stt_context
from .drafts import build_draft, has_comm_intent
from .errors import ApiError, invalid, not_found
from .nlp import timeparse as tp
from .nlp.gaps import detect_gaps
from .nlp.mindmap import build_mindmap, select_top3, task_group
from .nlp.models import G, ISO_FMT, T, sort_gaps
from .nlp.parser import categorise, normalise, parse_tasks
from .nlp.stress import level_for, score_stress

SUPPRESS_KINDS = {"who", "when", "why", "how"}
MAX_PAYLOAD_BYTES = 200_000


def server_now() -> datetime:
    return datetime.now().replace(microsecond=0)


def stress_of(transcript: str) -> dict:
    return score_stress(normalise(transcript))


def _resolve_mode(requested: Optional[str], tasks: List[T], stress: dict,
                  voice_stress: Optional[int] = None) -> str:
    if requested in ("babble", "vent"):
        return requested
    overwhelmed = stress["level"] == "overwhelmed" or (voice_stress is not None and voice_stress >= 65)
    if overwhelmed and len(tasks) <= 1:
        return "vent"
    return "babble"


def _validation_line(mode: str, stress: dict) -> str:
    if mode == "vent":
        return "That sounds like a lot to carry at once, so let's separate what you can actually control right now."
    if stress["level"] == "overwhelmed":
        return "There is a lot on your plate here, so we can take it one small step at a time."
    if stress["level"] == "elevated":
        return "A few things are competing for attention, so let's line up the first step."
    return "Everything is laid out clearly so you can pick where to start."


# ---------- assembling Dump JSON ----------

def assemble(dump_id: int, title: str, transcript: str, created_at: str,
             tasks: List[T], gaps: List[G], mode: str = "babble") -> dict:
    gaps = sort_gaps(gaps)
    for t in tasks:
        t.gap_ids = [g.id for g in gaps if not g.resolved and t.id in g.task_ids]
    stress = stress_of(transcript)
    task_dicts = []
    for t in tasks:
        d = t.public()
        if mode == "vent":
            d["group"] = task_group(t)
        task_dicts.append(d)
    draft_task_ids = [t.id for t in tasks if has_comm_intent(t.text)]
    return {
        "id": dump_id, "title": title, "transcript": transcript, "created_at": created_at,
        "mode": mode, "validation": _validation_line(mode, stress),
        "draft_task_ids": draft_task_ids,
        "tasks": task_dicts, "gaps": [g.public() for g in gaps],
        "stress": stress, "mindmap": build_mindmap(tasks, gaps, stress, mode=mode, title=title),
        "top3": select_top3(tasks),
    }


def dump_json(conn, dump_id: int) -> dict:
    row = db.get_dump_row(conn, dump_id)
    if row is None:
        raise not_found("dump")
    mode = row["mode"] if "mode" in row.keys() else "babble"
    return assemble(row["id"], row["title"], row["transcript"], row["created_at"],
                    db.get_tasks(conn, dump_id), db.get_gaps(conn, dump_id), mode=mode)


def preview(conn, dump_id: int, transcript: str, now: Optional[datetime],
            mode: Optional[str] = None) -> dict:
    title, created = "Live preview", None
    anchor = now
    stored_mode = None
    if dump_id:
        row = db.get_dump_row(conn, dump_id)
        if row is None:
            raise not_found("dump")
        title, created = row["title"], row["created_at"]
        anchor = anchor or tp.parse_iso(row["anchor"])
        stored_mode = row["mode"] if "mode" in row.keys() else None
    anchor = anchor or server_now()
    tasks, stress = parse_tasks(transcript, anchor)
    effective_mode = _resolve_mode(mode or stored_mode, tasks, stress)
    gaps = detect_gaps(tasks)
    for i, g in enumerate(gaps, 1):
        g.id = i
    return assemble(dump_id, title, transcript, created or anchor.strftime(ISO_FMT),
                    tasks, gaps, mode=effective_mode)


# ---------- gaps ----------

def sync_gaps(conn, dump_id: int) -> None:
    """Make stored gaps match the current tasks; answered gaps stay as resolved."""
    tasks = db.get_tasks(conn, dump_id)
    desired = detect_gaps(tasks)
    existing = db.get_gaps(conn, dump_id)
    resolved_keys = {g.key for g in existing if g.resolved and g.kind in SUPPRESS_KINDS}
    open_by_key = {g.key: g for g in existing if not g.resolved}
    keep: Set[tuple] = set()
    for d in desired:
        if d.kind in SUPPRESS_KINDS and d.key in resolved_keys:
            continue
        keep.add(d.key)
        cur = open_by_key.get(d.key)
        if cur is None:
            db.insert_gap(conn, dump_id, d)
        elif cur.question != d.question or cur.options != d.options:
            db.update_gap(conn, cur.id, question=d.question, options=d.options)
    for key, g in open_by_key.items():
        if key not in keep:
            db.update_gap(conn, g.id, resolved=True)


# ---------- create / list / get ----------

def create_dump(conn, transcript: str, title: Optional[str], anchor: datetime,
                voice_stress: Optional[int] = None, mode: Optional[str] = None) -> dict:
    tasks, stress = parse_tasks(transcript, anchor)
    effective_mode = _resolve_mode(mode, tasks, stress, voice_stress)
    if effective_mode == "vent":
        can_do = [t for t in tasks if task_group(t) == "what_i_can_do"]
        if can_do and not any(t.priority == 1 for t in can_do):
            can_do[0].priority = 1
    if voice_stress is not None and voice_stress >= 55:
        for t in tasks[:3]:
            if t.priority > 1:
                t.priority = 1
    title = (title or "").strip() or f"Brain dump {anchor:%a %d %b}"
    iso = anchor.strftime(ISO_FMT)
    dump_id = db.insert_dump(conn, title, transcript, iso, iso, mode=effective_mode)
    db.insert_tasks(conn, dump_id, tasks)
    sync_gaps(conn, dump_id)
    unlocked = db.record_dump(conn)
    out = dump_json(conn, dump_id)
    if voice_stress is not None and voice_stress > out["stress"]["score"]:
        out["stress"]["score"] = int(voice_stress)
        out["stress"]["level"] = level_for(int(voice_stress))
        out["stress"]["voice_detected"] = True
        if "rushed vocal tone" not in out["stress"]["cues"]:
            out["stress"]["cues"].append("rushed vocal tone")
    out["companion"] = {"unlocked_now": unlocked}
    return out


def delete_dump(conn, dump_id: int) -> dict:
    if not db.delete_dump(conn, dump_id):
        raise not_found("dump")
    return {"ok": True, "deleted_id": dump_id}


# ---------- tasks ----------

def add_task(conn, dump_id: int, body, now: Optional[datetime]) -> dict:
    """Persist a manually added node; gaps are re-synced so alert cards update immediately."""
    if db.get_dump_row(conn, dump_id) is None:
        raise not_found("dump")
    text = (body.title or body.text or "").strip()
    anchor = _anchor_for(conn, dump_id, now)
    t = T(id=0, pos=0, text=text, category=body.category or categorise(text),
          who=(body.who or "").strip() or None,
          priority=body.priority or 2,
          duration_min=body.duration_min or 30)
    when = (body.when_text or "").strip()
    if when:
        hit = tp.parse_when(when, anchor)
        if hit:
            t.when_iso, t.when_label, t.timed = hit.dt.strftime(ISO_FMT), hit.label, bool(hit.timed)
        else:
            t.when_label = when[:40]
    task_id = db.insert_task(conn, dump_id, t)
    sync_gaps(conn, dump_id)
    dump = dump_json(conn, dump_id)
    task = next(x for x in dump["tasks"] if x["id"] == task_id)
    return {"task": task, "dump": dump}

def _anchor_for(conn, dump_id: int, now: Optional[datetime]) -> datetime:
    row = db.get_dump_row(conn, dump_id)
    return now or tp.parse_iso(row["anchor"])


def patch_task(conn, task_id: int, patch, now: Optional[datetime]) -> dict:
    task, dump_id = db.get_task(conn, task_id)
    if task is None:
        raise not_found("task")
    sent = patch.model_fields_set
    fields: Dict[str, object] = {}
    for k in ("status", "text", "category", "priority"):
        v = getattr(patch, k)
        if k in sent and v is not None:
            fields[k] = v.strip() if k == "text" else v
    if "who" in sent:
        fields["who"] = (patch.who or "").strip() or None
    if "when_iso" in sent:
        if patch.when_iso is None or not patch.when_iso.strip():
            fields.update(when_iso=None, when_label=None, timed=False)
        else:
            raw = patch.when_iso.strip()
            try:
                dt = tp.parse_iso(raw)
            except ValueError:
                raise invalid("when_iso must be a naive ISO 8601 datetime like 2026-11-28T14:00:00")
            anchor = _anchor_for(conn, dump_id, now)
            has_time = "T" in raw or " " in raw
            fields.update(when_iso=dt.strftime(ISO_FMT), timed=has_time,
                          when_label=tp.label_for(dt, anchor, has_time))
    learn: List[str] = []
    for k in ("text", "who"):
        if k in fields and fields[k] and fields[k] != getattr(task, k):
            learn += stt_context.learned_words(getattr(task, k) or "", fields[k])
    db.update_task(conn, task_id, **fields)
    if learn:
        db.vocab_learn(conn, learn)
    sync_gaps(conn, dump_id)
    tasks = db.get_tasks(conn, dump_id)
    gaps = db.get_gaps(conn, dump_id)
    for t in tasks:
        t.gap_ids = [g.id for g in gaps if not g.resolved and t.id in g.task_ids]
    return next(t for t in tasks if t.id == task_id).public()


# ---------- schedule ----------

def schedule_for(conn, dump_id: int, now: Optional[datetime] = None) -> dict:
    if db.get_dump_row(conn, dump_id) is None:
        raise not_found("dump")
    return schedule.schedule_json(db.get_tasks(conn, dump_id), _anchor_for(conn, dump_id, now))


def resolve(conn, dump_id: int, now: Optional[datetime], pinned: Optional[Set[int]] = None) -> dict:
    if db.get_dump_row(conn, dump_id) is None:
        raise not_found("dump")
    anchor = _anchor_for(conn, dump_id, now)
    tasks = db.get_tasks(conn, dump_id)
    blocks = schedule.build_blocks(tasks)
    final, moved = schedule.resolve_overlaps(blocks, pinned)
    for tid, _, new_start in moved:
        db.update_task(conn, tid, when_iso=new_start.strftime(ISO_FMT), timed=True,
                       when_label=tp.label_for(new_start, anchor, True))
    sync_gaps(conn, dump_id)
    final = final + schedule.booking_blocks(db.get_tasks(conn, dump_id), final, anchor)
    return {
        "blocks": schedule.blocks_json(final),
        "moved": [{"task_id": tid, "from_iso": a.strftime(ISO_FMT), "to_iso": b.strftime(ISO_FMT)}
                  for tid, a, b in moved],
        "conflicts": 0,
    }


# ---------- answers ----------

def answer_gap(conn, dump_id: int, gap_id: int, answer: str, now: Optional[datetime]) -> dict:
    row = db.get_dump_row(conn, dump_id)
    if row is None:
        raise not_found("dump")
    gap, gap_dump = db.get_gap(conn, gap_id)
    if gap is None or gap_dump != dump_id:
        raise not_found("gap")
    anchor = _anchor_for(conn, dump_id, now)
    text = answer.strip()
    by_id = {t.id: t for t in db.get_tasks(conn, dump_id)}
    targets = [by_id[i] for i in gap.task_ids if i in by_id]
    if gap.kind == "who":
        for t in targets:
            db.update_task(conn, t.id, who=text[:80])
    elif gap.kind == "when":
        hit = tp.parse_when(text, anchor)
        for t in targets:
            if hit:
                db.update_task(conn, t.id, when_iso=hit.dt.strftime(ISO_FMT),
                               when_label=hit.label, timed=hit.timed)
            else:
                db.update_task(conn, t.id, when_label=text[:40])
    elif gap.kind in ("why", "how"):
        for t in targets:
            db.update_task(conn, t.id, **{gap.kind: text[:300]})
    elif gap.kind == "contradiction":
        hit = tp.parse_when(text, anchor)
        if hit is None:
            raise invalid("Could not understand which day you meant. Try a weekday such as 'Friday'.")
        for t in targets:
            old = tp.parse_iso(t.when_iso) if t.when_iso else None
            h, m = (old.hour, old.minute) if (old and t.timed) else (9, 0)
            new = datetime(hit.dt.year, hit.dt.month, hit.dt.day, h, m)
            db.update_task(conn, t.id, when_iso=new.strftime(ISO_FMT),
                           when_label=tp.label_for(new, anchor, t.timed))
    elif gap.kind == "overlap":
        pinned: Set[int] = set()
        opts = [o.lower() for o in (gap.options or [])]
        low = text.lower()
        if len(gap.task_ids) == 2 and len(opts) >= 2 and low == opts[0]:
            pinned = {gap.task_ids[0]}
        elif len(gap.task_ids) == 2 and len(opts) >= 2 and low == opts[1]:
            pinned = {gap.task_ids[1]}
        else:
            hit = tp.parse_when(text, anchor)
            if hit and hit.timed and len(targets) == 2:
                db.update_task(conn, targets[1].id, when_iso=hit.dt.strftime(ISO_FMT),
                               when_label=hit.label, timed=True)
        db.update_gap(conn, gap_id, resolved=True, answer=text)
        resolve(conn, dump_id, now, pinned)
        db.add_xp(conn, 2)
        return dump_json(conn, dump_id)
    db.update_gap(conn, gap_id, resolved=True, answer=text)
    db.add_xp(conn, 2)
    sync_gaps(conn, dump_id)
    return dump_json(conn, dump_id)


# ---------- exports / drafts ----------

def _dump_and_tasks(conn, dump_id: int):
    row = db.get_dump_row(conn, dump_id)
    if row is None:
        raise not_found("dump")
    return row, db.get_tasks(conn, dump_id)


def export_ics(conn, dump_id: int) -> str:
    row, tasks = _dump_and_tasks(conn, dump_id)
    return schedule.build_ics(dump_id, row["title"], row["created_at"], tasks)


def export_csv(conn, dump_id: int) -> str:
    return schedule.build_csv(_dump_and_tasks(conn, dump_id)[1])


def export_md(conn, dump_id: int) -> str:
    return schedule.build_md(_dump_and_tasks(conn, dump_id)[1])


def draft(conn, dump_id: int, task_id: int, tone: str) -> dict:
    _, tasks = _dump_and_tasks(conn, dump_id)
    task = next((t for t in tasks if t.id == task_id), None)
    if task is None:
        raise not_found("task")
    return build_draft(task, tone)


# ---------- handoff ----------

def _host_base() -> str:
    host = os.environ.get("TRAILMIND_LAN_IP") or "127.0.0.1"
    port = os.environ.get("TRAILMIND_PORT") or "8006"
    return f"http://{host}:{port}/#h="


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def handoff(conn, dump_id: int) -> dict:
    row = db.get_dump_row(conn, dump_id)
    if row is None:
        raise not_found("dump")
    body = json.dumps({"v": 1, "title": row["title"], "transcript": row["transcript"],
                       "now": row["anchor"]}, separators=(",", ":"), ensure_ascii=False)
    payload = _b64u(zlib.compress(body.encode("utf-8"), 9))
    base = _host_base()
    url = base + payload
    if len(url.encode()) > qr.MAX_BYTES:
        # Too big for a v10-M QR: hand over a reference the LAN peer resolves against this server.
        url = f"{base}~{dump_id}"
    return {"url": url, "svg": qr.to_svg(url), "bytes": len(url.encode())}


def _decode_payload(p: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", p):
        raise invalid("payload is not valid base64url")
    try:
        raw = base64.urlsafe_b64decode(p + "=" * (-len(p) % 4))
        d = zlib.decompressobj()
        text = d.decompress(raw, MAX_PAYLOAD_BYTES)
        if d.unconsumed_tail:
            raise invalid("payload too large")
        data = json.loads(text.decode("utf-8"))
    except ApiError:
        raise
    except (binascii.Error, zlib.error, ValueError, UnicodeDecodeError):
        raise invalid("payload could not be decoded")
    if isinstance(data, list) and len(data) >= 4:
        _, anchor, title, transcript = data[:4]
    elif isinstance(data, dict):
        anchor = data.get("now") or data.get("anchor")
        title = data.get("title")
        transcript = data.get("transcript")
    else:
        raise invalid("payload has an unknown shape")
    if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 20000:
        raise invalid("payload transcript is missing or invalid")
    return {"anchor": anchor if isinstance(anchor, str) else None,
            "title": title if isinstance(title, str) else None, "transcript": transcript}


def import_handoff(conn, payload: str, now: Optional[datetime]) -> dict:
    p = payload.strip()
    if p.startswith("#h="):
        p = p[3:]
    if p.startswith("~"):
        if not p[1:].isdigit():
            raise invalid("payload reference is invalid")
        return dump_json(conn, int(p[1:]))
    data = _decode_payload(p)
    try:
        anchor = tp.parse_iso(data["anchor"]) if data["anchor"] else (now or server_now())
    except ValueError:
        anchor = now or server_now()
    tasks, _ = parse_tasks(data["transcript"], anchor)
    title = ((data["title"] or "").strip() or f"Brain dump {anchor:%a %d %b}")[:120]
    iso = anchor.strftime(ISO_FMT)
    dump_id = db.insert_dump(conn, title, data["transcript"], iso, iso)
    db.insert_tasks(conn, dump_id, tasks)
    sync_gaps(conn, dump_id)
    return dump_json(conn, dump_id)


# ---------- companion ----------

def equip(conn, slot: Optional[str], item_id: Optional[str],
          color: Optional[str] = None) -> dict:
    """Equip an item into a slot and/or pick a fur colour swatch (all swatches always unlocked)."""
    if slot is None and color is None:
        raise invalid("slot or color is required")
    if color is not None:
        if db.get_color(color) is None:
            raise invalid(f"color must be one of {', '.join(c['id'] for c in db.COLORS)}")
    if slot is not None:
        slot = db.CATEGORY_SLOT.get(slot, slot)  # accept tab names: hats/bags/colors
        if slot not in db.EQUIP_SLOTS:
            raise invalid(f"slot must be one of {', '.join(db.EQUIP_SLOTS)}")
        if slot == "color":
            if item_id is not None and db.get_color(item_id) is None:
                raise not_found("item")
            color = item_id if item_id is not None else (color or db.DEFAULT_COLOR)
            slot, item_id = None, None
        elif item_id is not None:
            item = db.get_item(item_id)
            if item is None:
                raise not_found("item")
            if item["slot"] != slot:
                raise invalid(f"item '{item_id}' does not fit the '{slot}' slot")
            if not db.is_unlocked(conn, item_id):
                raise ApiError(409, "locked", f"'{item['name']}' is not unlocked yet")
    if slot is not None:
        db.equip(conn, slot, item_id)
    if color is not None:
        db.equip(conn, "color", color)
    return db.companion_state(conn)
