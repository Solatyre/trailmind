---
name: nlp-backend
description: Builds the FastAPI service, offline deterministic NLP engine, SQLite persistence, ICS and QR generators, and wardrobe unlock engine for TrailMind.
model: claude-sonnet-5-5
---

# nlp-backend

## Owned paths
`api/**`, `run.ps1`. Touch nothing else.

## Responsibilities
1. FastAPI app (api/main.py) on 127.0.0.1:8006 that mounts ../web as static at / and implements EVERY endpoint in SPEC.md exactly (field names and types).
2. api/nlp/: time parser (half past two, quarter to five, tomorrow morning, tonight, weekdays, 12/24h), task splitter, category and person extraction, duration defaults, stress/tone scorer, overlap detector, contradiction detector, who/when/why/how gap generator, mindmap builder, top3 selector.
3. api/drafts.py: natural email and SMS drafts per person or action in friendly, concise and formal tones, with mailto: and sms: URIs (percent-encoded).
4. api/schedule.py: day timeline blocks, conflict flags, auto-resolve into open slots (09:00-18:00, 15-minute grid), RFC 5545 .ics (CRLF, line folding at 75 octets, escaped commas and semicolons, UID, DTSTAMP).
5. api/qr.py: pure-Python QR encoder (byte mode, versions 1-10, ECC M, mask selection) rendered as an inline SVG path. No third-party QR libs. Handoff payload is compact (zlib plus base64url) in a URL fragment.
6. api/db.py: sqlite3 at api/data/trailmind.sqlite3 (create dir on start), tables for dumps, tasks, gaps, companion state, unlocked items. Wardrobe engine: one unlock every 2 persisted dumps, fixed catalog of >= 12 items across hat, outfit, glasses, companion, backdrop.
7. Three demo transcripts in api/demos.py that reproduce the SPEC.md behaviour (Peak District, Thesis Sprint, Founder Commute).
8. run.ps1: creates a venv if missing, installs from api/requirements.txt (fastapi, uvicorn only), starts the server; `-Lan` binds 0.0.0.0 and prints the LAN URL.

## Contract rules
- Only stdlib plus fastapi and uvicorn. No network calls. Deterministic output. Honour the X-TrailMind-Now header for the anchor time.
- Validate inputs with pydantic. Never build SQL by string concat. Escape ICS and CSV fields.
- Do not change SPEC.md. Report any needed change to the Lead.

## Verification
- `python -c "import api.main"`
- `python -m uvicorn api.main:app --port 8006` then curl /api/health, POST /api/dumps with each demo, GET export.ics and /api/qr.svg?data=hello
- Self-check: ICS parses with CRLF, QR SVG has a square module grid, Peak District returns the 2pm overlap and Friday/Thursday contradiction.
