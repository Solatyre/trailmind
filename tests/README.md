# TrailMind tests

All suites run from the repository root. No `pytest.ini` is used; the `e2e` marker is registered in `tests/conftest.py`.

## Layout

| Path | What it covers |
| --- | --- |
| `tests/conftest.py` | Adds the repo root to `sys.path`, points `TRAILMIND_DB` at a temp file before `api.main` is imported, provides `client`, `db_path` and `now` (`X-TrailMind-Now: 2026-11-28T08:00:00`) fixtures. |
| `tests/helpers.py` | Shape validators taken from SPEC.md, ICS unfolding, QR SVG module-grid parser. |
| `tests/api/` | Every SPEC endpoint and error envelope (`test_endpoints.py`), SPEC v1.2 endpoints (`test_v12_endpoints.py`: delete dump, add task, `voice_stress`, `/api/stt/status`, empty `/api/transcribe`), optional STT (`test_stt_optional.py`: app imports with numpy and faster_whisper blocked, in a subprocess), ICS (`test_ics.py`), QR (`test_qr.py`), companion wardrobe (`test_wardrobe.py`). |
| `tests/nlp/` | Time phrases, weekdays, durations, gaps, overlap, contradiction, stress thresholds 35 and 65, priority promotion, determinism, demo expectations. All NLP tests go through `POST /api/dumps/0/parse-preview`. |
| `tests/e2e/` | Playwright (Python, Chromium) against a running server (`TRAILMIND_URL`, default `http://127.0.0.1:8006`). Marked `e2e`. `test_ui.py` covers the SPEC v1.2 UI; `test_v13_ui.py` covers v1.3: demo anchoring at 20:00 today, the Off-Grid Privacy Proof (0 external hosts), the `Fixed N words` corrections note driven by a fake microphone (WAV synthesized with System.Speech, canned `/api/transcribe`), and mindmap nodes inside the panel at 390px. |
| `tests/api/test_v13_contract.py` | SPEC v1.3 over HTTP: the thesis-sprint library and supervisor double booking must produce an overlap gap. |
| `tests/nlp/test_stt_context.py` | SPEC v1.3 `api.stt_context`: `vocabulary()` ordering, dedup, 60-item cap; `build_prompt()` length <= 800, names, recent context last; `correct()` vocab, time and homophone cases plus guard cases that must not change; determinism. Imports the module with numpy and faster_whisper blocked. |
| `tests/api/test_stt_vocab.py` | SPEC v1.3 endpoints: PATCH learns words, `GET /api/stt/vocab` shape, `DELETE /api/stt/vocab/{word}`, `/api/transcribe` 422 for a bad `mode` and for `context` over 1000 chars, empty body gives `{text:''}` or 503, `/api/stt/status` has `final_model` and `final_model_available`. Never loads a model. |
| `tests/stt/test_accuracy.py` | Opt-in (`-m stt`). Synthesizes 5 name-heavy clips with Windows System.Speech, transcribes each in-process with and without context, prints WER and name accuracy, and asserts name accuracy with context >= without and >= 0.8. Skips off Windows, without faster-whisper/numpy, or without a cached base model. Never downloads. |
| `tests/static/` | Greps `web/` and `pitch/` for external URLs and `innerHTML`/`outerHTML`/`insertAdjacentHTML`; checks that `web/sw.js` never precaches or caches `/api/` paths (`test_service_worker.py`). |

## Commands

Install the test dependencies once:

```powershell
python -m pip install pytest httpx fastapi playwright
python -m playwright install chromium
```

Fast suites (API, NLP, static). No server needed:

```powershell
python -m pytest tests -q -m "not e2e"
```

E2E suite. Start a server on a fresh temp database and a spare port, run the suite against it, then stop the server:

```powershell
$env:TRAILMIND_DB = "$env:TEMP\trailmind-e2e.sqlite3"
Remove-Item $env:TRAILMIND_DB -ErrorAction SilentlyContinue
python -m uvicorn api.main:app --host 127.0.0.1 --port 8036   # in another terminal
$env:TRAILMIND_URL = "http://127.0.0.1:8036"
python -m pytest tests -q -m e2e -p no:cacheprovider
# then stop the uvicorn process and confirm port 8036 is closed
```

To run against the default server instead, leave `TRAILMIND_URL` unset and start the server on `127.0.0.1:8006` (for example with `run.ps1`). The e2e fixtures take the host and port for their availability probe from `TRAILMIND_URL`.

STT accuracy (opt-in; never part of the default run). Needs Windows, `api/requirements-stt.txt` and a cached `base.en` model. Use `-s` to see the table:

```powershell
python -m pytest tests/stt -q -m stt -s -p no:cacheprovider
```

Everything:

```powershell
python -m pytest tests -q
```

E2E tests are skipped (not failed) when `playwright` is missing or nothing listens on `127.0.0.1:8006`. Set `TRAILMIND_URL` to point the E2E suite at another local address.

## Notes

- API tests use a fresh SQLite file per test (`TRAILMIND_DB`) via `api.main.create_app()`. If the app binds its database path at import time, tests share one file, so companion tests read absolute counts from `GET /api/companion` rather than assuming zero.
- E2E tests create dumps by clicking demo buttons. Point the server at a fresh temp file with `TRAILMIND_DB` (see above) so the real `api/data/trailmind.sqlite3` is never touched. The unlock-toast test skips when every catalog item is already unlocked.
- The workspace tab bar (`tab-map`, `tab-tasks`, `tab-calendar`, `tab-drafts`) is hidden at desktop width, so tab navigation tests use a 390px phone viewport.
- Accessibility: if `tests/vendor/axe.min.js` is present, the axe test runs (serious and critical violations fail). Otherwise that test is skipped and the Playwright checks cover names, focus, contrast sampling and 24px targets.
- QR matrix tests assume unit-module SVG geometry with a 4-module quiet zone (see `tests/helpers.svg_module_grid`).
- Do not leave a server running after the E2E suite; stop it when finished.
