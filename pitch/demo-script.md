# TrailMind — Live Stage Demo Script (2:45)

**Targets:** Reply Student Tech Clash (**AI on Campus**) · HackSheffield 11 (**Off The Grid**) · **SWICS Most Inclusive Hack** · **OpenAI Everyday Access** · **People's Choice**

---

## Pre-Flight Checklist (30 seconds before going on stage)
1. Start the local server: `pwsh ./run.ps1 -Port 8006` (ensure `base.en` and `small.en` were cached beforehand with `-FetchModel`).
2. Open `http://127.0.0.1:8006/` in the browser and complete or bypass onboarding so Capture Home is ready.
3. **Turn Wi-Fi OFF** on the laptop (or enable Airplane Mode) in full view of the judges.
4. Keep `pitch/slides.html` open in a second tab as backup / intro visual.

---

## 0:00 – 0:25 · Hook & Off-Grid Proof (25s)
- **Action:** Show the Wi-Fi icon is **OFF**. Click the **`Off-Grid · 0 KB Sent`** pill in the top bar to open **Off-Grid Privacy Proof**.
- **Say:**
  > "Students walk out of lectures or spiral at 2am with 10 deadlines in their head — and every AI planner wants a cloud login, a subscription, and your private thoughts on someone else's server. Look at the top bar: **Wi-Fi is off** (`0 hosts · 0 B`). Across all 5 Off The Grid pillars — **Physical, Wilderness, Disconnect, Privacy, Local-First** — TrailMind runs 100% on-device."
- **Action:** Close the Off-Grid Privacy Proof dialog (note `faster-whisper · live base.en · final small.en (CPU, offline)`).

## 0:25 – 1:05 · AI on Campus: Live Voice Brain Dump (40s)
- **Action:** Tap the **coral mic** (or click **`Thesis Sprint`** sample voice if stage mic is noisy).
  - *If speaking live:*
    > "Research methods seminar at 10am Tuesday. Supervisor meeting with Dr Patel at 10am Tuesday too, I double booked myself. Prepare the presentation slides by Friday — actually Wednesday, urgent — and email Dr Patel about the draft."
- **Say (while live bars & ghost bubbles appear):**
  > "Watch the coral waveform react live. Our two-pass local Whisper engine (`base.en` for live chunks, `small.en` for the final pass, `local_files_only=True`) uses `stt_context.py` and your **Teach Me** local dictionary — so names like *Dr Patel* and campus terms snap into place offline without a cloud LLM."

## 1:05 – 1:45 · Mind-Map, Conflict Radar & Supervisor Drafts (40s)
- **Action:** Land on the **Split Workspace**:
  1. Point to the **Interactive Mind-Map** with amber dashed conflict nodes.
  2. Point to the **Trail Buddy speech bubble** asking one calm follow-up question (e.g., missing *When* or *Who*).
  3. Switch to **Calendar** tab → click **`Resolve Overlaps`** (conflicts drop to `0`) and highlight **Export `.ics`**.
  4. Switch to **Drafts** tab → show the ready-to-send supervisor/teammate email or SMS draft (`friendly` / `concise` / `formal`) with `mailto:` / `sms:`.
- **Say:**
  > "In milliseconds, deterministic local NLP turns that ramble into a mind-map, catches the 10am Tuesday seminar-vs-supervisor clash and the Friday-vs-Wednesday contradiction, and asks just one gentle follow-up. One tap resolves the overlap, exports an `.ics` calendar file, and drafts the email to your supervisor or teammate."

## 1:45 – 2:20 · SWICS Inclusion: De-Stress Mode & Dyslexia Care (35s)
- **Action:**
  1. Click **`De-Stress`** in the top bar (screen shifts to calm twilight slate `#232939`).
  2. Click **`Break into 3 tiny steps`** and start the **2-minute start timer**.
  3. Toggle the **Dyslexia-friendly spacing** button in the top bar.
  4. Tick off a task → show the **confetti burst** and **Wardrobe** outfit unlock.
- **Say:**
  > "For ADHD, dyslexic, and overwhelmed students, a 12-item list causes paralysis. When TrailMind detects stress, **De-Stress Mode** hides everything except *'Just this one thing for now'*, breaks it into three tiny steps, and gives you a 2-minute start timer — alongside persisted dyslexia spacing, full WCAG 2.2 AA support, and an OLED **Walk & Talk** hands-free mode."

## 2:20 – 2:45 · Offline QR Handoff & Close (25s)
- **Action:** Click **`Send to Phone`** to display the pure-Python SVG QR code (`#h=` zlib-compressed offline payload).
- **Say:**
  > "Ready to head to your lecture? Scan this pure-Python offline QR code to hand your entire plan to your phone over local Wi-Fi or `#h=` fragment — zero servers, zero tracking. TrailMind: calm, inclusive AI on campus, 100% off the grid. Thank you!"
