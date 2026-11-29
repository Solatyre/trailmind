"""QR SVG checks on GET /api/qr.svg (pure-Python QR, byte mode, ECC M, quiet zone 4).

Matrix checks assume unit-module SVG geometry (see tests/helpers.svg_module_grid).
"""
from __future__ import annotations

import re

from tests.helpers import VALID_QR_SIDES, svg_module_grid

DATA = "https://example.com/#h=abc123"
ALLOWED_URIS = {"http://www.w3.org/2000/svg", "http://www.w3.org/1999/xlink"}


def _svg(client, data=DATA):
    r = client.get("/api/qr.svg", params={"data": data})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("image/svg+xml")
    return r.text


def test_svg_is_deterministic(client):
    r1 = client.get("/api/qr.svg", params={"data": DATA})
    r2 = client.get("/api/qr.svg", params={"data": DATA})
    assert r1.status_code == r2.status_code == 200
    assert r1.content == r2.content


def test_different_data_yields_different_matrix(client):
    assert _svg(client, "alpha") != _svg(client, "omega-different-payload")


def test_square_module_matrix_with_quiet_zone(client):
    svg = _svg(client)
    modules, dark = svg_module_grid(svg)
    assert modules + 8 in VALID_QR_SIDES, f"module count {modules} is not a valid QR version size"
    assert dark, "matrix has no dark modules"
    for col, row in dark:
        assert 4 <= col < 4 + modules and 4 <= row < 4 + modules, "dark module inside quiet zone"


def test_finder_patterns_present_in_three_corners(client):
    modules, dark = svg_module_grid(_svg(client))
    n = modules

    def cell(r, c):
        return (4 + c, 4 + r) in dark

    for ox, oy in ((0, 0), (n - 7, 0), (0, n - 7)):
        for r in range(7):
            for c in range(7):
                ring = r in (0, 6) or c in (0, 6)
                centre = 2 <= r <= 4 and 2 <= c <= 4
                expected = ring or centre
                assert cell(oy + r, ox + c) == expected, f"finder mismatch at ({oy + r},{ox + c})"


def test_timing_patterns_alternate(client):
    modules, dark = svg_module_grid(_svg(client))
    n = modules
    for i in range(8, n - 8):
        assert ((4 + i, 4 + 6) in dark) == (i % 2 == 0), f"horizontal timing wrong at {i}"
        assert ((4 + 6, 4 + i) in dark) == (i % 2 == 0), f"vertical timing wrong at {i}"


def test_svg_has_no_external_references(client):
    svg = _svg(client)
    for uri in re.findall(r"https?://[^\s\"'<>)]+", svg):
        assert uri in ALLOWED_URIS, f"external URI in QR svg: {uri}"
    assert not re.search(r"\b(href|src)\s*=", svg), "QR svg must not reference external resources"
    assert "<image" not in svg.lower()


def test_longer_payload_still_renders(client):
    svg = _svg(client, "x" * 150)
    modules, dark = svg_module_grid(svg)
    assert modules + 8 in VALID_QR_SIDES and dark


def test_missing_data_is_422_envelope(client):
    r = client.get("/api/qr.svg")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
