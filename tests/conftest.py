"""Shared pytest setup for the TrailMind test suites.

- Puts the repo root on sys.path so `import api.main` and `from tests.helpers import ...` work.
- Points TRAILMIND_DB at a temp file BEFORE api.main is ever imported, so tests never touch
  api/data/trailmind.sqlite3.
- Registers the `e2e` marker (no pytest.ini is used).
"""
from __future__ import annotations

import os
import pathlib
import shutil
import sys
import tempfile

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_SESSION_DIR = tempfile.mkdtemp(prefix="trailmind-tests-")
os.environ["TRAILMIND_DB"] = os.path.join(_SESSION_DIR, "session.sqlite3")

ANCHOR_NOW = "2026-11-28T08:00:00"  # Saturday
NOW_HEADERS = {"X-TrailMind-Now": ANCHOR_NOW}
BASE_URL = os.environ.get("TRAILMIND_URL", "http://127.0.0.1:8006")


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "e2e: Playwright test against a running server on 127.0.0.1:8006 (auto-skipped if unavailable)",
    )


def pytest_unconfigure(config):
    shutil.rmtree(_SESSION_DIR, ignore_errors=True)


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """A fresh SQLite file per test, exported via TRAILMIND_DB."""
    path = tmp_path / "trailmind.sqlite3"
    monkeypatch.setenv("TRAILMIND_DB", str(path))
    return path


@pytest.fixture
def client(db_path):
    """FastAPI TestClient on a fresh app built with the temp database."""
    from fastapi.testclient import TestClient

    import api.main as main

    app = main.create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def now():
    """Headers pinning the server's notion of 'now' to 2026-11-28T08:00:00 (Saturday)."""
    return dict(NOW_HEADERS)
