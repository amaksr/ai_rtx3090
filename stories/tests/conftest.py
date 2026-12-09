"""Acceptance test harness.

Each test gets its own server process and an empty SQLite database.

    pytest stories/tests --impl reference/vanilla --lang en --story US-01,US-02
    pytest stories/tests --impl reference/vanilla --lang ru --ac US-03.1,US-03.4
"""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

import helpers
from helpers import create_list, join

START_TIMEOUT_S = 20


def pytest_addoption(parser):
    parser.addoption("--impl", default=os.environ.get("IMPL_DIR"),
                     help="implementation root with app/main.py (or set IMPL_DIR)")
    parser.addoption("--lang", default="en", choices=sorted(helpers.LABELS),
                     help="language of the UI labels")
    parser.addoption("--story", default="",
                     help="comma-separated story ids to run, e.g. US-01,US-02")
    parser.addoption("--ac", default="",
                     help="comma-separated acceptance criteria to run, e.g. US-03.1,US-03.4")


def pytest_configure(config):
    config.addinivalue_line("markers", "ac(id): acceptance criterion covered by the test")
    helpers.LANG = config.getoption("--lang")


def _split(value):
    return {part.strip() for part in value.split(",") if part.strip()}


def pytest_collection_modifyitems(config, items):
    stories = _split(config.getoption("--story"))
    criteria = _split(config.getoption("--ac"))
    if not stories and not criteria:
        return
    selected, deselected = [], []
    for item in items:
        marker = item.get_closest_marker("ac")
        ac_id = marker.args[0] if marker else ""
        if ac_id in criteria or ac_id.split(".")[0] in stories:
            selected.append(item)
        else:
            deselected.append(item)
    config.hook.pytest_deselected(items=deselected)
    items[:] = selected


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    """The implementation under test, started with uvicorn."""

    def __init__(self, impl_dir: Path, db_path: Path, log_path: Path):
        self.impl_dir = impl_dir
        self.db_path = db_path
        self.log_path = log_path
        self.proc = None
        self.port = None

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def start(self):
        self.port = _free_port()
        env = dict(os.environ, SHOPPING_DB=str(self.db_path))
        log = open(self.log_path, "a", encoding="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app",
             "--host", "127.0.0.1", "--port", str(self.port)],
            cwd=self.impl_dir, env=env, stdout=log, stderr=subprocess.STDOUT,
        )
        deadline = time.time() + START_TIMEOUT_S
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"server exited on start:\n{self.log_path.read_text()}")
            try:
                httpx.get(self.url + "/", timeout=1)
                return
            except httpx.TransportError:
                time.sleep(0.2)
        self.stop()
        raise RuntimeError(f"server did not start in {START_TIMEOUT_S} s")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()

    def restart(self):
        self.stop()
        self.start()


class User:
    """A registered user with an HTTP client that sends the user's token."""

    def __init__(self, server: Server, name: str):
        r = httpx.post(server.url + "/api/users", json={"name": name}, timeout=10)
        assert r.status_code == 201, r.text
        body = r.json()
        self.id, self.name, self.token = body["id"], body["name"], body["token"]
        self._server = server
        self._client = None

    @property
    def client(self):
        # Rebuilt after a server restart, which changes the port.
        if self._client is None or self._client.base_url != httpx.URL(self._server.url):
            self.close()
            self._client = httpx.Client(
                base_url=self._server.url, timeout=10,
                headers={"Authorization": f"Bearer {self.token}"})
        return self._client

    def close(self):
        if self._client is not None:
            self._client.close()
            self._client = None


@pytest.fixture
def server(request, tmp_path):
    impl = request.config.getoption("--impl")
    if not impl:
        pytest.fail("pass --impl <implementation root> or set IMPL_DIR")
    srv = Server(Path(impl).resolve(), tmp_path / "shopping.db", tmp_path / "server.log")
    srv.start()
    yield srv
    srv.stop()


@pytest.fixture
def new_user(server):
    users = []

    def make(name):
        user = User(server, name)
        users.append(user)
        return user

    yield make
    for user in users:
        user.close()


@pytest.fixture
def family(new_user):
    """Anna is the shopper of the list "Family", Bob has joined it."""
    anna = new_user("Anna")
    bob = new_user("Bob")
    lst = create_list(anna, "Family")
    join(bob, lst["id"])
    return SimpleNamespace(anna=anna, bob=bob, list_id=lst["id"])
