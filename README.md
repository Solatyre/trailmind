# TrailMind — Calm, 100% Off-Grid Voice Brain-Dump Companion

> **Talk freely while walking, hiking, or spiralling. TrailMind quietly turns messy speech into a calm mind-map, prioritised checklist, conflict-checked calendar, and ready-to-send drafts — completely on-device with zero cloud.**

Built for **HackSheffield 11** targeting **Off The Grid**, **SWICS Most Inclusive Hack**, **Best Use of AI**, and **People's Choice**.

---

## Why TrailMind Wins Each Track

| HackSheffield 11 Track | How TrailMind Delivers |
| --- | --- |
| **Off The Grid** | **100% zero-cloud architecture:** local `faster-whisper` (`tiny.en`, `int8`, `local_files_only=True`) speech-to-text, deterministic local NLP/scheduling, SQLite on disk, offline PWA Service Worker, clickable **Off-Grid Privacy Proof** (`0 external hosts · 0 B sent`), and **device-to-device QR handoff** (`#h=` zlib-compressed offline payload + JSON backup). |
| **SWICS Most Inclusive Hack** | Designed from first principles for **ADHD, dyslexia, and sensory overload**: calm warm dotted-paper UI (`#FAF7F2`), **De-Stress Mode** ("Just this one thing for now") with **1-click "Break into 3 tiny steps"** + **2-minute start timer**, **Dyslexia-friendly spacing toggle**, `prefers-reduced-motion` support, WCAG 2.2 AA contrast, and hands-free **Walk & Talk** OLED screen with spoken confirmations. |
| **Everyday AI / Main Prizes** | Real **on-device acoustic vocal prosody stress detection** (measures WPM, pause density, vocal energy variability from raw 16 kHz PCM alongside lexical cues) to automatically prioritise urgent tasks and offer De-Stress Mode — plus automatic **Overlap & Speech Contradiction Radar** and **Who/When/Why/How gap follow-ups**. |
| **People's Choice** | Hand-crafted SVG trail companion with 6 expressive animated states (`snoozing`, `waving`, `idle`, `listening`, `paused`, `destress`), real-time voice-reactive coral waveform bars, confetti bursts on task completion, and a **Wardrobe** (`Hats`, `Bags`, `Glasses`, `Colors`) unlocked by completing brain dumps. |

---

## The 7 Calm Screens

1. **Onboarding (`1A → 1B`):** Snoozing backpack mascot → waving mascot with starter colour swatches (`Sand`, `Sage`, `Peach`) and `Open My Desk`.
2. **Capture Home:** Clutter-free dotted canvas, clickable `Off-Grid · 0 KB Sent` proof pill, live local Whisper recording with reactive coral audio bars + drifting dashed ghost bubbles, 3 local sample voices, `Write Instead`, and `Walk & Talk`.
3. **Structured Split Workspace (55/45 Desktop + 4-Tab Mobile Dock):**
   - **Interactive Mind-Map:** Draggable pill nodes, curved dashed SVG edges, amber dashed conflict nodes, `Zoom + / − / Pan / + Add Node`, and docked mascot with live follow-up speech bubble (`Reply Aloud` / `Later`).
   - **Checklist, Calendar & Conflicts, Drafts:** Stress-prioritised checklist with `Table / CSV / MD` export, calendar blocks with `.ics` download + one-tap overlap resolution, and editable email/SMS drafts with tone switcher (`mailto:` / `sms:`).
4. **De-Stress Mode (`3E`):** Twilight slate (`#232939`) single-task focus screen with **Break into 3 tiny steps** + **2-minute start timer**.
5. **Wardrobe:** Live mascot preview across `Hats`, `Bags`, `Glasses`, and `Colors` with dump-count unlock progress.
6. **Walk & Talk Mode:** Full-screen OLED black (`#0C0F14`) eyes-free voice loop that reads missing-detail questions aloud through earbuds, listens via local Whisper, confirms aloud, and saves hands-free.
7. **Memory Vault & Send to Phone (QR):** Searchable/filterable vault drawer (`Stressed`, `Tasks`, `Ideas`, delete) and local SVG QR handoff with mascot centre badge, live camera `BarcodeDetector` scan, copyable `#h=` code, and JSON backup import/export.

---

## Quick Start (100% Local)

```powershell
# Windows (creates/uses .venv and starts on http://127.0.0.1:8006/)
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1 -Port 8006
```

Run the full test suite (API, NLP, Static zero-cloud guardrails, Playwright E2E):

```powershell
python -m pytest -q
```

---

## 2-Minute Judge Demo Script (Stage Killer)

1. **Turn Wi-Fi / Airplane Mode OFF live** in front of the judges.
2. Click **`Off-Grid · 0 KB Sent`** in the top bar → show **`0 external hosts · 0 B`**, **`faster-whisper tiny.en (offline)`**, and **Airplane Mode active**.
3. Tap the **coral mic** (or **`Peak District Panic`** sample) → ramble a stressful schedule with a time clash (e.g., *"Call Sarah at 2pm and dentist at 2pm, finish the report Thursday wait no Friday"*). Watch the coral bars react to your voice and ghost bubbles appear live.
4. Show the **Split Workspace**: amber dashed conflict nodes on the mind-map, mascot asking a follow-up question (`Reply Aloud`), one-click `.ics` + `Resolve Overlaps`, and ready-to-send email/SMS drafts.
5. Click **`De-Stress`** → show `"Just this one thing for now"` + **`Break into 3 tiny steps`** + **`2-min start`**, then tick a task for confetti + outfit unlock in **Wardrobe**.
6. Finish with **`Send to Phone`** → show the mascot-centred offline QR code (`Zero Cloud · <500 B`) and **`Walk & Talk`** OLED hands-free mode.
