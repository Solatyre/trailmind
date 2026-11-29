# TrailMind SPEC v1.1 (frozen; v1 + changelog below)

Base: http://127.0.0.1:8006. JSON unless noted. Errors: {"error":{"code":str,"message":str}}. Static: / serves web/index.html.

## Types
Task {id:int, text:str, category:'work'|'personal'|'health'|'admin'|'social'|'idea', who:str|null, when_iso:str|null, when_label:str|null, duration_min:int, priority:1-3 (1=top), tone:'calm'|'urgent'|'overwhelmed'|'panicked', status:'todo'|'done', gap_ids:int[]}
Gap {id:int, kind:'who'|'when'|'why'|'how'|'overlap'|'contradiction', task_ids:int[], question:str, options:str[]|null, resolved:bool}
Node {id:str, type:'person'|'task'|'deadline'|'emotion'|'idea', label:str}
Edge {from:str, to:str, kind:str}
Stress {score:0-100, level:'calm'|'elevated'|'overwhelmed', cues:str[]}
Dump {id:int, title:str, transcript:str, created_at:str, tasks:Task[], gaps:Gap[], stress:Stress, mindmap:{nodes:Node[],edges:Edge[]}, top3:int[]}

## Endpoints
- GET /api/health -> {ok:true, version:'1'}
- GET /api/demos -> [{key:'peak-district'|'thesis-sprint'|'founder-commute', title, transcript}]
- POST /api/dumps {transcript:str, title?:str} -> Dump (parses, persists, advances companion XP; response also has companion:{unlocked_now:Item[]})
- GET /api/dumps -> [{id,title,created_at,task_count}]
- GET /api/dumps/{id} -> Dump
- POST /api/dumps/{id}/parse-preview {transcript} -> Dump (non-persisting, for live word-by-word streaming)
- PATCH /api/tasks/{task_id} {status?, text?, category?, who?, when_iso?, priority?} -> Task
- POST /api/dumps/{id}/answer {gap_id:int, answer:str} -> Dump (re-parses and recomputes gaps, schedule, mindmap)
- GET /api/dumps/{id}/schedule -> {blocks:[{task_id,start_iso,end_iso,conflict:bool}], conflicts:int}
- POST /api/dumps/{id}/resolve-overlaps -> {blocks:[...], moved:[{task_id,from_iso,to_iso}], conflicts:0}
- GET /api/dumps/{id}/export.ics -> text/calendar (valid RFC 5545, CRLF, UID, DTSTAMP, DTSTART, DTEND)
- GET /api/dumps/{id}/export.csv -> text/csv (Task,Category,Who,When,Priority,Tone,Status)
- GET /api/dumps/{id}/export.md -> text/markdown (Notion table)
- POST /api/drafts {dump_id:int, task_id:int, tone:'friendly'|'concise'|'formal'} -> {email:{to_hint,subject,body}, sms:{body}, mailto:str, sms_uri:str}
- GET /api/qr.svg?data=<str> -> image/svg+xml (pure-Python QR, byte mode, ECC M, quiet zone 4)
- POST /api/dumps/{id}/handoff -> {url:str, svg:str, bytes:int} (compact base64url payload in URL fragment; url uses LAN IP if -Lan, else 127.0.0.1)
- POST /api/handoff/import {payload:str} -> Dump
- GET /api/companion -> {xp:int, dumps:int, level:int, next_unlock_in:int, unlocked:Item[], equipped:{hat,outfit,glasses,companion,backdrop}, catalog:Item[]}
- POST /api/companion/equip {slot:str, item_id:str|null} -> companion state
Item {id, slot:'hat'|'outfit'|'glasses'|'companion'|'backdrop', name, unlock_at_dumps:int}

