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

### Open items
1. pitch-demo (pitch/, README.md) is not started. The Gemini CLI needs this folder trusted, either with `GEMINI_CLI_TRUST_WORKSPACE=true` in the Swarm Control server env or by trusting it in the Gemini CLI. Then re-dispatch pitch-demo (Phase 1 task unchanged).
2. Without a fixed clock (no X-TrailMind-Now header), "2pm" in a live demo after 14:00 resolves to tomorrow. The overlap still shows.
3. Optional: vendor axe-core into tests/vendor so the axe test runs; make the unlock-toast E2E test independent of DB state.
4. A real QR scan with a phone (`pwsh ./run.ps1 -Lan`) has not been tested.
