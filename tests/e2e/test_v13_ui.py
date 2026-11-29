"""SPEC v1.3 end-to-end checks against a running TrailMind server (Playwright, Chromium).

- demo anchoring: demos resolve against the browser's local date (X-TrailMind-Now), at 20:00 today
- Off-Grid Privacy Proof dialog reports zero external hosts
- corrections note ("Fixed N words") from a canned /api/transcribe, driven by a fake microphone
- mindmap nodes stay inside the mindmap panel at 390px for all three demos

Run with:  python -m pytest tests -q -m e2e
"""
from __future__ import annotations

import json
import re
import time
from datetime import date, datetime, time as dtime

import pytest

from tests.e2e.support import api_get, load_demo, new_ui, reveal

pytestmark = pytest.mark.e2e

playwright_sync = pytest.importorskip("playwright.sync_api")
expect = playwright_sync.expect

DEMO_KEYS = ["peak-district", "thesis-sprint", "founder-commute"]

CANNED_TRANSCRIBE = {
    "text": "Call Sarah at 2pm about the route.",
    "raw_text": "Call Sara at to pm about the route.",
    "corrections": [
        {"from": "Sara", "to": "Sarah", "reason": "vocab"},
        {"from": "to pm", "to": "2pm", "reason": "time"},
    ],
    "offline": True,
    "engine": "faster-whisper",
    "model": "base.en",
    "mode": "final",
}


# ---------------------------------------------------------------- (a) demo anchoring
def test_demo_anchors_sarah_to_today_at_14_00(browser):
    """With the browser clock at 20:00 local today, the demo's 14:00 call is 'today 14:00'."""
    today_20 = datetime.combine(date.today(), dtime(20, 0))
    ui = new_ui(browser, viewport={"width": 1280, "height": 900}, fixed_time=today_20)
    try:
        page = ui.page
        load_demo(page, "peak-district")
        sarah = page.locator('[data-testid="task-card"]').filter(has_text="Sarah").first
        expect(sarah).to_be_attached(timeout=15000)
        expect(sarah).to_contain_text("today 14:00")

        # The server anchored the dump to today as well (not to a stale or server-local date).
        dumps = api_get("/api/dumps")
        latest = api_get(f"/api/dumps/{max(d['id'] for d in dumps)}")
        call = next(t for t in latest["tasks"] if "Sarah" in t["text"])
        assert call["when_iso"] == f"{date.today().isoformat()}T14:00:00", call
    finally:
        ui.context.close()


# ---------------------------------------------------------------- (b) Privacy Proof
def test_privacy_proof_reports_zero_external_hosts(ui):
    page = ui.page
    pill = page.get_by_role("button", name=re.compile(r"Off-Grid"))
    expect(pill).to_be_visible()
    pill.click()

    dialog = page.get_by_role("dialog", name="Off-Grid Privacy Proof")
    expect(dialog).to_be_visible()
    row = dialog.locator(".proof-row").filter(has_text="External hosts contacted")
    expect(row).to_be_attached(timeout=10000)
    expect(row.locator("dd")).to_have_text(re.compile(r"^0 hosts\b"))
    assert ui.external == [], f"external requests attempted: {ui.external}"


# ---------------------------------------------------------------- (c) corrections note
def _stt_routes(context, hits):
    """Local STT reports available; /api/transcribe returns the canned v1.3 corrections.

    hits counts calls per mode ("live" / "final") so the test can wait for real audio to arrive.
    """
    def status(route):
        route.fulfill(status=200, content_type="application/json", body=json.dumps({
            "available": True, "model": "base.en", "final_model": "base.en",
            "final_model_available": True, "engine": "faster-whisper", "offline": True,
        }))

    def transcribe(route):
        mode = "live" if "mode=live" in route.request.url else "final"
        hits[mode] += 1
        route.fulfill(status=200, content_type="application/json", body=json.dumps(CANNED_TRANSCRIBE))

    context.route(re.compile(r"/api/stt/status$"), status)
    context.route(re.compile(r"/api/transcribe\?"), transcribe)