## Behaviour rules
- Unlock a new Item every 2 persisted dumps in a fixed order (catalog >= 12 items across all 5 slots). XP bar shows dumps mod 2.
- Time parsing: '2pm', '14:00', 'half past two', 'quarter to five', 'noon', 'tomorrow morning' (09:00), 'tonight' (19:00), weekdays. Default anchor date is injected via optional header X-TrailMind-Now for deterministic tests.
- Overlap = two timed tasks with intersecting [start, start+duration). Contradiction = same deliverable with two different deadline days. Gap who/when/why/how for tasks missing them.
- Stress: weighted cue lexicon (overwhelmed, panicking, too much, behind, ASAP, urgent, can't cope) plus punctuation and repetition; level thresholds 35 and 65. Level >= elevated promotes priority and sets tone.
- Demo transcripts must reproduce: Peak District = 2pm Sarah vs dentist overlap, Friday vs Thursday contradiction, landlord email missing when, text to Maya, stress >= 65. Thesis = >= 6 tasks, why/how gaps. Founder = standup vs call overlap, investor email draft.

## UI contract
web/index.html, web/js/*.js (ES modules), web/css/*.css. The UI fetches only relative /api/* URLs. The live stream calls parse-preview with growing transcript prefixes. Hands-Free Mode: SpeechSynthesis speaks gap.question, then SpeechRecognition captures the reply and POSTs /answer; fall back to a typed input where unsupported.

## Clarifications (part of v1, frozen before dispatch)
- IDs: task, gap and dump ids are global SQLite integers. Mindmap node ids are strings: `p:<name-lower>`, `t:<task_id>`, `d:<when_iso>`, `e:<level>`, `i:<task_id>`. Edge.kind in {'involves','due','feels','relates'}.
- Live preview before a dump exists: `POST /api/dumps/0/parse-preview` is valid (id 0 = unsaved). Preview Task/Gap ids are 1-based positions and are never persisted.
- POST /api/dumps response = Dump plus top-level `companion:{unlocked_now:Item[]}`. GET /api/dumps/{id} omits `companion`.
- X-TrailMind-Now: naive local ISO 8601 (`2026-11-28T08:00:00`). Without it, use the server's local now. All *_iso fields are naive local `YYYY-MM-DDTHH:MM:SS`. Default duration_min = 30 (60 for meetings/calls/appointments).
- Demos are parsed relative to the anchor. Peak District overlap is at 14:00 on the anchor date.
- Status codes: 200 OK; 404 code 'not_found'; 422 code 'validation_error' (also wrap FastAPI's default 422 in the error envelope); 409 code 'locked' when equipping an item that is not unlocked. item_id null unequips.
- Companion level = 1 + dumps // 2. next_unlock_in = 2 - (dumps % 2). Item ids are stable kebab-case strings.
- Handoff url = `http://<host>:8006/#h=<payload>`; `payload` for /api/handoff/import is the string after `#h=`. The UI auto-imports on load when `location.hash` starts with `#h=`.
- Drafts: `mailto` = `mailto:?subject=..&body=..` (percent-encoded), `sms_uri` = `sms:?&body=..`.
- Test DB override: env `TRAILMIND_DB` (path) replaces api/data/trailmind.sqlite3 when set. App factory: `api.main:app` (module-level) and `api.main.create_app()`.
- Python package layout: `api/__init__.py` exists; tests run from the repo root with `pytest tests -q` (tests/conftest.py adds the root to sys.path). No pytest -c flag.

## v1.1 changelog (Lead, after Phase 1 integration; additive, no shape changes)
- Schedule `conflicts` = number of blocks with `conflict:true` (not pairs). resolve-overlaps still returns `conflicts:0`.
- Handoff payload = base64url(zlib(JSON {"v":1,"title","transcript","now"})) with no padding. Import re-parses deterministically using `now`. The QR encoder supports versions 1-25 at ECC M so typical dumps fit. The `~<dump_id>` reference form is a fallback only when the payload exceeds v25-M capacity.
- UI readiness signal: `<body data-stream="idle|streaming|saving|saved">`. Set it to `saved` only after POST /api/dumps resolves and every view has re-rendered.
- Required data-testids (added to the companion-ui brief list): task-card, task-check, mindmap-node, radar-item, timeline-conflict, destress-item, unlock-toast, qr-svg, confetti (canvas or svg, present while animating), export-csv, export-md, export-ics. The dyslexia toggle exposes its state via aria-pressed.
- Drafts: the subject/body describe the task's action (time phrases and filler removed), e.g. "Investor call" not "at half past ten".
