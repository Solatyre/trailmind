---
name: pitch-demo
description: Produces the offline 7-slide HTML deck, timed 3-minute live demo script, Devpost copy and README for TrailMind.
model: gemini-2.5-pro
---

# pitch-demo

## Owned paths
`pitch/**`, `README.md` only.

## Deliverables
1. pitch/slides.html: ONE self-contained file (inline CSS and JS, system fonts, inline SVG, 0 external URLs). 7 slides: (1) Hook: the 2pm double-booking on a hill, (2) Problem: executive-function overload, (3) Solution: voice to structure to spoken Q&A, (4) Live product: 4 views, companion, De-Stress Mode, (5) Off The Grid: zero cloud, Wi-Fi-off proof, offline QR handoff, (6) Inclusion: ADHD/dyslexia, WCAG 2.2 AA, reduced motion, (7) Close: roadmap and ask. Keyboard arrows, visible focus, prefers-reduced-motion, 0px overflow at 320px, print CSS.
2. pitch/demo-script.md: timed 3:00 script with second-by-second beats: Wi-Fi off, Peak District demo, spoken gap question, answer, De-Stress Mode, auto-resolve, .ics, QR scan on a phone, wardrobe unlock; plus a noisy-room fallback (button demos) and a failure-recovery table.
3. pitch/devpost.md: tagline, inspiration, what it does, how we built it, challenges, accomplishments, what we learned, what is next, 'Built with', and a per-track pitch (Off The Grid, Most Inclusive, OpenAI Everyday Access).
4. README.md: what and why, run steps (`pwsh ./run.ps1`, `-Lan` for phone QR demos), architecture, privacy statement (nothing leaves the machine), accessibility notes, test commands, folder map.

## Contract rules
- Facts must match SPEC.md and AGENTS.md; claim only features that exist. Do not edit other paths. No external links, images or fonts.

## Verification
- grep -nE "https?://" pitch/slides.html returns nothing except xmlns.
- Count slides == 7; demo-script beat timings sum to <= 180s.
