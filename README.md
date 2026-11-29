# TrailMind — Calm, 100% Off-Grid Voice Brain-Dump Companion

> **Talk freely while walking, commuting, or spiralling. TrailMind quietly turns messy speech into a calm mind-map, prioritised checklist, conflict-checked calendar, and ready-to-send drafts — completely on-device with zero cloud.**

Built for **HackSheffield 11** with a dual primary focus on **Reply Student Tech Clash ("AI on Campus")** and **Off The Grid**, alongside **SWICS Most Inclusive Hack**, **OpenAI Everyday Access**, and **People's Choice**.

---

## Why TrailMind Wins Each Track

| Track | How TrailMind Delivers |
| --- | --- |
| **Reply Student Tech Clash — AI on Campus** | Built for real student life: capture lecture & lab action items on the walk out, structure dissertation sprints (`Thesis Sprint` sample), catch library/supervisor timetable clashes, and generate ready-to-send supervisor/teammate drafts (`mailto:` / `sms:`) — all without campus Wi-Fi or cloud subscriptions. |
| **HackSheffield 11 — Off The Grid** | Built around all **5 Off The Grid pillars**: **Physical** (capture while walking between lectures or trails via **Walk & Talk**), **Wilderness** (works in campus dead zones, trains, and Peak District trailheads), **Disconnect** (turn Wi-Fi off: `0 hosts · 0 B` in **Off-Grid Privacy Proof**), **Privacy** (intimate stress & academic data never leaves your device), and **Local-First** (two-pass local `faster-whisper` `base.en`/`small.en` `int8` CPU with `local_files_only=True`, `api/stt_context.py` + `Teach Me` local dictionary, deterministic Python NLP, SQLite on disk, offline PWA `web/sw.js`, and device-to-device `#h=` QR handoff). |
| **SWICS Most Inclusive Hack** | Designed from first principles for **ADHD, dyslexia, and sensory overload**: calm warm dotted-paper UI (`#FAF7F2`), **De-Stress Mode** (*"Just this one thing for now"*) with **1-click "Break into 3 tiny steps"** + **2-minute start timer**, persisted **Dyslexia-friendly spacing toggle**, `prefers-reduced-motion` support, WCAG 2.2 AA contrast & 320px-safe layout, and hands-free **Walk & Talk** OLED screen with spoken confirmations. |
| **OpenAI Everyday Access** | Accessible voice-first planning with **on-device stress detection** (lexical cues, punctuation, repetition, and optional vocal energy) to automatically prioritise urgent tasks and offer De-Stress Mode — plus automatic **Overlap & Speech Contradiction Radar** and **Who/When/Why/How gap follow-ups**. |
| **People's Choice** | Hand-crafted SVG trail companion with 6 expressive animated states (`snoozing`, `waving`, `idle`, `listening`, `paused`, `destress`), real-time voice-reactive coral waveform bars, confetti bursts on task completion, and a **Wardrobe** (`Outfits`, `Hats`, `Glasses`, `Colors`) unlocked by completing brain dumps. |

---

## The 7 Calm Screens

1. **Onboarding (`1A → 1B`):** Snoozing backpack mascot → waving mascot with starter colour swatches (`Sand`, `Sage`, `Peach`) and `Open My Desk`.
2. **Capture Home:** Clutter-free dotted canvas, clickable `Off-Grid · 0 KB Sent` proof pill, live local Whisper recording with reactive coral audio bars + drifting dashed ghost bubbles, **`Teach Me`** on-device voice dictionary, 3 local sample voices (`Peak District`, `Thesis Sprint`, `Founder Commute`), `Write Instead`, and `Walk & Talk`.
3. **Structured Split Workspace (55/45 Desktop + 4-Tab Mobile Dock):**
   - **Interactive Mind-Map:** Draggable pill nodes, curved dashed SVG edges, amber dashed conflict nodes, `Zoom + / − / Pan / + Add Node`, and docked mascot with live follow-up speech bubble (`Reply Aloud` / `Later`).
   - **Checklist, Calendar & Conflicts, Drafts:** Stress-prioritised checklist with `Table / CSV / MD` export, calendar blocks with `.ics` download + one-tap overlap resolution, and editable email/SMS drafts with tone switcher (`mailto:` / `sms:`).
