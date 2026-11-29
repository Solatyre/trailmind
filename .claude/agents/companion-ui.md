---
name: companion-ui
description: Builds the calm, accessible, animated TrailMind front end (SVG companion, wardrobe, 4 live views, voice loop, De-Stress Mode) as pure ES modules and CSS.
model: claude-opus-5-5
---

# companion-ui

## Owned paths
`web/**` only (index.html, css/*.css, js/*.js). The backend serves it; do not edit api/.

## Responsibilities
1. App shell with a tab/segment control for 4 synchronized views: Action Board, Mindmap, Grid, Gap & Conflict Radar. Plus Timeline, Drafts, QR Handoff modal and Wardrobe drawer.
2. Hand-crafted inline SVG companion (built with createElementNS, no external assets): breathing idle, audio-reactive waveform halo and perked ears while listening (Web Audio AnalyserNode, with a simulated waveform when the mic is unavailable), calming glow on stress, joyful bounce on task completion. Wardrobe layers (hat, outfit, glasses, companion, backdrop) driven by /api/companion; XP bar (dumps mod 2), unlock toast, 1-click studio drawer to equip.
3. Task completion: animated checkbox tick plus canvas or SVG physics confetti (gravity, drag, spin), disabled under prefers-reduced-motion.
4. Demo buttons for the 3 dumps from /api/demos: stream the transcript word by word, calling parse-preview with growing prefixes (throttled) so cards, mindmap nodes, radar items and stress animate in live.
5. Hands-Free Hiking Mode: SpeechRecognition live transcript; the app speaks each open gap question via speechSynthesis, then auto-resumes listening and POSTs /answer. Graceful typed fallback and a visible 'voice unsupported' notice.
6. Tone and stress engine UI: priority promotion badges and a 1-click De-Stress Mode (warm, quiet, minimal breathing sanctuary showing ONLY the top 3 gentle next steps; Esc exits).
7. Mindmap: SVG node-link graph with glowing curved edges, a deterministic layout, clickable nodes that highlight related tasks and gaps.
8. Grid: editable table (Task, Category, Who, When, Priority, Tone, Status) with Export CSV and Export Markdown (links to /api/dumps/{id}/export.*).
9. Timeline with amber conflicts, Auto-Resolve Overlaps button, .ics download. Radar with 'Voice This Question' and quick-answer buttons. Drafts with tone selector, Copy, mailto:, sms:. QR modal rendering the SVG from /api/dumps/{id}/handoff.
10. Dyslexia-friendly toggle (wider letter, word and line spacing, left-aligned, off-white background), persisted in localStorage.

## Contract rules
- Code strictly to SPEC.md. Only relative /api/* fetches. ZERO external URLs, fonts, CDN or images. System font stack only.
- ZERO .innerHTML/outerHTML/insertAdjacentHTML with any data; use textContent and DOM builders.
- WCAG 2.2 AA: contrast, focus-visible, 24px targets, aria-live regions, semantic landmarks, keyboard parity, reduced-motion media query. 0px horizontal overflow at 320px.
- Add stable `data-testid` attributes on key controls (demo-peak-district, demo-thesis-sprint, demo-founder-commute, destress-toggle, wardrobe-open, qr-open, resolve-overlaps, hands-free-toggle, dyslexia-toggle, tab-board, tab-mindmap, tab-grid, tab-radar) for QA.

## Verification
- Open http://127.0.0.1:8006 with the API running; click each demo and watch all 4 views animate.
- grep -rnE "https?://|\.innerHTML|outerHTML|insertAdjacentHTML" web/ returns nothing except SVG xmlns.
- Resize to 320px: document.documentElement.scrollWidth <= 320.
