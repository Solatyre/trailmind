"""Static guards on web/ and pitch/ (AGENTS.md non-negotiables 1 and 3).

- No http(s) URLs except local 127.0.0.1 / localhost and namespace/spec identifiers.
- No .innerHTML, .outerHTML or insertAdjacentHTML anywhere in web/ or pitch/.
"""
from __future__ import annotations

import pathlib
import re

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCAN_DIRS = ["web", "pitch"]
TEXT_SUFFIXES = {".html", ".htm", ".js", ".mjs", ".css", ".svg", ".md", ".json", ".txt"}

URL_RE = re.compile(r"https?://[^\s\"'<>)`]+", re.IGNORECASE)
ALLOWED_URL_PREFIXES = (
    "http://127.0.0.1",
    "http://localhost",
    "http://www.w3.org/2000/svg",
    "http://www.w3.org/1999/xhtml",
    "http://www.w3.org/1999/xlink",
    "http://www.w3.org/XML/1998/namespace",
)
DOM_HTML_RE = re.compile(r"\.(innerHTML|outerHTML)\b|insertAdjacentHTML\s*\(")


def _files(dirname: str):
    root = REPO_ROOT / dirname
    if not root.exists():
        pytest.skip(f"{dirname}/ does not exist yet")
    files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES]
    assert files, f"{dirname}/ exists but has no text files to scan"
    return files


def _lines(path: pathlib.Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    return text.splitlines()


@pytest.mark.parametrize("dirname", SCAN_DIRS)
def test_no_external_urls(dirname):
    offenders = []
    for path in _files(dirname):
        for number, line in enumerate(_lines(path), start=1):
            for url in URL_RE.findall(line):
                if not url.lower().startswith(ALLOWED_URL_PREFIXES):
                    offenders.append(f"{path.relative_to(REPO_ROOT)}:{number}: {url}")
    assert offenders == [], "external URLs found:\n" + "\n".join(offenders)


@pytest.mark.parametrize("dirname", SCAN_DIRS)
def test_no_innerhtml_outerhtml_or_insertadjacenthtml(dirname):
    offenders = []
    for path in _files(dirname):
        for number, line in enumerate(_lines(path), start=1):
            if DOM_HTML_RE.search(line):
                offenders.append(f"{path.relative_to(REPO_ROOT)}:{number}: {line.strip()[:100]}")
    assert offenders == [], "unsafe HTML sinks found:\n" + "\n".join(offenders)


def test_web_has_no_npm_build_step():
    web = REPO_ROOT / "web"
    if not web.exists():
        pytest.skip("web/ does not exist yet")
    for forbidden in ("package.json", "vite.config.js", "webpack.config.js"):
        assert not (web / forbidden).exists(), f"web/{forbidden} implies a build step"
