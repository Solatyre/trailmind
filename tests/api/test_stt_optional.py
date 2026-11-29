"""STT is optional (SPEC v1.2): the app must import and serve with numpy and faster_whisper absent.

Runs in a subprocess so sys.modules blocking cannot leak into the rest of the suite. The
subprocess uses a temp database via TRAILMIND_DB, so api/data/ is never touched.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

SCRIPT = r"""
import json, sys
sys.modules['numpy'] = None
sys.modules['faster_whisper'] = None
import api.main as main
from fastapi.testclient import TestClient
with TestClient(main.create_app()) as client:
    health = client.get('/api/health').json()
    status = client.get('/api/stt/status').json()
print(json.dumps({'health': health, 'status': status}))
"""


def test_app_imports_and_stt_reports_unavailable_without_optional_deps(db_path):
    env = dict(os.environ)
    env["TRAILMIND_DB"] = str(db_path)
    proc = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        pytest.fail(f"api.main failed to import without numpy/faster_whisper:\n{proc.stderr[-2000:]}")
    payload = json.loads(proc.stdout.strip().splitlines()[-1])
    assert payload["health"] == {"ok": True, "version": "1"}
    status = payload["status"]
    assert status["available"] is False, status
    assert status["error"], "unavailable STT must explain why in error"
