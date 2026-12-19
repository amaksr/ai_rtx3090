"""Shared pytest fixtures for the API tests: a TestClient on an isolated temp database."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # project root

from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """A TestClient on a fresh temporary SHOPPING_DB (fresh database per test)."""
    db_path = tmp_path / "shopping-test.db"
    monkeypatch.setenv("SHOPPING_DB", str(db_path))

    import app.db as db

    monkeypatch.setattr(db, "DB_PATH", str(db_path))
    db.init_db()

    from app.main import app

    with TestClient(app) as c:
        yield c