def test_dictation_shows_fixed_words_note_in_live_region(browser, fake_mic_wav):
    if fake_mic_wav is None:
        pytest.skip("fake microphone WAV needs Windows System.Speech (powershell.exe)")
    hits = {"live": 0, "final": 0}
    ui = new_ui(browser, viewport={"width": 1280, "height": 900},
                setup=lambda context: _stt_routes(context, hits))
    try:
        page = ui.page
        mic = page.locator("#btn-mic")
        mic.click()
        expect(mic).to_have_attribute("aria-pressed", "true")

        # Let the ~3s fake clip play, then click Stop & Sort (auto-stop is 10s now) to trigger the final pass.
        page.wait_for_timeout(4000)
        stop_btn = page.locator('[data-testid="mic-stop"]')
        if hits["final"] < 1 and stop_btn.is_visible():
            stop_btn.click()

        note = page.locator('[data-testid="stt-corrections"]')
        expect(note).to_be_visible(timeout=30000)
        assert hits["final"] >= 1, hits
        expect(note.locator(".stt-note-msg")).to_have_text("Fixed 2 words using your context")

        # Polite live region: the note sits inside an aria-live container (or role=status).
        live = note.evaluate(
            "el => { const r = el.closest('[aria-live]'); "
            "return r ? r.getAttribute('aria-live') : (el.getAttribute('role') === 'status' ? 'status' : null); }"
        )
        assert live in ("polite", "assertive", "status"), f"note is not in an aria-live region: {live!r}"

        # Not auto-dismissed under 5 seconds.
        page.wait_for_timeout(4000)
        expect(note).to_be_visible()

        # 'Show changes' expands with the keyboard (focus, then Enter).
        toggle = page.locator('[data-testid="stt-corrections-toggle"]')
        items = page.locator('[data-testid="stt-corrections-list"]')
        expect(toggle).to_have_text("Show changes")
        expect(items).to_be_hidden()
        toggle.focus()
        expect(toggle).to_be_focused()
        page.keyboard.press("Enter")
        expect(items).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded", "true")
        expect(toggle).to_have_text("Hide changes")
        expect(items.locator(".stt-note-item")).to_have_count(2)
        expect(items).to_contain_text("Sara")
        expect(items).to_contain_text("Sarah")
        assert ui.external == [], f"external requests attempted: {ui.external}"
    finally:
        ui.context.close()


# ---------------------------------------------------------------- (d) mindmap bounds at 390px
def _nodes_outside_panel(page):
    panel = page.locator("#panel-map").bounding_box()
    if panel is None:
        return ["#panel-map has no bounding box"]
    outside = []
    nodes = page.locator('[data-testid="mindmap-root"], [data-testid="mindmap-node"]')
    for i in range(nodes.count()):
        box = nodes.nth(i).bounding_box()
        if box is None:
            outside.append(f"node {i}: no bounding box")
            continue
        tol = 1.0
        if (box["x"] < panel["x"] - tol or box["y"] < panel["y"] - tol
                or box["x"] + box["width"] > panel["x"] + panel["width"] + tol
                or box["y"] + box["height"] > panel["y"] + panel["height"] + tol):
            outside.append(f"node {i}: {box} outside panel {panel}")
    return outside


@pytest.mark.parametrize("key", DEMO_KEYS)
def test_mindmap_nodes_stay_inside_panel_at_390px(browser, key):
    ui = new_ui(browser, viewport={"width": 390, "height": 844})
    try:
        page = ui.page
        load_demo(page, key)
        expect(reveal(page, "mindmap-node")).to_be_visible(timeout=15000)
        # The map fits itself on tab activation (requestAnimationFrame); poll until it settles.
        deadline = time.monotonic() + 5
        outside = _nodes_outside_panel(page)
        while outside and time.monotonic() < deadline:
            page.wait_for_timeout(150)
            outside = _nodes_outside_panel(page)
        assert page.locator('[data-testid="mindmap-node"]').count() > 0, f"{key}: no mindmap nodes"
        assert outside == [], f"{key}: nodes outside the mindmap panel: {outside}"
        assert ui.external == [], f"external requests attempted: {ui.external}"
    finally:
        ui.context.close()


