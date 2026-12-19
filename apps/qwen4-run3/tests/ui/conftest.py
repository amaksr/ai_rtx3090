"""Shared pytest fixtures for the UI acceptance tests: a background uvicorn server
on a free port with a temporary SHOPPING_DB (never a foreground server)."""

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]  # project root


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def base_url(tmp_path_factory):
    """Starts `uvicorn app.main:app` in the background; yields the base URL."""
    port = _free_port()
    db_path = tmp_path_factory.mktemp("ui-db") / "shopping-ui.db"
    env = {**os.environ, "SHOPPING_DB": str(db_path)}
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        env=env,
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url + "/", timeout=0.5)
            break
        except Exception:
            if proc.poll() is not None:
                raise RuntimeError("uvicorn server exited during startup")
            time.sleep(0.1)
    else:
        proc.terminate()
        raise RuntimeError("uvicorn server did not become ready in time")
    try:
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture(scope="session", autouse=True)
def _publish_base_url(base_url):
    """Make the server URL available to the UI helpers (secondary contexts)."""
    try:
        from tests.ui import helpers_ui
    except ImportError:  # pragma: no cover - fallback when imported as top-level
        import helpers_ui  # type: ignore
    helpers_ui.BASE_URL = base_url