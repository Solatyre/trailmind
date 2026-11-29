"""End-to-end checks against a running TrailMind server (Playwright, Chromium).

Selectors are the data-testid contract from SPEC v1.2 (7-screen redesign). Tabs are
tab-map, tab-tasks, tab-calendar, tab-drafts; `reveal()` finds whichever tab hosts a testid.
Run with:
    python -m pytest tests -q -m e2e
"""
from __future__ import annotations

import pathlib

import pytest

from tests.e2e.support import DEMO_KEYS, api_get, go_home, load_demo, new_ui, reveal

pytestmark = pytest.mark.e2e

playwright_sync = pytest.importorskip("playwright.sync_api")
expect = playwright_sync.expect

AXE_PATH = pathlib.Path(__file__).resolve().parents[1] / "vendor" / "axe.min.js"
TABS = '[data-testid^="tab-"]'
TAB_TESTIDS = {"tab-map", "tab-tasks", "tab-calendar", "tab-drafts"}


def _cards(page):
    return page.locator('[data-testid="task-card"]')


def _check(page):
    """The first task checkbox, revealed in whichever tab hosts it."""
    return reveal(page, "task-check")


# ---------------------------------------------------------------- demos populate views
@pytest.mark.parametrize(
    "key, min_cards",
    [("peak-district", 3), ("thesis-sprint", 6), ("founder-commute", 3)],
)
def test_demo_populates_cards_mindmap_and_radar(ui, key, min_cards):
    load_demo(ui.page, key)
    expect(_cards(ui.page).nth(min_cards - 1)).to_be_attached(timeout=15000)
    expect(reveal(ui.page, "mindmap-node")).to_be_visible()
    expect(reveal(ui.page, "radar-item")).to_be_visible()


def test_all_demo_keys_have_buttons(ui):
    for key in DEMO_KEYS:
        expect(ui.page.locator(f'[data-testid="demo-{key}"]')).to_be_visible()


# ---------------------------------------------------------------- task interactions
def test_ticking_checkbox_marks_done_and_shows_confetti(ui):
    page = ui.page
    load_demo(page, "peak-district")
    checkbox = _check(page)
    checkbox.check()
    expect(checkbox).to_be_checked()
    expect(page.locator('[data-testid="confetti"], .confetti').first).to_be_attached(timeout=3000)


def test_destress_mode_shows_exactly_three_items(ui):
    page = ui.page
    load_demo(page, "peak-district")
    page.locator('[data-testid="destress-toggle"]').click()
    expect(page.locator('[data-testid="destress-item"]')).to_have_count(3)


def test_resolve_overlaps_removes_amber_conflicts(ui):
    page = ui.page
    load_demo(page, "peak-district")
    expect(reveal(page, "timeline-conflict")).to_be_visible()
    reveal(page, "resolve-overlaps").click()
    expect(page.locator('[data-testid="timeline-conflict"]')).to_have_count(0)


@pytest.mark.parametrize(
    "testid, suffix",
    [("export-csv", ".csv"), ("export-md", ".md"), ("export-ics", ".ics")],
)
def test_export_downloads(ui, testid, suffix):
    page = ui.page
    load_demo(page, "peak-district")
    link = reveal(page, testid)
    with page.expect_download() as info:
        link.click()
    assert info.value.suggested_filename.lower().endswith(suffix), info.value.suggested_filename


def test_qr_modal_renders_svg(ui):
    page = ui.page
    load_demo(page, "peak-district")
    page.locator('[data-testid="qr-open"]').click()
    svg = page.locator('[data-testid="qr-svg"] svg, svg[data-testid="qr-svg"]').first
    expect(svg).to_be_visible()
    page.keyboard.press("Escape")


def test_unlock_toast_appears_on_even_dump_count(ui):
    page = ui.page
    companion = api_get("/api/companion")
    if len(companion["unlocked"]) == len(companion["catalog"]):
        pytest.skip("every catalog item is already unlocked in this database, so no unlock can happen")
    for key in DEMO_KEYS * 2:
        go_home(page)  # demo chips live on home; after a demo the page is on the workspace
        before = api_get("/api/companion")["dumps"]
        load_demo(page, key)
        after = api_get("/api/companion")["dumps"]
        assert after == before + 1, "each demo load should persist exactly one dump"
        if after % 2 == 0:
            expect(page.locator('[data-testid="unlock-toast"]').first).to_be_attached(timeout=5000)
            return
    pytest.fail("dump count never reached an even number")


