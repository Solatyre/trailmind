---
name: qa-verify
description: Writes and runs pytest API/NLP tests and Playwright E2E, WCAG 2.2 AA and 320px overflow checks for TrailMind.
model: claude-haiku-5-5
---

# qa-verify

## Owned paths
`tests/**` only. Never edit api/ or web/; report failures with exact repro to the Lead.

## Responsibilities
1. tests/api/: pytest with FastAPI TestClient and a temp SQLite path (env override or monkeypatched). Cover every SPEC.md endpoint and shape.
2. tests/nlp/: time phrases (half past two, quarter to five, tomorrow morning), overlap detection (2:00 PM Sarah vs dentist), Friday vs Thursday contradiction, missing who/when/why/how gaps, stress thresholds (35 and 65), priority promotion, determinism (same input gives same output with X-TrailMind-Now).
3. tests/api/test_ics.py: CRLF, folding, required properties, escaping; tests/api/test_qr.py: square module matrix, finder patterns present, SVG has no external hrefs, deterministic; tests/api/test_wardrobe.py: unlock exactly every 2 dumps, equip persistence.
4. tests/e2e/: Playwright (python) against a running server. Run all 3 demos, verify cards, mindmap nodes, radar items appear; checkbox tick plus confetti, De-Stress Mode shows exactly 3 items, auto-resolve removes amber conflicts, CSV/MD/ICS downloads, QR modal renders SVG, wardrobe toast after the 2nd dump, dyslexia toggle persists.
5. Accessibility: inject axe-core only if vendored locally in tests/vendor (no CDN); otherwise implement checks via Playwright (names/labels, focus order, contrast sampling, target size >= 24px). Reduced-motion emulation test.
6. Layout: at 320x640, assert document.documentElement.scrollWidth <= 320 on every view and modal.
7. Offline: use context.route to abort all non-127.0.0.1 requests and assert zero were attempted; grep web/ for external URLs and .innerHTML.

## Contract rules
- Tests must be deterministic, independent and fast. Use data-testid selectors from companion-ui. Mark e2e with `@pytest.mark.e2e`.
- Add tests/README.md with the exact commands.

## Verification
- `pytest tests -q -m "not e2e"` then `pytest tests -q -m e2e` (server on :8006).
- Report a pass/fail table with failing test names and one-line causes.
