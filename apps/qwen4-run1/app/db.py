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


# Schema per specs/001-us-92/data-model.md → "SQLite schema". All tables are
# created at startup if they do not exist (CONTRACT.md); data survives restarts.
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL,
    token TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS lists (
    id        TEXT PRIMARY KEY,
    title     TEXT NOT NULL,
    owner_id  INTEGER NOT NULL REFERENCES users(id),
    budget    INTEGER,
    archived  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS members (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id TEXT NOT NULL REFERENCES lists(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    role    TEXT NOT NULL CHECK (role IN ('shopper', 'helper', 'member')),
    seq     INTEGER NOT NULL,
    UNIQUE (list_id, user_id)
);

CREATE TABLE IF NOT EXISTS items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id     TEXT NOT NULL REFERENCES lists(id),
    author_id   INTEGER NOT NULL REFERENCES users(id),
    name        TEXT NOT NULL,
    quantity    INTEGER NOT NULL DEFAULT 1,
    note        TEXT,
    category    TEXT NOT NULL DEFAULT 'Other',
    unit        TEXT NOT NULL DEFAULT 'pcs',
    price       INTEGER,
    bought      INTEGER NOT NULL DEFAULT 0,
    unavailable INTEGER NOT NULL DEFAULT 0,
    urgent      INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    deleted_at  TEXT
);

CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id    INTEGER NOT NULL REFERENCES items(id),
    author_id  INTEGER NOT NULL REFERENCES users(id),
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id     TEXT NOT NULL REFERENCES lists(id),
    finished_at TEXT NOT NULL,
    total       INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS trip_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id     INTEGER NOT NULL REFERENCES trips(id),
    name        TEXT NOT NULL,
    quantity    INTEGER NOT NULL,
    note        TEXT,
    category    TEXT NOT NULL,
    unit        TEXT NOT NULL,
    price       INTEGER,
    author_name TEXT NOT NULL,
    comments    TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS templates (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    name    TEXT NOT NULL,
    items   TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS activity (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id TEXT NOT NULL REFERENCES lists(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    at      TEXT NOT NULL,
    action  TEXT NOT NULL,
    subject TEXT
);

CREATE INDEX IF NOT EXISTS idx_members_list ON members (list_id);
CREATE INDEX IF NOT EXISTS idx_items_list ON items (list_id);
CREATE INDEX IF NOT EXISTS idx_items_author ON items (author_id);
CREATE INDEX IF NOT EXISTS idx_comments_item ON comments (item_id);
CREATE INDEX IF NOT EXISTS idx_trips_list ON trips (list_id);
CREATE INDEX IF NOT EXISTS idx_trip_items_trip ON trip_items (trip_id);
CREATE INDEX IF NOT EXISTS idx_activity_list ON activity (list_id);
"""


def init_db() -> None:
    conn = get_db()
    try:
        with conn:
            conn.executescript(SCHEMA)
    finally:
        conn.close()