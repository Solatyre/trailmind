# TrailMind Tasks

## Phase 0 (Lead)
- [x] Write AGENTS.md, SPEC.md, TASKS.md. Freeze contract (v1, bumped to v1.1 after Phase 1).

## Phase 1 (parallel, one synchronous `python .swarm/delegate.py --batch`)
- [x] nlp-backend: api/ app, parser, gaps/conflicts, stress, scheduler, ics, drafts, qr, wardrobe engine, SQLite, run.ps1 (+ -Lan)
- [x] companion-ui: web/ shell, SVG companion + wardrobe, 4 views, De-Stress Mode, voice loop, timeline, drafts, QR modal, a11y
- [x] qa-verify: pytest suites + Playwright E2E + WCAG checks + 320px overflow + zero-external-request check
- [ ] pitch-demo: pitch/slides.html (7 slides), pitch/demo-script.md (3:00), pitch/devpost.md, README.md (BLOCKED, see below)

## Phase 2 (Lead)
- [x] Integrate, run run.ps1 and pytest, grep for external URLs and innerHTML
- [x] Dispatch fix-only batch to owning workers
- [x] Wi-Fi-off rehearsal of all 3 demo dumps (simulated, see below)

## Done criteria
All pytest green, E2E green, 0 axe serious/critical violations, 0 external requests, 0px overflow at 320px, .ics validates, QR scans.

## Integration summary (Lead, 2026-11-28)

### Dispatch log
| Round | Workers | Outcome |
|---|---|---|
| 1 (build) | all 4 | companion-ui and qa-verify done. nlp-backend hit the 900s HTTP timeout but its full api/ and run.ps1 landed. pitch-demo failed: Gemini CLI refuses an untrusted workspace. |
| 2 (fixes) | nlp-backend, companion-ui, qa-verify | All three were cut off by the Claude 5-hour usage limit; their work was partly applied. |
| 3 (resume) | nlp-backend, companion-ui | Done: draft subjects cleaned; readiness signal wired into the UI. |
| 4 (fix) | qa-verify | Done: E2E stall fixed (`time.sleep` in `load_demo` blocked Playwright route handlers). |

### Contract changes
SPEC v1 → v1.1, additive only:
- `conflicts` = count of flagged blocks.
- Full zlib+base64url handoff payload, with QR versions up to 25.
- `body[data-stream]` readiness signal.
- Required data-testids.
- Draft subject rules.

### Verification (Lead, own runs)
- `pwsh ./run.ps1`: venv created, server on 127.0.0.1:8006. `/`, `/api/health` and `/api/qr.svg` all respond.
- Non-e2e suite (`pytest tests -q -m "not e2e"`): 87 passed, 2 skipped.
- Full suite (`pytest tests -q`):
  - 109 passed, 1 failed, 3 skipped. qa-verify's run on a fresh DB: 110 passed.
  - The failure is test isolation: `test_unlock_toast_appears_on_even_dump_count` fails once the server DB holds more than 30 dumps, because all 15 catalog items are unlocked by then. Run E2E against a fresh `TRAILMIND_DB`.
  - Skips: pitch/ is missing (2), and axe-core is not vendored (1). Playwright-based WCAG checks cover contrast, names, 24px targets, focus, live regions, reduced motion and 320px overflow.
- Static check: web/ has 0 external URLs (only the SVG xmlns) and 0 uses of innerHTML, outerHTML or insertAdjacentHTML.
- Offline rehearsal (fresh DB):
  - Network cut: Chromium ran with all non-loopback DNS disabled and every non-127.0.0.1 request aborted.
  - Peak District: streamed live over 9.0s; saved with 8 tasks, 15 mindmap nodes, 6 radar items, stress "overwhelmed" and 2 amber conflicts.
  - Thesis Sprint: 8 tasks, 11 radar items, 5.3s.
  - Founder Commute: 7 tasks, 2 conflicts, 5.6s.
  - Features: Auto-Resolve brought conflicts to 0, the QR modal rendered (v16 with full payload) and the unlock toast fired.
  - Leaks: 0 external requests, 0 page errors, and the server had 0 connections off this machine.
- The real Wi-Fi was not toggled, because the orchestrator needs the network. Do a physical Wi-Fi-off run before the pitch.

## Phase 3: v1.2 alignment (Lead, 2026-11-29)

Between 01:37 and 02:26, six commits by "Solatyre" added a 7-screen redesign, local Whisper speech-to-text, a PWA service worker and 4 new endpoints. The review found:
- A clean install crashed: numpy was imported at module level but not in the requirements.
- Speech-to-text could download a model at runtime.
- The README named the wrong model.
- SPEC had drifted from the code.
- 22 of 24 E2E tests failed against the new UI.

### Contract
SPEC v1.1 → v1.2:
- Ratifies the new endpoints and makes speech-to-text optional, lazy-imported and local-files-only, with `run.ps1 -FetchModel` as the only online step.
- Adds the onboarding bypass (`trailmind_onboarded`), the restored readiness signal, the new tab ids and the required testids.
- AGENTS.md rule 6 now allows on-device speech-to-text as its only exception.
- Correction: `POST /api/dumps/{id}/tasks` returns `{task, dump}`, matching the code the UI relies on.