def test_dyslexia_toggle_persists_across_reload(ui):
    page = ui.page
    toggle = page.locator('[data-testid="dyslexia-toggle"]')

    def state():
        return toggle.get_attribute("aria-pressed") or toggle.get_attribute("aria-checked")

    toggle.click()
    on = state()
    assert on in ("true", "false")
    page.reload()
    page.wait_for_load_state("networkidle")
    assert state() == on
    assert page.evaluate("localStorage.length") > 0, "dyslexia spacing must be stored in localStorage"


def test_hands_free_toggle_present(ui):
    expect(ui.page.locator('[data-testid="hands-free-toggle"]')).to_be_attached()


# The workspace tab bar is only shown at narrow widths (desktop shows every panel), so tab
# navigation is exercised in a phone-width context.
PHONE = {"width": 390, "height": 844}


def test_four_tabs_are_reachable(browser):
    handle = new_ui(browser, viewport=PHONE)
    page = handle.page
    try:
        load_demo(page, "peak-district")
        tabs = page.locator(TABS)
        testids = {tabs.nth(i).get_attribute("data-testid") for i in range(tabs.count())}
        assert testids == TAB_TESTIDS, f"workspace tabs must be exactly {sorted(TAB_TESTIDS)}, got {sorted(testids)}"
        for i in range(tabs.count()):
            tabs.nth(i).click()
            expect(tabs.nth(i)).to_have_attribute("aria-selected", "true")
    finally:
        handle.context.close()


# ---------------------------------------------------------------- offline
def test_zero_external_requests_across_views_and_modals(browser):
    handle = new_ui(browser, viewport=PHONE)
    page = handle.page
    try:
        load_demo(page, "thesis-sprint")
        for i in range(page.locator(TABS).count()):
            page.locator(TABS).nth(i).click()
        for testid in ("qr-open", "wardrobe-open"):
            page.locator(f'[data-testid="{testid}"]').click()
            page.keyboard.press("Escape")
        assert handle.external == [], f"external requests attempted: {handle.external}"
    finally:
        handle.context.close()


# ---------------------------------------------------------------- layout at 320px
def test_no_horizontal_overflow_at_320px(browser):
    handle = new_ui(browser, viewport={"width": 320, "height": 640})
    page = handle.page
    try:
        load_demo(page, "peak-district")

        def overflow():
            return page.evaluate("document.documentElement.scrollWidth")

        for i in range(page.locator(TABS).count()):
            page.locator(TABS).nth(i).click()
            assert overflow() <= 320, f"view {i} overflows: scrollWidth={overflow()}"
        for testid in ("qr-open", "wardrobe-open"):
            page.locator(f'[data-testid="{testid}"]').click()
            assert overflow() <= 320, f"{testid} modal overflows: scrollWidth={overflow()}"
            page.keyboard.press("Escape")
    finally:
        handle.context.close()


