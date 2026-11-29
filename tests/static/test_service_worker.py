"""web/sw.js must never cache /api/ responses (SPEC v1.2, UI contract).

Static checks on the worker source: the precache SHELL list has no /api/ entries, and the fetch
handler returns early for /api/ paths before it calls fetch()/cache.put().
"""
from __future__ import annotations

import pathlib
import re

import pytest

SW = pathlib.Path(__file__).resolve().parents[2] / "web" / "sw.js"


@pytest.fixture(scope="module")
def sw_source():
    if not SW.exists():
        pytest.skip("web/sw.js does not exist yet")
    return SW.read_text(encoding="utf-8")


def test_precache_shell_has_no_api_paths(sw_source):
    match = re.search(r"const\s+SHELL\s*=\s*\[(.*?)\];", sw_source, re.S)
    assert match, "web/sw.js must declare a SHELL precache list"
    # Entries are quoted paths such as './js/api.js'; reject any entry whose path starts with api/.
    assert not re.search(r"""['"](\.\/|\/)?api\/""", match.group(1)), "SHELL must not precache /api/ paths"


def test_fetch_handler_bypasses_api_paths(sw_source):
    match = re.search(r"addEventListener\('fetch'.*", sw_source, re.S)
    assert match, "web/sw.js must register a fetch listener"
    handler = match.group(0)
    guard = re.search(
        r"""if\s*\([^;]*startsWith\(\s*['"]/api/['"]\s*\)[^;]*\)\s*return\s*;""",
        handler,
    )
    assert guard, "fetch handler must return early for /api/ paths"
    assert guard.start() < handler.find("respondWith"), "the /api/ bypass must come before respondWith"