4. **De-Stress Mode (`3E`):** Twilight slate (`#232939`) single-task focus screen with **Break into 3 tiny steps** + **2-minute start timer**.
5. **Wardrobe:** Live mascot preview across `Outfits`, `Hats`, `Glasses`, and `Colors` with dump-count unlock progress.
6. **Walk & Talk Mode:** Full-screen OLED black (`#0C0F14`) eyes-free voice loop that reads missing-detail questions aloud through earbuds, listens via local Whisper, confirms aloud, and saves hands-free.
7. **Memory Vault & Send to Phone (QR):** Searchable/filterable vault drawer (`Stressed`, `Tasks`, `Ideas`, delete) and local SVG QR handoff with mascot centre badge, live camera `BarcodeDetector` scan, copyable `#h=` code, and JSON backup import/export.

---

## Quick Start (100% Local)

### One-Click Launchers (Windows)
- **Fully Offline (`start-offline.bat` / `start-offline.ps1`):** Runs `run.ps1 -Offline -Open -Port 8006` — skips all `pip`/network checks, starts the local server using the existing `.venv` and cached Whisper models, and opens `http://127.0.0.1:8006/` in your browser.
- **Online Setup + LAN (`start-online.bat` / `start-online.ps1`):** Runs `run.ps1 -FetchModel` (caches `faster-whisper` + `base.en` & `small.en` locally) followed by `run.ps1 -Lan -Open -Port 8006` — binds `0.0.0.0:8006`, prints your LAN URL for phone QR scanning, and opens the hosted URL in your browser.

### Manual PowerShell (`pwsh` 7+ or `powershell.exe` 5.1)

```powershell
# Optional one-time online setup: install STT deps and pre-cache base.en + small.en locally
pwsh ./run.ps1 -FetchModel

# Start fully offline (requires existing .venv) and open the browser
pwsh ./run.ps1 -Offline -Open -Port 8006

# Optional: bind 0.0.0.0 to scan the QR code from a phone on the same local Wi-Fi
pwsh ./run.ps1 -Port 8006 -Lan -Open
```

Run the test suite (API, deterministic NLP, STT context/vocab, static zero-cloud guardrails, Playwright E2E):

```powershell
pytest tests -q
```

---

## 2:45 Stage Demo Script (Wi-Fi Off)

See [`pitch/demo-script.md`](pitch/demo-script.md) for the full timed script, [`pitch/slides.html`](pitch/slides.html) for the self-contained 7-slide deck, and [`pitch/devpost.md`](pitch/devpost.md) for the submission write-up.

1. **Turn Wi-Fi OFF live** in front of the judges.
2. Click **`Off-Grid · 0 KB Sent`** in the top bar → show **`0 external hosts`** and **`faster-whisper` (`base.en` / `small.en`, `offline: true`, `local_files_only=True`)**.
3. Tap the **coral mic** (or **`Thesis Sprint`** / **`Peak District`** sample) → ramble a stressful campus schedule with a time clash and contradiction. Watch the coral bars react and context-aware corrections snap names into place.
4. Show the **Split Workspace**: amber dashed conflict nodes on the mind-map, mascot asking a follow-up question (`Reply Aloud`), one-click `.ics` + `Resolve Overlaps`, and ready-to-send email/SMS drafts.
5. Click **`De-Stress`** → show *"Just this one thing for now"* + **`Break into 3 tiny steps`** + **`2-min start`**, toggle **Dyslexia spacing**, then tick a task for confetti + outfit unlock in **Wardrobe**.
6. Finish with **`Send to Phone`** → show the mascot-centred offline QR code (`#h=` compressed payload) and **`Walk & Talk`** OLED hands-free mode.