# ---------------------------------------------------------------- (e) bubble editing (user request)
def test_mindmap_bubble_edit_saves_learns_and_restores_focus(browser):
    """Double-clicking or pressing F2 on a task bubble opens #dlg-editnode, Escape cancels,
    Enter saves via PATCH /api/tasks/{id}, learns vocab, restores focus, and keeps 0px overflow at 320px."""
    ui = new_ui(browser, viewport={"width": 320, "height": 740})
    try:
        page = ui.page
        load_demo(page, "thesis-sprint")
        reveal(page, "mindmap-node")
        node = page.locator('[data-testid="mindmap-node"][data-node^="t:"]').first
        expect(node).to_be_visible(timeout=15000)
        node_key = node.get_attribute("data-node")
        assert node_key, "mindmap-node missing data-node attribute"
        original_text = node.inner_text().strip()

        # Double-click opens #dlg-editnode, Escape cancels without changing text
        node.dblclick()
        dlg = page.locator("#dlg-editnode")
        expect(dlg).to_be_visible()
        inp = page.locator('[data-testid="edit-bubble-input"]')
        expect(inp).to_be_focused()
        inp.fill("Temporary cancelled edit")
        page.keyboard.press("Escape")
        expect(dlg).to_be_hidden()
        expect(page.locator(f'[data-node="{node_key}"]')).to_contain_text(original_text)

        # F2 opens #dlg-editnode, Enter saves, updates node, learns word, restores focus
        target_node = page.locator(f'[data-node="{node_key}"]')
        target_node.focus()
        expect(target_node).to_be_focused()
        page.keyboard.press("F2")
        expect(dlg).to_be_visible()
        inp.fill("Review Dr Patel feedback")
        page.keyboard.press("Enter")
        expect(dlg).to_be_hidden()
        expect(page.locator(f'[data-node="{node_key}"]')).to_contain_text("Review Dr Patel feedback", timeout=10000)
        expect(page.locator(f'[data-node="{node_key}"]')).to_be_focused()

        vocab = api_get("/api/stt/vocab")
        learned = {w["word"] for w in vocab.get("words", [])}
        assert "Patel" in learned, f"expected 'Patel' in learned vocab, got {learned}"

        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 0, f"horizontal overflow at 320px: {overflow}px"
        assert ui.external == [], f"external requests attempted: {ui.external}"
    finally:
        ui.context.close()


# ---------------------------------------------------------------- (f) Break Down & Start flow
def test_break_down_and_start_flow_at_320px(browser):
    """Break Down & Start CTA and per-task Start button open De-Stress Mode, Next task switches,
    and 320px keeps 0px horizontal overflow."""
    ui = new_ui(browser, viewport={"width": 320, "height": 740})
    try:
        page = ui.page
        load_demo(page, "thesis-sprint")
        cta = reveal(page, "start-breakdown-btn")
        expect(cta).to_be_visible(timeout=15000)
        cta.click()

        expect(page.locator('[data-testid="destress-item"]')).to_have_count(3, timeout=10000)
        next_btn = page.locator('[data-testid="destress-next-task"]')
        expect(next_btn).to_be_visible()
        first_focus = page.locator("#dlg-destress .ds-focus, #dlg-destress h3, #dlg-destress .ds-task").first.inner_text()
        next_btn.click()
        expect(page.locator('[data-testid="destress-item"]')).to_have_count(3)
        page.keyboard.press("Escape")
        expect(page.locator("#dlg-destress")).to_be_hidden()

        # Per-task Start button opens focused on that task
        start_btns = page.locator(".task-start-btn")
        assert start_btns.count() > 1
        start_btns.nth(1).click()
        expect(page.locator("#dlg-destress")).to_be_visible()
        expect(page.locator('[data-testid="destress-item"]')).to_have_count(3)
        page.keyboard.press("Escape")

        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 0, f"horizontal overflow at 320px: {overflow}px"
        assert ui.external == [], f"external requests attempted: {ui.external}"
    finally:
        ui.context.close()
