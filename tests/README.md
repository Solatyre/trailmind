# TrailMind tests

All suites run from the repository root. No `pytest.ini` is used; the `e2e` marker is registered in `tests/conftest.py`.

## Layout

| Path | What it covers |
| --- | --- |
| `tests/conftest.py` | Adds the repo root to `sys.path`, points `TRAILMIND_DB` at a temp file before `api.main` is imported, provides `client`, `db_path` and `now` (`X-TrailMind-Now: 2026-11-28T08:00:00`) fixtures. |
| `tests/helpers.py` | Shape validators taken from SPEC.md, ICS unfolding, QR SVG module-grid parser. |
| `tests/api/` | Every SPEC endpoint and error envelope (`test_endpoints.py`), ICS (`test_ics.py`), QR (`test_qr.py`), companion wardrobe (`test_wardrobe.py`). |
| `tests/nlp/` | Time phrases, weekdays, durations, gaps, overlap, contradiction, stress thresholds 35 and 65, priority promotion, determinism, demo expectations. All NLP tests go through `POST /api/dumps/0/parse-preview`. |
| `tests/e2e/` | Playwright (Python, Chromium) against a running server on `127.0.0.1:8006`. Marked `e2e`. |
| `tests/static/` | Greps `web/` and `pitch/` for external URLs and `innerHTML`/`outerHTML`/`insertAdjacentHTML`. |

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

E2E suite. Start the server first in another terminal with `.\run.ps1`, then:

```powershell
python -m pytest tests -q -m e2e
```

Everything:

```powershell
python -m pytest tests -q
```

E2E tests are skipped (not failed) when `playwright` is missing or nothing listens on `127.0.0.1:8006`. Set `TRAILMIND_URL` to point the E2E suite at another local address.

## Notes

- API tests use a fresh SQLite file per test (`TRAILMIND_DB`) via `api.main.create_app()`. If the app binds its database path at import time, tests share one file, so companion tests read absolute counts from `GET /api/companion` rather than assuming zero.
- E2E tests run against the live server database (`api/data/trailmind.sqlite3`). They create dumps by clicking demo buttons and tolerate existing data.
- Accessibility: if `tests/vendor/axe.min.js` is present, the axe test runs (serious and critical violations fail). Otherwise that test is skipped and the Playwright checks cover names, focus, contrast sampling and 24px targets.
- QR matrix tests assume unit-module SVG geometry with a 4-module quiet zone (see `tests/helpers.svg_module_grid`).
- Do not leave a server running after the E2E suite; stop it when finished.
