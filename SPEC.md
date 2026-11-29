# TrailMind SPEC v1.3 (frozen; v1 + v1.1 + v1.2 + v1.3 changelogs below)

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

## v1.2 changelog (Lead, 2026-11-29; ratifies the 7-screen redesign and local STT)
### New endpoints (as built)
- GET /api/stt/status -> {available:bool, loaded:bool, engine:'faster-whisper', model:str, offline:true, error:str|null, db_bytes:int}
- POST /api/transcribe (raw audio body, 16-bit PCM WAV preferred, max 25 MB) -> {text:str, offline:true, engine:str, rms?:float}. 503 code 'stt_unavailable' when the engine or model is not present locally.
- DELETE /api/dumps/{id} -> {ok:true, deleted_id:int}
- POST /api/dumps/{id}/tasks {title|text, category?, priority?, who?, when_text?, duration_min?} -> 201 {task:Task, dump:Dump} (corrected 2026-11-29: v1.2 first said "Task"; the built shape, which the UI uses, wins)
- POST /api/dumps accepts optional `voice_stress:int 0-100`.
### Local STT rules
- STT is OPTIONAL. The app must import, start and pass all non-STT tests with only fastapi + uvicorn installed. Import numpy and faster_whisper lazily inside api/stt.py functions, never at module top level.
- api/requirements.txt stays fastapi, uvicorn. Optional STT deps go in api/requirements-stt.txt (faster-whisper; it pulls numpy).
- Runtime NEVER downloads: WhisperModel(..., local_files_only=True) only. No online fallback. A missing model gives status available:false with a clear error, and /api/transcribe returns 503.
- Model download is an explicit, opt-in, online setup step: `pwsh ./run.ps1 -FetchModel` installs requirements-stt.txt and downloads the model once. Plain `run.ps1` installs requirements-stt.txt best-effort (warns and continues on failure) and never downloads models.
- Model: base.en int8 CPU (TRAILMIND_STT_MODEL env may override with tiny.en).
### UI contract (7-screen redesign)
- Screens are `<section data-screen="onboard|home|workspace|...">`; `body[data-screen]` names the active one.
- Onboarding bypass: localStorage `trailmind_onboarded='1'` skips onboarding straight to home (tests set it with add_init_script).
- Readiness signal (restored from v1.1, mandatory): `body[data-stream="idle|streaming|saving|saved"]`, set to `saved` only after POST /api/dumps resolves and the workspace has rendered.
- Workspace tabs: tab-map, tab-tasks, tab-calendar, tab-drafts (they replace tab-board/mindmap/grid/radar).
- Required data-testids: demo-<key> (x3, on home), hands-free-toggle, destress-toggle, qr-open, wardrobe-open, dyslexia-toggle (aria-pressed), tab-map, tab-tasks, tab-calendar, tab-drafts, task-card, task-check, mindmap-node, radar-item, timeline-conflict, resolve-overlaps, destress-item, unlock-toast, qr-svg, confetti, export-csv, export-md, export-ics.
- The service worker (web/sw.js) caches only same-origin GET shell files and never /api/*.

## v1.3 changelog (Lead, 2026-11-29; context-aware speech-to-text, additive)
Goal: transcription uses context (what was just said, what the app already knows, what the user has corrected) instead of decoding each clip blind. Everything stays on-device and deterministic apart from Whisper itself.
### api/stt_context.py (pure Python, stdlib only, no numpy, importable without faster-whisper)
- `vocabulary(conn) -> list[str]`: distinct people (`who`), dump titles' proper nouns, capitalised words from recent task texts (latest 50 dumps), plus learned words from the `vocab` table. Deterministic order (frequency desc, then alphabetical). Max 60 items.
- `build_prompt(context: str, vocab: list[str]) -> str`: Whisper initial_prompt. The domain line, then "Names: ...", then the last ~600 chars of `context` (preceding speech, trimmed at a word boundary). Total <= 800 chars, with the most recent context kept last.
- `correct(text: str, vocab: list[str], context: str = "") -> tuple[str, list[dict]]`: deterministic post-correction. Returns the new text and `corrections:[{from, to, reason}]`, with reason in {'vocab','time','homophone'}.
  - vocab: snap a word or bigram to a vocab entry when the similarity (difflib ratio on lowercase, plus a stdlib-implemented phonetic key match) is >= 0.85. Only for capitalised or out-of-dictionary tokens. Never touch common English words (keep a stopword/common-word list in the module).
  - time: repair spoken-time errors around time cues: "to pm"/"too pm" -> "2pm", "for pm" -> "4pm", "at to" -> "at 2" when followed by am/pm/o'clock, "half passed" -> "half past", "quarter too" -> "quarter to".
  - homophone: scheduling-context fixes only when the trigger word is adjacent: "meat with" -> "meet with", "male/mail the" stays mail, "right to"/"write to" -> "write to" before a person in vocab, "by Friday"/"buy Friday" -> "by Friday".
  Same input always gives the same output.
### Learning from edits
- New table `vocab(word TEXT PRIMARY KEY, weight INT, updated_at TEXT)`. When PATCH /api/tasks/{id} changes `text` or `who`, words in the new value that differ from the old (capitalised or length >= 4, not common words) are upserted with weight += 1.
- GET /api/stt/vocab -> {words:[{word, weight}]}; DELETE /api/stt/vocab/{word} -> {ok:true}.
### POST /api/transcribe (extended, backward compatible)
- Optional query params: `mode=live|final` (default final), `context=<url-encoded preceding text, max 1000 chars>`, `dump_id=<int>` (adds that dump's people and task words to the vocab).
- Whisper call: `initial_prompt=build_prompt(context, vocab)`, `hotwords` = top vocab names (faster-whisper >= 1.0), `condition_on_previous_text=True` for mode=final. beam_size 3 for live, 5 for final.
- Two-pass models: live uses the base model (TRAILMIND_STT_MODEL, default base.en). Final uses TRAILMIND_STT_FINAL_MODEL (default small.en) if cached locally, otherwise falls back to the base model. Never downloads at runtime; `run.ps1 -FetchModel` fetches both base.en and small.en.
- Response adds `raw_text:str` (before correction), `corrections:[{from,to,reason}]`, `model:str`, `mode:str`. Existing fields are unchanged.
- GET /api/stt/status adds `final_model:str` and `final_model_available:bool`.
### UI
- Live chunks call /api/transcribe?mode=live&context=<transcript so far, last 600 chars>. The final pass calls mode=final with context = text already in the input before recording started, and dump_id when a dump is open.
- When the final result arrives it replaces the live draft text (it does not append a duplicate).
- If `corrections` is non-empty, show a polite aria-live note, e.g. "Fixed 2 words using your context", with an expandable list (from -> to). No auto-dismiss under 5s.