### Dispatch
| Round | Workers | Outcome |
|---|---|---|
| 5 | all 4 | nlp-backend done: lazy imports, `requirements-stt.txt`, `-FetchModel`, no runtime download. companion-ui done: readiness signal fixed, `task-check` testid, sw cache v8. qa-verify hit the 900s HTTP timeout but kept running in the background (it held port 8006 until 03:44); its test updates landed. pitch-demo failed again on Gemini workspace trust. |
| 6 | qa-verify | Done: add-task tests updated to the corrected `{task, dump}` shape. |

### Verification (Lead, own runs)
- Clean-install check: `import api.main` succeeds with numpy and faster_whisper blocked, and the model is loaded with `local_files_only=True` only.
- With `pwsh ./run.ps1` confirmed as the owner of :8006, `/api/stt/status` reported `available:true`, `loaded:true` (base.en, offline).
- Full suite (`pytest tests -q`) with a fresh DB: 123 passed, 3 skipped. All E2E tests passed. The only 2 failures were the add-task tests, now fixed: non-e2e is 102 passed, 0 failed.
- Static check: web/ has 0 external URLs and 0 innerHTML, outerHTML or insertAdjacentHTML. The service worker never caches `/api/*`.
- Offline rehearsal at 390px, network blocked:

  | Demo | Saved after | Tasks | Mindmap nodes |
  |---|---|---|---|
  | Peak District | 4.9s | 9 | 16 |
  | Thesis Sprint | 6.2s | 11 | 16 |
  | Founder Commute | 5.1s | 9 | 19 |

  Auto-Resolve brought conflicts to 0, the QR rendered, there was no overflow, and there were 0 external requests, 0 page errors and 0 server connections off this machine.

### Open items
1. pitch-demo (`pitch/`, README fixes) is still blocked: the Gemini CLI needs this folder trusted (`GEMINI_CLI_TRUST_WORKSPACE=true` in the Swarm Control env, or trust it in the Gemini CLI). The README still says `tiny.en` and makes unverified claims ("Airplane Mode active", "0 B sent").
2. Thesis Sprint now flags "Book the library study room for Tuesday at 10am" as clashing with "Supervisor meeting at 10am Tuesday". The parser treats "book X for <time>" as happening at that time. This is a judgement call, not a SPEC breach.
3. companion-ui deviations, left in place because they're design choices:
   - Demos replay phrase by phrase and save once, instead of calling parse-preview with growing prefixes.
   - There is one radar bubble for the first open gap, not one per gap.
   - Handoff import sends the whole `#h=` token.
4. Some mindmap labels are clipped at the panel edge at 390px. The page itself doesn't overflow.
5. Without the X-TrailMind-Now header, "2pm" said after 14:00 resolves to tomorrow.
6. Still to do by hand: a real Wi-Fi-off run, a phone QR scan (`-Lan`), and `-FetchModel` on a clean machine. axe-core is not vendored.
7. Delegate calls over 900s lose their report while the worker keeps running. Check that a worker has exited before running E2E.

## Phase 4: context-aware speech-to-text (Lead, 2026-11-29, SPEC v1.3)
Trigger: the user found voice input inaccurate. Each clip was decoded blind, with a fixed prompt, no memory of earlier speech, no names and no correction pass.

### Built
- **`api/stt_context.py`** (nlp-backend):
  - Builds a vocabulary from the DB: people, titles, capitalised task words, and words learned from task edits.
  - Builds a context prompt from preceding speech and known names.
  - Runs a deterministic correction pass (vocab snap with a phonetic key, time phrases, scheduling homophones, titled names like "Doc to Patel" → "Dr Patel") with a common-word guard.
- **`/api/transcribe` and models:** takes `mode`, `context` and `dump_id`, and returns `raw_text`, `corrections`, `model` and `mode`. Two passes: base.en for live chunks, small.en for the final pass (now cached via `run.ps1 -FetchModel`).
- **Vocab learning:** a `vocab` table learns from PATCH edits, with GET/DELETE at `/api/stt/vocab`.
- **UI** (companion-ui):
  - Live chunks send the transcript so far as context; the final pass sends prior text and `dump_id`.
  - The final text replaces the live draft.
  - An accessible "Fixed N words using your context" note shows what was corrected.
  - Long recordings are committed in ~50s segments, so no audio is dropped. Tested: a 176s recording kept all 15 sentences in order.
- **Tests** (qa-verify): `tests/nlp/test_stt_context.py`, `tests/api/test_stt_vocab.py`, and the opt-in `tests/stt/test_accuracy.py` (`-m stt`, System.Speech clips).

### Verification (Lead)
- `pytest tests -q -m "not e2e"`: 136 passed, 3 skipped.
- Clean-install import is OK. web/ has no external URLs and no innerHTML.
- Accuracy suite on base.en: names 4/6 without context, 6/6 with context. With small.en on the final pass, names were 6/6 either way. Remaining errors are number formatting ("2 p.m.") and "Investor" heard as "Invest a".
- E2E was not rerun this round because the user is testing live on :8006; worker runs on :8016 covered the UI paths.

### Open
- Real-voice accuracy still needs the user's own testing. The synthetic clips are cleaner than a real mic.
- The "Fixed N words" note and the segment-failure fallback were not exercised with real corrections in a browser run.
