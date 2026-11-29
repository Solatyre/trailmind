# TrailMind Swarm Rules

## Product
Zero-cloud, local-first voice brain-dump and executive-function companion for ADHD/dyslexic users, hikers, students and founders. HackSheffield 11: Off The Grid, Most Inclusive Hack, OpenAI Everyday Access.

## Ownership (disjoint, never edit outside your paths)
- lead: AGENTS.md, SPEC.md, TASKS.md
- nlp-backend: api/**, run.ps1
- companion-ui: web/**
- qa-verify: tests/**
- pitch-demo: pitch/**, README.md

## Non-negotiables
1. Zero cloud: no CDN, font, image, analytics or QR API requests. Grep for http:// and https:// in web/ and pitch/ (only 127.0.0.1/localhost and xmlns/spec URIs allowed).
2. No npm build step. web/ is pure ES modules and CSS served by FastAPI StaticFiles.
3. No .innerHTML, outerHTML or insertAdjacentHTML with untrusted text. Use textContent, createElementNS and DOM builders.
4. WCAG 2.2 AA: 4.5:1 contrast, visible focus, 24px minimum targets, labels, aria-live for toasts and radar, keyboard reachable everything.
5. prefers-reduced-motion disables bounce, confetti and breathing. Dyslexia spacing toggle persisted in localStorage. 0px horizontal overflow at 320px.
6. NLP (parsing, gaps, stress, scheduling) is deterministic and offline (regex and rules, no models, no network); same input gives same output. The single exception is optional on-device speech-to-text (faster-whisper) per SPEC v1.2: local files only, never downloads at runtime.
7. Server: FastAPI on 127.0.0.1:8006; run.ps1 -Lan binds 0.0.0.0 and prints the LAN URL. SQLite at api/data/trailmind.sqlite3.
8. SPEC.md is the contract. If you need a change, report it to the Lead; do not drift.

## Workflow
- Run only your verification commands, report files changed, commands run and results, and any contract concerns.
- Do not background long processes without killing them. Do not poll logs.
