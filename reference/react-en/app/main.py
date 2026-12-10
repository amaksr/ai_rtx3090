"""Shopping list server (reference implementation). Run from the project root: uvicorn app.main:app

The UI is the React build in frontend/dist: run `npm run build` in frontend/ first.
"""

import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Iterator, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

DB_PATH = os.environ.get("SHOPPING_DB", "shopping.db")
DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"
MAX_QUANTITY = 99

app = FastAPI()


def get_db() -> sqlite3.Connection:
    # FastAPI may open the connection in one worker thread and use it in another.
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    token TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS lists (
    seq INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    owner_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS list_members (
    seq INTEGER PRIMARY KEY,
    list_id TEXT NOT NULL REFERENCES lists(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    UNIQUE (list_id, user_id)
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    list_id TEXT NOT NULL REFERENCES lists(id),
    name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    note TEXT,
    author_id INTEGER NOT NULL REFERENCES users(id),
    bought INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY,
    list_id TEXT NOT NULL REFERENCES lists(id),
    finished_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trip_items (
    id INTEGER PRIMARY KEY,
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    note TEXT,
    author_id INTEGER NOT NULL REFERENCES users(id)
);
"""

with get_db() as _conn:
    _conn.executescript(SCHEMA)
_conn.close()


def db() -> Iterator[sqlite3.Connection]:
    conn = get_db()
    try:
        yield conn
    finally:
        conn.close()


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


# Request bodies

def trimmed(max_length: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)]


UserName = trimmed(40)
ListTitle = trimmed(60)
ItemName = trimmed(100)
Note = Annotated[str, StringConstraints(max_length=200)]
Quantity = Annotated[int, Field(ge=1, le=MAX_QUANTITY)]


class NewUser(BaseModel):
    name: UserName


class NewList(BaseModel):
    title: ListTitle


class NewItem(BaseModel):
    name: ItemName
    quantity: Quantity = 1
    note: Optional[Note] = None


class ItemUpdate(BaseModel):
    name: Optional[ItemName] = None
    quantity: Optional[Quantity] = None
    note: Optional[Note] = None


class BoughtUpdate(BaseModel):
    bought: bool


# Users and access

def current_user(authorization: Optional[str] = Header(default=None),
                 conn: sqlite3.Connection = Depends(db)) -> dict:
    token = ""
    if authorization and authorization.startswith("Bearer "):
        token = authorization[len("Bearer "):].strip()
    row = None
    if token:
        row = conn.execute("SELECT id, name FROM users WHERE token = ?", (token,)).fetchone()
    if row is None:
        raise HTTPException(401, "Missing or unknown token")
    return dict(row)


def load_list(conn: sqlite3.Connection, list_id: str) -> dict:
    row = conn.execute(
        "SELECT l.id, l.title, l.owner_id, u.name AS owner_name "
        "FROM lists l JOIN users u ON u.id = l.owner_id WHERE l.id = ?",
        (list_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "List not found")
    return dict(row)


def is_in_list(conn: sqlite3.Connection, lst: dict, user_id: int) -> bool:
    if lst["owner_id"] == user_id:
        return True
    row = conn.execute("SELECT 1 FROM list_members WHERE list_id = ? AND user_id = ?",
                       (lst["id"], user_id)).fetchone()
    return row is not None


def require_list(conn: sqlite3.Connection, list_id: str, user: dict) -> dict:
    """The list, if the user is its shopper or a member: 404 if missing, 403 if not allowed."""
    lst = load_list(conn, list_id)
    if not is_in_list(conn, lst, user["id"]):
        raise HTTPException(403, "You are not in this list")
    return lst


def require_shopper(lst: dict, user: dict) -> None:
    if lst["owner_id"] != user["id"]:
        raise HTTPException(403, "Only the shopper can do this")


# Items and trips

ITEM_SELECT = ("SELECT i.id, i.list_id, i.name, i.quantity, i.note, i.author_id, "
               "u.name AS author_name, i.bought, i.created_at "
               "FROM items i JOIN users u ON u.id = i.author_id")


def item_out(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["bought"] = bool(item["bought"])
    del item["list_id"]
    return item


def load_item(conn: sqlite3.Connection, item_id: int) -> sqlite3.Row:
    row = conn.execute(ITEM_SELECT + " WHERE i.id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Item not found")
    return row


def list_items(conn: sqlite3.Connection, list_id: str) -> list[dict]:
    rows = conn.execute(ITEM_SELECT + " WHERE i.list_id = ? ORDER BY i.id", (list_id,))
    return [item_out(r) for r in rows]


def add_or_merge(conn: sqlite3.Connection, list_id: str, author_id: int,
                 name: str, quantity: int, note: Optional[str]) -> tuple[int, bool]:
    """Add an item, or add the quantity to the author's unbought item with the same name.

    Returns the item id and whether a new item was created.
    """
    key = name.casefold()
    rows = conn.execute("SELECT id, name, quantity FROM items "
                        "WHERE list_id = ? AND author_id = ? AND bought = 0",
                        (list_id, author_id))
    for row in rows:
        if row["name"].casefold() == key:
            conn.execute("UPDATE items SET quantity = ? WHERE id = ?",
                         (min(row["quantity"] + quantity, MAX_QUANTITY), row["id"]))
            return row["id"], False
    cur = conn.execute("INSERT INTO items (list_id, name, quantity, note, author_id, created_at) "
                       "VALUES (?, ?, ?, ?, ?, ?)",
                       (list_id, name, quantity, note, author_id, now()))
    return cur.lastrowid, True


def trip_out(conn: sqlite3.Connection, trip: sqlite3.Row) -> dict:
    rows = conn.execute("SELECT t.name, t.quantity, t.note, u.name AS author_name "
                        "FROM trip_items t JOIN users u ON u.id = t.author_id "
                        "WHERE t.trip_id = ? ORDER BY t.id", (trip["id"],))
    return {"id": trip["id"], "finished_at": trip["finished_at"], "items": [dict(r) for r in rows]}


# US-01 Users and shared lists

@app.post("/api/users", status_code=201)
def register(body: NewUser, conn: sqlite3.Connection = Depends(db)):
    token = secrets.token_urlsafe(24)
    with conn:
        cur = conn.execute("INSERT INTO users (name, token) VALUES (?, ?)", (body.name, token))
    return {"id": cur.lastrowid, "name": body.name, "token": token}


@app.get("/api/me")
def get_me(user: dict = Depends(current_user)):
    return user


@app.post("/api/lists", status_code=201)
def create_list(body: NewList, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    list_id = secrets.token_urlsafe(9)
    with conn:
        conn.execute("INSERT INTO lists (id, title, owner_id) VALUES (?, ?, ?)",
                     (list_id, body.title, user["id"]))
    return load_list(conn, list_id)


@app.get("/api/lists")
def my_lists(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    rows = conn.execute(
        "SELECT id FROM lists WHERE owner_id = ? "
        "OR id IN (SELECT list_id FROM list_members WHERE user_id = ?) ORDER BY seq",
        (user["id"], user["id"]),
    )
    return [load_list(conn, r["id"]) for r in rows.fetchall()]


@app.post("/api/lists/{list_id}/join")
def join_list(list_id: str, user: dict = Depends(current_user),
              conn: sqlite3.Connection = Depends(db)):
    lst = load_list(conn, list_id)
    if lst["owner_id"] != user["id"]:
        with conn:
            conn.execute("INSERT OR IGNORE INTO list_members (list_id, user_id) VALUES (?, ?)",
                         (list_id, user["id"]))
    return lst


@app.get("/api/lists/{list_id}")
def get_list(list_id: str, user: dict = Depends(current_user),
             conn: sqlite3.Connection = Depends(db)):
    lst = require_list(conn, list_id, user)
    rows = conn.execute("SELECT u.id, u.name FROM list_members m JOIN users u ON u.id = m.user_id "
                        "WHERE m.list_id = ? ORDER BY m.seq", (list_id,))
    lst["members"] = [{"id": lst["owner_id"], "name": lst["owner_name"]}] + [dict(r) for r in rows]
    return lst


# US-02 Items, US-06 merging

@app.get("/api/lists/{list_id}/items")
def get_items(list_id: str, user: dict = Depends(current_user),
              conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    return list_items(conn, list_id)


@app.post("/api/lists/{list_id}/items", status_code=201)
def add_item(list_id: str, body: NewItem, response: Response,
             user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    with conn:
        item_id, created = add_or_merge(conn, list_id, user["id"], body.name, body.quantity, body.note)
    if not created:
        response.status_code = 200
    return item_out(load_item(conn, item_id))


# US-03 Edit and delete your own items

def require_author(conn: sqlite3.Connection, item_id: int, user: dict) -> sqlite3.Row:
    item = load_item(conn, item_id)
    require_list(conn, item["list_id"], user)
    if item["author_id"] != user["id"]:
        raise HTTPException(403, "Only the author can change this item")
    return item


@app.patch("/api/items/{item_id}")
def update_item(item_id: int, body: ItemUpdate, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    require_author(conn, item_id, user)
    changes = body.model_dump(exclude_unset=True)
    for field in ("name", "quantity"):
        if field in changes and changes[field] is None:
            raise HTTPException(422, f"{field} cannot be null")
    if changes:
        assignments = ", ".join(f"{field} = ?" for field in changes)  # fields come from ItemUpdate only
        with conn:
            conn.execute(f"UPDATE items SET {assignments} WHERE id = ?", (*changes.values(), item_id))
    return item_out(load_item(conn, item_id))


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item_id: int, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    require_author(conn, item_id, user)
    with conn:
        conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
    return Response(status_code=204)


# US-04 The shopper marks items as bought

@app.put("/api/items/{item_id}/bought")
def set_bought(item_id: int, body: BoughtUpdate, user: dict = Depends(current_user),
               conn: sqlite3.Connection = Depends(db)):
    item = load_item(conn, item_id)
    require_shopper(require_list(conn, item["list_id"], user), user)
    with conn:
        conn.execute("UPDATE items SET bought = ? WHERE id = ?", (int(body.bought), item_id))
    return item_out(load_item(conn, item_id))


# US-05 Finish a shopping trip

@app.post("/api/lists/{list_id}/trips", status_code=201)
def finish_trip(list_id: str, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    require_shopper(require_list(conn, list_id, user), user)
    bought = conn.execute("SELECT name, quantity, note, author_id FROM items "
                          "WHERE list_id = ? AND bought = 1 ORDER BY id", (list_id,)).fetchall()
    if not bought:
        raise HTTPException(409, "Nothing is bought yet")
    with conn:
        cur = conn.execute("INSERT INTO trips (list_id, finished_at) VALUES (?, ?)", (list_id, now()))
        trip_id = cur.lastrowid
        conn.executemany("INSERT INTO trip_items (trip_id, name, quantity, note, author_id) "
                         "VALUES (?, ?, ?, ?, ?)",
                         [(trip_id, r["name"], r["quantity"], r["note"], r["author_id"]) for r in bought])
        conn.execute("DELETE FROM items WHERE list_id = ? AND bought = 1", (list_id,))
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    return trip_out(conn, trip)


@app.get("/api/lists/{list_id}/trips")
def get_trips(list_id: str, user: dict = Depends(current_user),
              conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    rows = conn.execute("SELECT * FROM trips WHERE list_id = ? ORDER BY id DESC", (list_id,))
    return [trip_out(conn, r) for r in rows.fetchall()]


# US-06 Re-add from history

@app.post("/api/trips/{trip_id}/readd")
def readd_trip(trip_id: int, user: dict = Depends(current_user),
               conn: sqlite3.Connection = Depends(db)):
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise HTTPException(404, "Trip not found")
    require_list(conn, trip["list_id"], user)
    rows = conn.execute("SELECT name, quantity, note FROM trip_items WHERE trip_id = ? ORDER BY id",
                        (trip_id,)).fetchall()
    with conn:
        for r in rows:
            add_or_merge(conn, trip["list_id"], user["id"], r["name"], r["quantity"], r["note"])
    return list_items(conn, trip["list_id"])


# UI

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(DIST_DIR / "index.html")


app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets", check_dir=False), name="assets")
