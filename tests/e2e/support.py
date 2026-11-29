"""Helpers for the e2e suite (fixtures live in conftest.py).

Every e2e test is skipped (not failed) when:
  - the `playwright` Python package is not installed, or
  - nothing is listening on the TrailMind server address (default 127.0.0.1:8006).

Network guard: every browser context routes all requests. Anything that is not the local
TrailMind origin is aborted and recorded in `ui.external`; tests assert that list is empty.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Any


BASE_URL = os.environ.get("TRAILMIND_URL", "http://127.0.0.1:8006")
ALLOWED_PREFIXES = (BASE_URL, BASE_URL.replace("127.0.0.1", "localhost"))
_HOST, _PORT = "127.0.0.1", 8006

DEMO_KEYS = ["peak-district", "thesis-sprint", "founder-commute"]


@dataclass
class UI:
    page: Any
    context: Any
    external: list = field(default_factory=list)


def new_ui(browser, **context_kwargs) -> UI:
    context = browser.new_context(**context_kwargs)
    external: list[str] = []

    def guard(route):
        url = route.request.url
        if url.startswith(ALLOWED_PREFIXES):
            route.continue_()
        else:
            external.append(url)
            route.abort()

    context.route("**/*", guard)
    page = context.new_page()
    page.goto(BASE_URL + "/")
    page.wait_for_load_state("networkidle")
    return UI(page=page, context=context, external=external)


def api_get(path: str):
    """GET against the running server, bypassing any system proxy."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(BASE_URL + path, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def server_up(attempts: int = 3, pause: float = 0.7) -> bool:
    """Probe GET /api/health (no proxy), retrying so a slow start does not skip the suite."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for i in range(attempts):
        try:
            with opener.open(BASE_URL + "/api/health", timeout=1) as resp:
                if resp.status == 200:
                    return True
        except OSError:
            pass
        if i < attempts - 1:
            time.sleep(pause)
    return False


def load_demo(page, key: str) -> None:
    """Click a demo and wait for the SPEC v1.1 readiness signal (body[data-stream=saved]).

    Never use time.sleep while a page is live: the sync Playwright API only dispatches
    context.route handlers (the offline guard) while Python is inside a Playwright call, so
    sleeping would stall every routed request. Poll with page.wait_for_timeout instead.
    """
    from playwright.sync_api import expect

    before = len(api_get("/api/dumps"))
    page.locator(f'[data-testid="demo-{key}"]').click()
    # Wait for the server to persist the new dump so a stale "saved" from the previous demo is not matched.
    deadline = time.monotonic() + 30
    while len(api_get("/api/dumps")) <= before:
        if time.monotonic() > deadline:
            raise AssertionError(f"demo {key} was never persisted")
        page.wait_for_timeout(200)
    expect(page.locator("body[data-stream='saved']")).to_be_attached(timeout=30000)
    expect(page.locator('[data-testid="task-card"]').first).to_be_attached(timeout=30000)


def reveal(page, testid: str):
    """Return a locator for testid, activating whichever tab hosts it if it is not visible yet."""
    target = page.locator(f'[data-testid="{testid}"]')
    if target.count() and target.first.is_visible():
        return target.first
    tabs = page.locator('[data-testid^="tab-"]')
    for i in range(tabs.count()):
        tabs.nth(i).click()
        if target.count() and target.first.is_visible():
            return target.first
    raise AssertionError(f"no tab reveals [data-testid={testid}]")
