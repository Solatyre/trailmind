"""Playwright fixtures for the e2e suite.

Every e2e test is skipped (not failed) when the `playwright` package is missing or nothing
listens on the TrailMind server address (default 127.0.0.1:8006).
"""
from __future__ import annotations

import pytest

from tests.e2e.support import BASE_URL, new_ui, server_up


@pytest.fixture(scope="session", autouse=True)
def _e2e_available():
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        pytest.skip("playwright is not installed: pip install playwright && python -m playwright install chromium")
    if not server_up():
        pytest.skip(f"TrailMind server not reachable at {BASE_URL}; start it with run.ps1 first")


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        instance = pw.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture
def ui(browser):
    handle = new_ui(browser, viewport={"width": 1280, "height": 900})
    yield handle
    handle.context.close()
