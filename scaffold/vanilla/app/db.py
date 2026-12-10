"""SQLite access. Every request opens its own connection with get_db()."""

import os
import sqlite3

DB_PATH = os.environ.get("SHOPPING_DB", "shopping.db")


def get_db() -> sqlite3.Connection:
    # FastAPI may open the connection in one worker thread and use it in another.
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