# ---------------------------------------------------------------- reduced motion
def test_reduced_motion_disables_confetti_and_infinite_animation(browser):
    handle = new_ui(browser, viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    page = handle.page
    try:
        load_demo(page, "peak-district")
        infinite = page.evaluate(
            """() => [...document.querySelectorAll('*')].filter(el => {
                const s = getComputedStyle(el);
                return s.animationName !== 'none' && s.animationIterationCount === 'infinite'
                    && parseFloat(s.animationDuration) > 0;
            }).map(el => el.className || el.tagName)"""
        )
        assert infinite == [], f"infinite animations under reduced motion: {infinite}"
        _check(page).check()
        page.wait_for_timeout(800)
        expect(page.locator('[data-testid="confetti"], .confetti')).to_have_count(0)
    finally:
        handle.context.close()


# ---------------------------------------------------------------- accessibility (Playwright checks)
def test_interactive_controls_have_accessible_names(ui):
    load_demo(ui.page, "peak-district")
    unnamed = ui.page.evaluate(
        """() => {
            const out = [];
            document.querySelectorAll(
              'button, a[href], input, select, textarea, [role=button], [role=tab], [role=checkbox], [role=switch]'
            ).forEach(el => {
                const cs = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                if (cs.display === 'none' || cs.visibility === 'hidden' || r.width === 0 || r.height === 0) return;
                if (el.tagName === 'INPUT' && el.type === 'hidden') return;
                const name = (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')
                              || el.getAttribute('title') || el.textContent || '').trim();
                const labelled = el.labels && el.labels.length > 0;
                if (!name && !labelled) out.push(el.outerHTML.slice(0, 120));
            });
            return out;
        }"""
    )
    assert unnamed == [], f"controls without accessible names: {unnamed}"


def test_visible_controls_are_at_least_24px(ui):
    load_demo(ui.page, "peak-district")
    small = ui.page.evaluate(
        """() => {
            const out = [];
            document.querySelectorAll(
              'button, a[href], input, select, textarea, [role=button], [role=tab], [role=checkbox], [role=switch]'
            ).forEach(el => {
                const cs = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                if (cs.display === 'none' || cs.visibility === 'hidden' || r.width === 0 || r.height === 0) return;
                if (el.disabled) return;
                if (el.tagName === 'INPUT' && el.type === 'hidden') return;
                if (r.width < 24 || r.height < 24) out.push(`${el.tagName} ${Math.round(r.width)}x${Math.round(r.height)} ${(el.textContent || '').trim().slice(0, 40)}`);
            });
            return out;
        }"""
    )
    assert small == [], f"targets smaller than 24px: {small}"


def test_keyboard_focus_is_visible(ui):
    page = ui.page
    load_demo(page, "peak-district")
    page.locator("body").click(position={"x": 1, "y": 1})
    seen = set()
    missing = []
    for _ in range(20):
        page.keyboard.press("Tab")
        info = page.evaluate(
            """() => {
                const el = document.activeElement;
                if (!el || el === document.body) return null;
                const s = getComputedStyle(el);
                const outlined = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0;
                const shadowed = s.boxShadow !== 'none';
                return { label: el.tagName + ':' + (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 30),
                         visible: outlined || shadowed };
            }"""
        )
        if info is None:
            continue
        seen.add(info["label"])
        if not info["visible"]:
            missing.append(info["label"])
    assert len(seen) >= 5, f"keyboard focus reached too few controls: {seen}"
    assert missing == [], f"focused controls without a visible focus indicator: {missing}"


def test_text_contrast_is_at_least_4_5_to_1(ui):
    load_demo(ui.page, "peak-district")
    failures = ui.page.evaluate(
        """() => {
            const parse = c => { const m = c.match(/[\\d.]+/g); return m ? m.slice(0, 3).map(Number) : [255, 255, 255]; };
            const lum = ([r, g, b]) => {
                const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
                return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
            };
            const bgOf = el => {
                for (let e = el; e; e = e.parentElement) {
                    const c = getComputedStyle(e).backgroundColor;
                    const m = c.match(/[\\d.]+/g);
                    if (m && (m.length < 4 || Number(m[3]) > 0.5)) return parse(c);
                }
                return [255, 255, 255];
            };
            const out = [];
            const els = [...document.querySelectorAll('body *')].slice(0, 2000);
            for (const el of els) {
                const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
                if (!hasText) continue;
                const cs = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                if (cs.visibility === 'hidden' || cs.display === 'none' || r.width === 0 || Number(cs.opacity) < 1) continue;
                if (el.disabled) continue;
                const L1 = lum(parse(cs.color)), L2 = lum(bgOf(el));
                const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
                if (ratio < 4.5) out.push(`${ratio.toFixed(2)} ${el.textContent.trim().slice(0, 40)}`);
            }
            return out.slice(0, 25);
        }"""
    )
    assert failures == [], f"low-contrast text: {failures}"


def test_live_regions_exist_for_toasts_and_radar(ui):
    load_demo(ui.page, "peak-district")
    assert ui.page.locator("[aria-live]").count() >= 2


def test_axe_core_serious_and_critical(ui):
    if not AXE_PATH.exists():
        pytest.skip("axe-core is not vendored at tests/vendor/axe.min.js; Playwright checks cover WCAG instead")
    load_demo(ui.page, "peak-district")
    ui.page.add_script_tag(path=str(AXE_PATH))
    violations = ui.page.evaluate(
        "async () => (await axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag22aa']})).violations"
    )
    bad = [(v["id"], v["impact"], v["help"]) for v in violations if v["impact"] in ("serious", "critical")]
    assert bad == [], f"axe serious/critical violations: {bad}"
