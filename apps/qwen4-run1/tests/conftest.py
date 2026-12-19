"""Shared pytest fixtures and setup helpers (T008).

- an isolated database per test (app.db.DB_PATH pointed at a unique file)
- a `client` fixture: fastapi.testclient.TestClient over app.main.app
- a `live_server` fixture (backgrounded uvicorn) + `base_url` for pytest-playwright
- helper functions to register a user and create/join a list for test setup
  (no assertions here)
"""

import os
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The environment may point PLAYWRIGHT_BROWSERS_PATH at an unusable location;
# fall back to the user's browser cache when browsers are installed there.
_user_cache = str(Path.home() / ".cache" / "ms-playwright")
if os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "") != _user_cache and os.path.isdir(
    _user_cache
):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = _user_cache

import httpx  # noqa: E402

import app.db as app_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402


# ---------------------------------------------------------------------------
# API test fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """Isolated database file for this test, schema created."""
    path = tmp_path / "shopping.db"
    monkeypatch.setattr(app_db, "DB_PATH", str(path))
    app_db.init_db()
    return str(path)


@pytest.fixture
def client(db_path):
    from fastapi.testclient import TestClient

    with TestClient(fastapi_app) as c:
        yield c


# ---------------------------------------------------------------------------
# Test-setup helpers (no assertions, T008)
# ---------------------------------------------------------------------------


def register(client, name="Anna"):
    """POST /api/users; returns the response."""
    return client.post("/api/users", json={"name": name})


def auth(user):
    """Authorization headers for a registered user dict."""
    return {"Authorization": f"Bearer {user['token']}"}


def create_list(client, user, title="Week"):
    """POST /api/lists; returns the response."""
    return client.post("/api/lists", json={"title": title}, headers=auth(user))


def join_list(client, user, list_id):
    """POST /api/lists/{id}/join; returns the response."""
    return client.post(f"/api/lists/{list_id}/join", headers=auth(user))


def add_item(client, user, list_id, **fields):
    """POST /api/lists/{id}/items; returns the response."""
    return client.post(f"/api/lists/{list_id}/items", json=fields, headers=auth(user))


def buy_item(client, user, item_id, bought=True):
    """PUT /api/items/{id}/bought; returns the response."""
    return client.put(
        f"/api/items/{item_id}/bought", json={"bought": bought}, headers=auth(user)
    )


def get_activity(client, user, list_id):
    """GET /api/lists/{id}/activity; returns the response."""
    return client.get(f"/api/lists/{list_id}/activity", headers=auth(user))


# ---------------------------------------------------------------------------
# UI test fixtures (pytest-playwright)
# ---------------------------------------------------------------------------


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# The live server is session-scoped (pytest-playwright requires a session-scoped
# base_url); _UI_DB["path"] lets the autouse fixture below empty its database
# between tests so every UI test starts from a clean slate.
_UI_DB = {"path": None}


@pytest.fixture(scope="session")
def live_server(tmp_path_factory):
    """Backgrounded uvicorn with its own database; never foreground (constitution)."""
    port = _free_port()
    db_file = tmp_path_factory.mktemp("ui") / "ui.db"
    _UI_DB["path"] = str(db_file)
    env = {**os.environ, "SHOPPING_DB": str(db_file)}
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
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            if httpx.get(url + "/", timeout=1).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        proc.terminate()
        pytest.fail("live server did not start")
    yield url
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(scope="session")
def base_url(live_server):
    return live_server


@pytest.fixture
def context(browser, browser_context_args):
    """Replace pytest-playwright's context fixture with a shorter action timeout,
    so a failing wait does not take 30s each."""
    ctx = browser.new_context(**browser_context_args)
    ctx.set_default_timeout(5000)
    yield ctx
    ctx.close()


@pytest.fixture(autouse=True)
def _fresh_ui_db():
    """Empty the shared live-server database before every test (children first)."""
    path = _UI_DB["path"]
    if path:
        conn = sqlite3.connect(path)
        with conn:
            for table in (
                "activity",
                "trip_items",
                "trips",
                "comments",
                "items",
                "templates",
                "members",
                "lists",
                "users",
            ):
                conn.execute("DELETE FROM " + table)
        conn.close()
    yield


# ---------------------------------------------------------------------------
# UI helpers (no assertions)
# ---------------------------------------------------------------------------


def settle(page):
    """Wait until no UI action is in flight (app.js sets __pendingAction)."""
    page.wait_for_function("() => !window.__pendingAction")


def sign_in(page, name):
    page.get_by_label("Your name").fill(name)
    page.get_by_role("button", name="Start").click()
    settle(page)


def ui_create_list(page, title):
    page.get_by_label("List title").fill(title)
    page.get_by_role("button", name="Create list").click()
    settle(page)


def ui_join_list(page, list_id):
    page.get_by_label("List ID").fill(list_id)
    page.get_by_role("button", name="Join list").click()
    settle(page)


def ui_open_list(page, title):
    page.get_by_role("listitem").filter(has_text=title).get_by_role(
        "button", name="Open"
    ).click()
    settle(page)


def ui_add_item(page, name, quantity=None, note=None, category=None, unit=None,
                price=None):
    page.get_by_label("Item name").fill(name)
    if quantity is not None:
        page.get_by_label("Quantity").fill(str(quantity))
    if note is not None:
        page.get_by_label("Note").fill(note)
    if category is not None:
        page.get_by_label("Category", exact=True).select_option(category)
    if unit is not None:
        page.get_by_label("Unit").select_option(unit)
    if price is not None:
        page.get_by_label("Price").fill(str(price))
    page.get_by_role("button", name="Add", exact=True).click()
    settle(page)


def ui_second_page(browser, base_url):
    """A page in its own browser context (separate localStorage) for a second user."""
    context = browser.new_context(base_url=base_url)
    return context.new_page()