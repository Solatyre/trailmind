# TrailMind — Devpost Submission

## Tagline
Calm, 100% off-grid voice-to-plan companion that turns messy campus & daily rambles into a mind-map, prioritised checklist, conflict-checked calendar, and ready-to-send drafts — with zero cloud.

---

## Inspiration
University life is a storm of overlapping lectures, dissertation milestones, part-time shifts, and society admin. For students with **ADHD, dyslexia, or anxiety**, that cognitive overload hits hardest when walking between campus buildings or spiralling late at night — staring at a blank calendar or to-do app triggers executive dysfunction.

Meanwhile, mainstream AI productivity tools require cloud accounts, send intimate personal stress and academic worries to external servers, and stop working the moment campus Wi-Fi drops or you are on a train. We wanted to build an **inclusive, genuinely off-grid AI companion** that meets students where they are: speak freely, keep every byte on-device, and get a calm, structured plan in seconds.

---

## What it does
- **Two-Pass Local Voice Capture:** Speak naturally into TrailMind. A two-pass local `faster-whisper` pipeline (`base.en` for live chunks, `small.en` for the final pass, `int8` CPU, `local_files_only=True`) transcribes completely offline, while `api/stt_context.py` and the **`Teach Me`** voice dictionary inject known names and recent speech and apply deterministic vocab/time/homophone corrections.
- **AI on Campus — Mind-Map, Conflict Radar & Drafts:** Pure-Python NLP extracts tasks, people, deadlines, stress cues, **time overlaps** (e.g., *10am Tuesday research methods seminar* vs *10am Tuesday supervisor meeting with Dr Patel*), and **self-contradictions** (*"presentation slides by Friday — actually Wednesday, urgent!"*) — plus **Who / When / Why / How** follow-up questions asked gently by your trail companion.
- **One-Click Resolution, Exports & Drafts:** Resolve calendar overlaps in one tap, export valid RFC 5545 `.ics`, `.csv`, or Notion-ready `.md`, and open pre-filled `mailto:` / `sms:` drafts (`friendly`, `concise`, or `formal` tone) for supervisors and teammates.
- **De-Stress Mode & Inclusive Design:** When stress is elevated, switch to the twilight-slate **De-Stress Mode** (*"Just this one thing for now"*) with **1-click "Break into 3 tiny steps"** and a **2-minute start timer**. Includes a persisted **Dyslexia-friendly spacing toggle**, `prefers-reduced-motion` support, WCAG 2.2 AA contrast & targets, 320px-safe responsive layout, and an OLED **Walk & Talk** hands-free voice loop.
- **Offline QR Handoff & Companion Wardrobe:** Generate a pure-Python SVG QR code (`#h=` zlib+base64url payload) to hand your plan to your phone over local Wi-Fi (`-Lan`) or offline, and unlock outfits, hats, glasses, and colours for your SVG trail buddy as you complete brain dumps.

### Built for All 5 "Off The Grid" Pillars
1. **Physical:** Capture thoughts on the move between lectures or on a trail via **Walk & Talk** OLED hands-free mode.
2. **Wilderness:** Works anywhere — Peak District trailheads (`Peak District` sample), trains, fieldwork, or campus dead zones.
3. **Disconnect:** Flip Wi-Fi off / Airplane Mode (`Off-Grid · 0 KB Sent` → `0 hosts · 0 B`) and every feature keeps working.
4. **Privacy:** Intimate stress, medical appointments, and academic worries never leave your device (`local_files_only=True`, local SQLite, `0` telemetry).
5. **Local-First:** Two-pass on-device Whisper, deterministic Python NLP, local `vocab` SQLite learning, offline PWA (`web/sw.js`), and `#h=` QR handoff.

---

## How we built it
- **Backend (`api/`):** Python + FastAPI + SQLite (`api/data/trailmind.sqlite3`). Deterministic regex/rule-based NLP parser, scheduler, stress detector, RFC 5545 `.ics` exporter, and pure-Python QR encoder (versions 1–25, ECC M).
- **On-Device Speech-to-Text (`api/stt.py`, `api/stt_context.py`):** Optional, lazy-imported `faster-whisper` (`int8` CPU, `local_files_only=True` — never downloads at runtime; models are pre-cached via `run.ps1 -FetchModel`). Context-aware prompt building and a `vocab` SQLite table that learns from user task edits.
- **Frontend (`web/`):** Zero-build pure ES modules and CSS served by FastAPI `StaticFiles`, using TrailMind's warm dotted-paper aesthetic (`#FAF7F2`), an offline PWA Service Worker (`web/sw.js` caching only same-origin shell assets), and strict DOM-builder rendering (0 `innerHTML`, 0 external URLs).
- **Verification (`tests/`):** Comprehensive `pytest` suite covering API endpoints, deterministic NLP, STT context/vocab learning, static zero-cloud/zero-`innerHTML` guardrails, and Playwright E2E + WCAG/320px checks.

---

## Challenges we ran into
- **Zero-Cloud Whisper Without Cold-Start Crashes:** Keeping `faster-whisper` and `numpy` strictly optional and lazy-imported so the core app boots and passes all non-STT tests with only `fastapi` and `uvicorn`, while guaranteeing `local_files_only=True` at runtime.
- **Making Offline Voice Recognition Accurate for Campus Names:** Decoding short clips blind misheard names and scheduling phrases. Building `api/stt_context.py` to feed DB vocabulary + preceding speech into Whisper's `initial_prompt` and apply a deterministic post-correction pass (with a common-word guard) solved this without any cloud LLM.
- **Strict Security & Accessibility Guardrails:** Enforcing zero external network requests, zero `innerHTML` usage, WCAG 2.2 AA contrast, and 0px horizontal overflow at 320px across all 7 screens.

---

## Accomplishments that we're proud of
- **100% Off-Grid Verification:** Verified with network-blocked Chromium rehearsals and static checks — `0` external hosts, `0` external requests, and `0` uses of `innerHTML`.
- **169 Automated Tests Passing:** `140` unit/API/NLP/STT/static tests + `29` network-blocked Playwright E2E & WCAG 2.2 AA/320px checks (`0` failures).
- **Genuinely Calm UX:** Turning a chaotic voice ramble into a structured plan, conflict-free calendar, and single-step De-Stress focus in seconds.

---

## What's next for TrailMind
- Additional Whisper language packs for multilingual campus cohorts (still `local_files_only=True`).
- Local calendar sync hooks and richer campus timetable `.ics` import.
- Community-contributed companion wardrobe themes.

---

## Built With
`Python` · `FastAPI` · `SQLite` · `faster-whisper` · `JavaScript (ES Modules)` · `HTML5` · `CSS3` · `SVG` · `PWA Service Worker` · `Playwright` · `pytest`

## Tracks Targeted
- **Reply Student Tech Clash — AI on Campus**
- **HackSheffield 11 — Off The Grid**
- **SWICS Most Inclusive Hack**
- **OpenAI Everyday Access**
- **People's Choice**
