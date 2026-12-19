"""Shopping list server (reference implementation). Run from the project root: uvicorn app.main:app"""

import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Iterator, Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictBool, StringConstraints

DB_PATH = os.environ.get("SHOPPING_DB", "shopping.db")
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
MAX_QUANTITY = 99
CATEGORIES = ("Produce", "Dairy", "Bakery", "Meat", "Household", "Other")
UNITS = ("pcs", "kg", "l", "pack")
ACTIVITY_LIMIT = 50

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
    owner_id INTEGER NOT NULL REFERENCES users(id),
    budget INTEGER,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS list_members (
    seq INTEGER PRIMARY KEY,
    list_id TEXT NOT NULL REFERENCES lists(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    role TEXT NOT NULL DEFAULT 'member',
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
    created_at TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Other',
    price INTEGER,
    unit TEXT NOT NULL DEFAULT 'pcs',
    unavailable INTEGER NOT NULL DEFAULT 0,
    urgent INTEGER NOT NULL DEFAULT 0,
    deleted_at TEXT
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES users(id),
    text TEXT NOT NULL,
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
    author_id INTEGER NOT NULL REFERENCES users(id),
    category TEXT NOT NULL DEFAULT 'Other',
    price INTEGER,
    unit TEXT NOT NULL DEFAULT 'pcs'
);
CREATE TABLE IF NOT EXISTS trip_comments (
    id INTEGER PRIMARY KEY,
    trip_item_id INTEGER NOT NULL REFERENCES trip_items(id),
    author_id INTEGER NOT NULL REFERENCES users(id),
    text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS templates (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS template_items (
    id INTEGER PRIMARY KEY,
    template_id INTEGER NOT NULL REFERENCES templates(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit TEXT NOT NULL,
    note TEXT,
    category TEXT NOT NULL,
    price INTEGER
);
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY,
    list_id TEXT NOT NULL REFERENCES lists(id),
    at TEXT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id),
    action TEXT NOT NULL,
    subject TEXT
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
Category = Literal[CATEGORIES]
Unit = Literal[UNITS]
Price = Annotated[int, Field(ge=0, le=100_000)]
Budget = Annotated[int, Field(ge=1, le=10_000_000)]


class NewUser(BaseModel):
    name: UserName


class NewList(BaseModel):
    title: ListTitle


class NewItem(BaseModel):
    name: ItemName
    quantity: Quantity = 1
    note: Optional[Note] = None
    category: Category = "Other"
    price: Optional[Price] = None
    unit: Unit = "pcs"
    urgent: bool = False


class ItemUpdate(BaseModel):
    name: Optional[ItemName] = None
    quantity: Optional[Quantity] = None
    note: Optional[Note] = None
    category: Optional[Category] = None
    price: Optional[Price] = None
    unit: Optional[Unit] = None
    urgent: Optional[bool] = None


class ListUpdate(BaseModel):
    title: Optional[ListTitle] = None
    budget: Optional[Budget] = None
    archived: Optional[StrictBool] = None


class NewOwner(BaseModel):
    user_id: int


class RoleUpdate(BaseModel):
    role: Literal["helper", "member"]


class BoughtUpdate(BaseModel):
    bought: bool


class UnavailableUpdate(BaseModel):
    unavailable: bool


class NewComment(BaseModel):
    text: trimmed(300)


class NewTemplate(BaseModel):
    name: trimmed(60)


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
        "SELECT l.id, l.title, l.owner_id, u.name AS owner_name, l.budget, l.archived "
        "FROM lists l JOIN users u ON u.id = l.owner_id WHERE l.id = ?",
        (list_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "List not found")
    lst = dict(row)
    lst["archived"] = bool(lst["archived"])
    return lst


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


def require_buyer(conn: sqlite3.Connection, lst: dict, user: dict) -> None:
    """US-13: the shopper and helpers buy."""
    if lst["owner_id"] == user["id"]:
        return
    row = conn.execute("SELECT role FROM list_members WHERE list_id = ? AND user_id = ?",
                       (lst["id"], user["id"])).fetchone()
    if row is None or row["role"] != "helper":
        raise HTTPException(403, "Only the shopper and helpers can do this")


def require_open(lst: dict) -> dict:
    """US-12: an archived list is read-only."""
    if lst["archived"]:
        raise HTTPException(409, "The list is archived")
    return lst


def list_members(conn: sqlite3.Connection, lst: dict) -> list[dict]:
    rows = conn.execute("SELECT u.id, u.name, m.role FROM list_members m JOIN users u ON u.id = m.user_id "
                        "WHERE m.list_id = ? ORDER BY m.seq", (lst["id"],))
    return [{"id": lst["owner_id"], "name": lst["owner_name"], "role": "shopper"}] + [dict(r) for r in rows]


def list_with_members(conn: sqlite3.Connection, list_id: str) -> dict:
    lst = load_list(conn, list_id)
    lst["members"] = list_members(conn, lst)
    return lst


def log(conn: sqlite3.Connection, list_id: str, user: dict, action: str, subject: Optional[str] = None) -> None:
    """US-20: one activity entry. Call it inside the transaction of the action."""
    conn.execute("INSERT INTO activity (list_id, at, user_id, action, subject) VALUES (?, ?, ?, ?, ?)",
                 (list_id, now(), user["id"], action, subject))


# Items and trips

ITEM_SELECT = ("SELECT i.id, i.list_id, i.name, i.quantity, i.note, i.author_id, "
               "u.name AS author_name, i.bought, i.created_at, i.category, i.price, "
               "i.unit, i.unavailable, i.urgent, i.deleted_at, "
               "(SELECT COUNT(*) FROM comments c WHERE c.item_id = i.id) AS comments "
               "FROM items i JOIN users u ON u.id = i.author_id")


def item_out(row: sqlite3.Row) -> dict:
    item = dict(row)
    for flag in ("bought", "unavailable", "urgent"):
        item[flag] = bool(item[flag])
    del item["list_id"]
    if item["deleted_at"] is None:
        del item["deleted_at"]
    return item


def load_item(conn: sqlite3.Connection, item_id: int, deleted: bool = False) -> sqlite3.Row:
    """An item of a list or, with deleted=True, a deleted one (US-17); 404 otherwise."""
    row = conn.execute(ITEM_SELECT + " WHERE i.id = ?", (item_id,)).fetchone()
    if row is None or (row["deleted_at"] is not None) != deleted:
        raise HTTPException(404, "Item not found")
    return row


def list_items(conn: sqlite3.Connection, list_id: str) -> list[dict]:
    rows = conn.execute(ITEM_SELECT + " WHERE i.list_id = ? AND i.deleted_at IS NULL ORDER BY i.id", (list_id,))
    return [item_out(r) for r in rows]


def merge_into_open_item(conn: sqlite3.Connection, list_id: str, author_id: int, name: str,
                         quantity: int, unit: str, urgent: bool) -> Optional[int]:
    """Add the quantity to the author's item to buy with the same name and unit; its id, or None."""
    key = name.casefold()
    rows = conn.execute("SELECT id, name, quantity FROM items WHERE list_id = ? AND author_id = ? "
                        "AND unit = ? AND bought = 0 AND unavailable = 0 AND deleted_at IS NULL",
                        (list_id, author_id, unit)).fetchall()
    for row in rows:
        if row["name"].casefold() == key:
            conn.execute("UPDATE items SET quantity = ?, urgent = MAX(urgent, ?) WHERE id = ?",
                         (min(row["quantity"] + quantity, MAX_QUANTITY), int(urgent), row["id"]))
            return row["id"]
    return None


def add_or_merge(conn: sqlite3.Connection, list_id: str, author_id: int,
                 name: str, quantity: int, note: Optional[str],
                 category: str = "Other", price: Optional[int] = None,
                 unit: str = "pcs", urgent: bool = False) -> tuple[int, bool]:
    """Add an item, or merge it into the author's item to buy with the same name and unit.

    Returns the item id and whether a new item was created.
    """
    item_id = merge_into_open_item(conn, list_id, author_id, name, quantity, unit, urgent)
    if item_id is not None:
        return item_id, False
    cur = conn.execute("INSERT INTO items (list_id, name, quantity, note, author_id, created_at, "
                       "category, price, unit, urgent) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (list_id, name, quantity, note, author_id, now(), category, price, unit, int(urgent)))
    return cur.lastrowid, True


def trip_out(conn: sqlite3.Connection, trip: sqlite3.Row) -> dict:
    rows = conn.execute("SELECT t.id, t.name, t.quantity, t.note, u.name AS author_name, t.category, t.price, t.unit "
                        "FROM trip_items t JOIN users u ON u.id = t.author_id "
                        "WHERE t.trip_id = ? ORDER BY t.id", (trip["id"],))
    items = [dict(r) for r in rows]
    for item in items:
        comments = conn.execute("SELECT c.text, u.name AS author_name FROM trip_comments c "
                                "JOIN users u ON u.id = c.author_id WHERE c.trip_item_id = ? ORDER BY c.id",
                                (item.pop("id"),))
        item["comments"] = [dict(c) for c in comments]
    total = sum(i["price"] * i["quantity"] for i in items if i["price"] is not None)
    return {"id": trip["id"], "finished_at": trip["finished_at"], "total": total, "items": items}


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
    lst = require_open(load_list(conn, list_id))
    if lst["owner_id"] != user["id"]:
        with conn:
            cur = conn.execute("INSERT OR IGNORE INTO list_members (list_id, user_id) VALUES (?, ?)",
                               (list_id, user["id"]))
            if cur.rowcount:
                log(conn, list_id, user, "member_joined")
    return lst


@app.get("/api/lists/{list_id}")
def get_list(list_id: str, user: dict = Depends(current_user),
             conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    return list_with_members(conn, list_id)


# US-08 budget, US-09 title, US-12 archive

@app.patch("/api/lists/{list_id}")
def update_list(list_id: str, body: ListUpdate, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    lst = require_list(conn, list_id, user)
    require_shopper(lst, user)
    changes = body.model_dump(exclude_unset=True)
    for field in ("title", "archived"):
        if field in changes and changes[field] is None:
            raise HTTPException(422, f"{field} cannot be null")
    if "archived" in changes:
        changes["archived"] = int(changes["archived"])
    if changes:
        assignments = ", ".join(f"{field} = ?" for field in changes)  # fields come from ListUpdate only
        with conn:
            conn.execute(f"UPDATE lists SET {assignments} WHERE id = ?", (*changes.values(), list_id))
            if changes.get("title", lst["title"]) != lst["title"]:
                log(conn, list_id, user, "list_renamed", changes["title"])
            if bool(changes.get("archived", lst["archived"])) != lst["archived"]:
                log(conn, list_id, user, "list_archived" if changes["archived"] else "list_restored")
    return list_with_members(conn, list_id)


# US-09 Members, US-13 helpers

def load_member(conn: sqlite3.Connection, list_id: str, user_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT u.id, u.name, m.role FROM list_members m JOIN users u ON u.id = m.user_id "
                       "WHERE m.list_id = ? AND m.user_id = ?", (list_id, user_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Not a member of this list")
    return row


@app.put("/api/lists/{list_id}/members/{user_id}/role")
def set_role(list_id: str, user_id: int, body: RoleUpdate, user: dict = Depends(current_user),
             conn: sqlite3.Connection = Depends(db)):
    require_shopper(require_list(conn, list_id, user), user)
    load_member(conn, list_id, user_id)
    with conn:
        conn.execute("UPDATE list_members SET role = ? WHERE list_id = ? AND user_id = ?",
                     (body.role, list_id, user_id))
    return list_with_members(conn, list_id)


@app.delete("/api/lists/{list_id}/members/{user_id}", status_code=204)
def remove_member(list_id: str, user_id: int, user: dict = Depends(current_user),
                  conn: sqlite3.Connection = Depends(db)):
    require_shopper(require_list(conn, list_id, user), user)
    member = load_member(conn, list_id, user_id)
    with conn:
        conn.execute("DELETE FROM list_members WHERE list_id = ? AND user_id = ?", (list_id, user_id))
        log(conn, list_id, user, "member_removed", member["name"])
    return Response(status_code=204)


@app.post("/api/lists/{list_id}/leave", status_code=204)
def leave_list(list_id: str, user: dict = Depends(current_user),
               conn: sqlite3.Connection = Depends(db)):
    lst = require_list(conn, list_id, user)
    if lst["owner_id"] == user["id"]:
        raise HTTPException(409, "The shopper cannot leave the list")
    with conn:
        conn.execute("DELETE FROM list_members WHERE list_id = ? AND user_id = ?", (list_id, user["id"]))
        log(conn, list_id, user, "member_left")
    return Response(status_code=204)


# US-10 Hand over the shopper role

@app.put("/api/lists/{list_id}/owner")
def hand_over(list_id: str, body: NewOwner, user: dict = Depends(current_user),
              conn: sqlite3.Connection = Depends(db)):
    lst = require_list(conn, list_id, user)
    require_shopper(lst, user)
    member = conn.execute("SELECT u.name FROM list_members m JOIN users u ON u.id = m.user_id "
                          "WHERE m.list_id = ? AND m.user_id = ?",
                          (list_id, body.user_id)).fetchone()
    if member is None:
        raise HTTPException(422, "The new shopper must be a member of the list")
    with conn:
        conn.execute("DELETE FROM list_members WHERE list_id = ? AND user_id = ?", (list_id, body.user_id))
        conn.execute("INSERT INTO list_members (list_id, user_id) VALUES (?, ?)", (list_id, lst["owner_id"]))
        conn.execute("UPDATE lists SET owner_id = ? WHERE id = ?", (body.user_id, list_id))
        log(conn, list_id, user, "shopper_changed", member["name"])
    return list_with_members(conn, list_id)


# US-02 Items, US-06 merging

@app.get("/api/lists/{list_id}/items")
def get_items(list_id: str, user: dict = Depends(current_user),
              conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    return list_items(conn, list_id)


@app.post("/api/lists/{list_id}/items", status_code=201)
def add_item(list_id: str, body: NewItem, response: Response,
             user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    require_open(require_list(conn, list_id, user))
    with conn:
        item_id, created = add_or_merge(conn, list_id, user["id"], body.name, body.quantity, body.note,
                                        body.category, body.price, body.unit, body.urgent)
        item = load_item(conn, item_id)
        log(conn, list_id, user, "item_added", item["name"])
    if not created:
        response.status_code = 200
    return item_out(item)


# US-03 Edit and delete your own items

def require_author(conn: sqlite3.Connection, item_id: int, user: dict) -> sqlite3.Row:
    item = load_item(conn, item_id)
    lst = require_list(conn, item["list_id"], user)
    if item["author_id"] != user["id"]:
        raise HTTPException(403, "Only the author can change this item")
    require_open(lst)
    return item


@app.patch("/api/items/{item_id}")
def update_item(item_id: int, body: ItemUpdate, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    require_author(conn, item_id, user)
    changes = body.model_dump(exclude_unset=True)
    for field in ("name", "quantity", "category", "unit", "urgent"):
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
    item = require_author(conn, item_id, user)
    with conn:
        conn.execute("UPDATE items SET deleted_at = ? WHERE id = ?", (now(), item_id))
        log(conn, item["list_id"], user, "item_deleted", item["name"])
    return Response(status_code=204)


# US-17 Restore deleted items

@app.get("/api/lists/{list_id}/deleted")
def get_deleted(list_id: str, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    rows = conn.execute(ITEM_SELECT + " WHERE i.list_id = ? AND i.deleted_at IS NOT NULL "
                        "ORDER BY i.deleted_at DESC, i.id DESC", (list_id,))
    return [item_out(r) for r in rows]


@app.post("/api/items/{item_id}/restore")
def restore_item(item_id: int, user: dict = Depends(current_user),
                 conn: sqlite3.Connection = Depends(db)):
    item = load_item(conn, item_id, deleted=True)
    lst = require_list(conn, item["list_id"], user)
    if item["author_id"] != user["id"]:
        raise HTTPException(403, "Only the author can restore this item")
    require_open(lst)
    with conn:
        merged_id = merge_into_open_item(conn, lst["id"], user["id"], item["name"], item["quantity"],
                                         item["unit"], bool(item["urgent"]))
        if merged_id is None:
            conn.execute("UPDATE items SET deleted_at = NULL, bought = 0, unavailable = 0 WHERE id = ?",
                         (item_id,))
        else:
            conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        log(conn, lst["id"], user, "item_restored", item["name"])
    return item_out(load_item(conn, merged_id or item_id))


# US-04 and US-15: the shopper and helpers mark items as bought or not available

def require_buyer_of_item(conn: sqlite3.Connection, item_id: int, user: dict) -> sqlite3.Row:
    item = load_item(conn, item_id)
    lst = require_list(conn, item["list_id"], user)
    require_buyer(conn, lst, user)
    require_open(lst)
    return item


@app.put("/api/items/{item_id}/bought")
def set_bought(item_id: int, body: BoughtUpdate, user: dict = Depends(current_user),
               conn: sqlite3.Connection = Depends(db)):
    item = require_buyer_of_item(conn, item_id, user)
    if bool(item["bought"]) != body.bought:
        with conn:
            if body.bought:
                conn.execute("UPDATE items SET bought = 1, unavailable = 0 WHERE id = ?", (item_id,))
            else:
                conn.execute("UPDATE items SET bought = 0 WHERE id = ?", (item_id,))
            log(conn, item["list_id"], user, "item_bought" if body.bought else "item_unbought", item["name"])
    return item_out(load_item(conn, item_id))


@app.put("/api/items/{item_id}/unavailable")
def set_unavailable(item_id: int, body: UnavailableUpdate, user: dict = Depends(current_user),
                    conn: sqlite3.Connection = Depends(db)):
    item = require_buyer_of_item(conn, item_id, user)
    if bool(item["unavailable"]) != body.unavailable:
        with conn:
            if body.unavailable:
                conn.execute("UPDATE items SET unavailable = 1, bought = 0 WHERE id = ?", (item_id,))
            else:
                conn.execute("UPDATE items SET unavailable = 0 WHERE id = ?", (item_id,))
            log(conn, item["list_id"], user,
                "item_unavailable" if body.unavailable else "item_available", item["name"])
    return item_out(load_item(conn, item_id))


# US-16 Comments

COMMENT_SELECT = ("SELECT c.id, c.text, c.author_id, u.name AS author_name, c.created_at "
                  "FROM comments c JOIN users u ON u.id = c.author_id")


@app.get("/api/items/{item_id}/comments")
def get_comments(item_id: int, user: dict = Depends(current_user),
                 conn: sqlite3.Connection = Depends(db)):
    require_list(conn, load_item(conn, item_id)["list_id"], user)
    return [dict(r) for r in conn.execute(COMMENT_SELECT + " WHERE c.item_id = ? ORDER BY c.id", (item_id,))]


@app.post("/api/items/{item_id}/comments", status_code=201)
def add_comment(item_id: int, body: NewComment, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    require_open(require_list(conn, load_item(conn, item_id)["list_id"], user))
    with conn:
        cur = conn.execute("INSERT INTO comments (item_id, author_id, text, created_at) VALUES (?, ?, ?, ?)",
                           (item_id, user["id"], body.text, now()))
    return dict(conn.execute(COMMENT_SELECT + " WHERE c.id = ?", (cur.lastrowid,)).fetchone())


# US-05 Finish a shopping trip

@app.post("/api/lists/{list_id}/trips", status_code=201)
def finish_trip(list_id: str, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    lst = require_list(conn, list_id, user)
    require_buyer(conn, lst, user)
    require_open(lst)
    bought = conn.execute("SELECT id, name, quantity, note, author_id, category, price, unit FROM items "
                          "WHERE list_id = ? AND bought = 1 AND deleted_at IS NULL ORDER BY id", (list_id,)).fetchall()
    if not bought:
        raise HTTPException(409, "Nothing is bought yet")
    with conn:
        cur = conn.execute("INSERT INTO trips (list_id, finished_at) VALUES (?, ?)", (list_id, now()))
        trip_id = cur.lastrowid
        for r in bought:
            cur = conn.execute("INSERT INTO trip_items (trip_id, name, quantity, note, author_id, category, "
                               "price, unit) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                               (trip_id, r["name"], r["quantity"], r["note"], r["author_id"],
                                r["category"], r["price"], r["unit"]))
            conn.execute("INSERT INTO trip_comments (trip_item_id, author_id, text) "
                         "SELECT ?, author_id, text FROM comments WHERE item_id = ? ORDER BY id",
                         (cur.lastrowid, r["id"]))
            conn.execute("DELETE FROM items WHERE id = ?", (r["id"],))
        conn.execute("UPDATE items SET unavailable = 0 WHERE list_id = ?", (list_id,))
        log(conn, list_id, user, "trip_finished", ", ".join(r["name"] for r in bought))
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
    require_open(require_list(conn, trip["list_id"], user))
    rows = conn.execute("SELECT name, quantity, note, category, price, unit FROM trip_items "
                        "WHERE trip_id = ? ORDER BY id", (trip_id,)).fetchall()
    with conn:
        for r in rows:
            add_or_merge(conn, trip["list_id"], user["id"], r["name"], r["quantity"], r["note"],
                         r["category"], r["price"], r["unit"])
        log(conn, trip["list_id"], user, "trip_readded", ", ".join(r["name"] for r in rows))
    return list_items(conn, trip["list_id"])


# US-08 Summary

@app.get("/api/lists/{list_id}/summary")
def get_summary(list_id: str, user: dict = Depends(current_user),
                conn: sqlite3.Connection = Depends(db)):
    lst = require_list(conn, list_id, user)
    to_buy = bought = unpriced = urgent = 0
    for item in list_items(conn, list_id):
        if item["unavailable"]:
            continue
        if item["urgent"] and not item["bought"]:
            urgent += 1
        if item["price"] is None:
            unpriced += 1
        elif item["bought"]:
            bought += item["price"] * item["quantity"]
        else:
            to_buy += item["price"] * item["quantity"]
    budget = lst["budget"]
    return {"to_buy": to_buy, "bought": bought, "unpriced": unpriced, "budget": budget,
            "over_budget": budget is not None and to_buy + bought > budget, "urgent": urgent}


# US-11 Often bought

@app.get("/api/lists/{list_id}/frequent")
def get_frequent(list_id: str, user: dict = Depends(current_user),
                 conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    rows = conn.execute("SELECT t.id AS trip_id, i.name, i.quantity, i.unit FROM trips t "
                        "JOIN trip_items i ON i.trip_id = t.id "
                        "WHERE t.list_id = ? ORDER BY t.id DESC, i.id", (list_id,))
    entries: dict[tuple, dict] = {}
    for r in rows:
        entry = entries.setdefault((r["name"].casefold(), r["unit"]),
                                   {"name": r["name"], "unit": r["unit"], "trips": set(), "quantity": 0})
        entry["trips"].add(r["trip_id"])
        entry["quantity"] += r["quantity"]
    result = [{**e, "trips": len(e["trips"])} for e in entries.values()]
    result.sort(key=lambda e: (-e["trips"], -e["quantity"], e["name"].casefold(), e["unit"]))
    return result[:5]


# US-18 Templates

def template_out(conn: sqlite3.Connection, template: sqlite3.Row) -> dict:
    rows = conn.execute("SELECT name, quantity, unit, note, category, price FROM template_items "
                        "WHERE template_id = ? ORDER BY id", (template["id"],))
    return {"id": template["id"], "name": template["name"], "items": [dict(r) for r in rows]}


def load_template(conn: sqlite3.Connection, template_id: int, user: dict) -> sqlite3.Row:
    """Templates are private: someone else's template is as unknown as a missing one."""
    row = conn.execute("SELECT * FROM templates WHERE id = ? AND user_id = ?",
                       (template_id, user["id"])).fetchone()
    if row is None:
        raise HTTPException(404, "Template not found")
    return row


@app.post("/api/lists/{list_id}/templates", status_code=201)
def save_template(list_id: str, body: NewTemplate, user: dict = Depends(current_user),
                  conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    to_buy = [i for i in list_items(conn, list_id) if not i["bought"] and not i["unavailable"]]
    if not to_buy:
        raise HTTPException(409, "Nothing to buy in this list")
    with conn:
        template_id = conn.execute("INSERT INTO templates (user_id, name) VALUES (?, ?)",
                                   (user["id"], body.name)).lastrowid
        conn.executemany("INSERT INTO template_items (template_id, name, quantity, unit, note, category, price) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)",
                         [(template_id, i["name"], i["quantity"], i["unit"], i["note"], i["category"], i["price"])
                          for i in to_buy])
    return template_out(conn, load_template(conn, template_id, user))


@app.get("/api/templates")
def get_templates(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(db)):
    rows = conn.execute("SELECT * FROM templates WHERE user_id = ? ORDER BY id", (user["id"],)).fetchall()
    return [template_out(conn, r) for r in rows]


@app.post("/api/lists/{list_id}/templates/{template_id}/use")
def use_template(list_id: str, template_id: int, user: dict = Depends(current_user),
                 conn: sqlite3.Connection = Depends(db)):
    lst = require_list(conn, list_id, user)
    template = template_out(conn, load_template(conn, template_id, user))
    require_open(lst)
    with conn:
        for i in template["items"]:
            add_or_merge(conn, list_id, user["id"], i["name"], i["quantity"], i["note"],
                         i["category"], i["price"], i["unit"])
        log(conn, list_id, user, "template_used", template["name"])
    return list_items(conn, list_id)


@app.delete("/api/templates/{template_id}", status_code=204)
def delete_template(template_id: int, user: dict = Depends(current_user),
                    conn: sqlite3.Connection = Depends(db)):
    load_template(conn, template_id, user)
    with conn:
        conn.execute("DELETE FROM templates WHERE id = ?", (template_id,))
    return Response(status_code=204)


# US-20 Activity

@app.get("/api/lists/{list_id}/activity")
def get_activity(list_id: str, user: dict = Depends(current_user),
                 conn: sqlite3.Connection = Depends(db)):
    require_list(conn, list_id, user)
    rows = conn.execute("SELECT a.id, a.at, u.name AS user_name, a.action, a.subject FROM activity a "
                        "JOIN users u ON u.id = a.user_id WHERE a.list_id = ? ORDER BY a.id DESC LIMIT ?",
                        (list_id, ACTIVITY_LIMIT))
    return [dict(r) for r in rows]


# UI

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
