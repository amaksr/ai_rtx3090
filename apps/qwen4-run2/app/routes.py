"""API routes. Paths are relative to the /api prefix: @router.post("/users") serves POST /api/users.

All backend code of the family shopping list lives here (research.md D6): the SQLite
schema helper, the shared request helpers and every /api route of US-01..US-20.
"""

import json
import secrets
import sqlite3
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StrictBool, StrictInt, field_validator

from app.db import get_db

router = APIRouter(prefix="/api")

# ---------------------------------------------------------------------------
# Schema (data-model.md): created once at startup by app/main.py's lifespan.
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  token TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS lists (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  owner_id INTEGER NOT NULL REFERENCES users(id),
  budget INTEGER,
  archived INTEGER NOT NULL DEFAULT 0,
  created TEXT
);

CREATE TABLE IF NOT EXISTS list_members (
  list_id TEXT NOT NULL REFERENCES lists(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  role TEXT NOT NULL,
  seq INTEGER NOT NULL,
  PRIMARY KEY (list_id, user_id)
);

CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  list_id TEXT NOT NULL REFERENCES lists(id),
  author_id INTEGER NOT NULL REFERENCES users(id),
  name TEXT NOT NULL,
  quantity INTEGER NOT NULL DEFAULT 1,
  note TEXT,
  category TEXT NOT NULL DEFAULT 'Other',
  unit TEXT NOT NULL DEFAULT 'pcs',
  price INTEGER,
  bought INTEGER NOT NULL DEFAULT 0,
  unavailable INTEGER NOT NULL DEFAULT 0,
  urgent INTEGER NOT NULL DEFAULT 0,
  created TEXT,
  deleted_at TEXT
);

CREATE TABLE IF NOT EXISTS comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_id INTEGER NOT NULL REFERENCES items(id),
  author_id INTEGER NOT NULL REFERENCES users(id),
  text TEXT NOT NULL,
  created TEXT
);

CREATE TABLE IF NOT EXISTS trips (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  list_id TEXT NOT NULL REFERENCES lists(id),
  finished_at TEXT NOT NULL,
  created TEXT
);

CREATE TABLE IF NOT EXISTS trip_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  trip_id INTEGER NOT NULL REFERENCES trips(id),
  name TEXT NOT NULL,
  quantity INTEGER NOT NULL,
  note TEXT,
  author_name TEXT NOT NULL,
  category TEXT NOT NULL,
  unit TEXT NOT NULL,
  price INTEGER,
  comments_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS templates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  name TEXT NOT NULL,
  created TEXT
);

CREATE TABLE IF NOT EXISTS template_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  template_id INTEGER NOT NULL REFERENCES templates(id),
  name TEXT NOT NULL,
  quantity INTEGER NOT NULL,
  unit TEXT NOT NULL,
  note TEXT,
  category TEXT NOT NULL,
  price INTEGER
);

CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  list_id TEXT NOT NULL REFERENCES lists(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  action TEXT NOT NULL,
  subject TEXT,
  at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS items_list ON items(list_id, deleted_at);
CREATE INDEX IF NOT EXISTS comments_item ON comments(item_id);
CREATE INDEX IF NOT EXISTS trip_items_trip ON trip_items(trip_id);
CREATE INDEX IF NOT EXISTS template_items_template ON template_items(template_id);
CREATE INDEX IF NOT EXISTS activity_list ON activity(list_id, id);
"""


def init_db() -> None:
    """Create every table and index if they do not exist (call once at startup)."""
    conn = get_db()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Shared helpers (research.md D1-D5, D9).
# ---------------------------------------------------------------------------

CATEGORIES = ("Produce", "Dairy", "Bakery", "Meat", "Household", "Other")
UNITS = ("pcs", "kg", "l", "pack")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def db() -> sqlite3.Connection:
    """A per-request connection with explicit transaction control (research.md D12)."""
    conn = get_db()
    conn.isolation_level = None  # autocommit; multi-statement writes use BEGIN IMMEDIATE
    return conn


def new_user_token() -> str:
    return secrets.token_urlsafe(16)  # >= 16 URL-safe characters


def new_list_id(conn: sqlite3.Connection) -> str:
    while True:
        candidate = secrets.token_urlsafe(8)  # >= 8 URL-safe characters
        exists = conn.execute("SELECT 1 FROM lists WHERE id = ?", (candidate,)).fetchone()
        if exists is None:
            return candidate


def current_user(authorization: Optional[str] = Header(default=None)) -> dict:
    """The Bearer-token dependency used by every route except POST /api/users."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid token")
    token = authorization[len("Bearer "):].strip()
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM users WHERE token = ?", (token,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=401, detail="Unknown token")
    return {"id": row["id"], "name": row["name"], "token": token}


def get_list_row(conn: sqlite3.Connection, list_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT lists.*, users.name AS owner_name FROM lists "
        "JOIN users ON users.id = lists.owner_id WHERE lists.id = ?",
        (list_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Unknown list")
    return row


def member_row(conn: sqlite3.Connection, list_id: str, user_id: int) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM list_members WHERE list_id = ? AND user_id = ?", (list_id, user_id)
    ).fetchone()


def require_member(conn: sqlite3.Connection, list_id: str, user: dict) -> sqlite3.Row:
    """Shopper or member may access the list's data: unknown list 404, outsider 403."""
    row = get_list_row(conn, list_id)
    if row["owner_id"] == user["id"] or member_row(conn, list_id, user["id"]) is not None:
        return row
    raise HTTPException(status_code=403, detail="Not a member of this list")


def require_shopper(conn: sqlite3.Connection, list_id: str, user: dict) -> sqlite3.Row:
    """Only the shopper (owner) may administer the list."""
    row = get_list_row(conn, list_id)
    if row["owner_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Only the shopper may do this")
    return row


def require_shopper_or_helper(conn: sqlite3.Connection, list_id: str, user: dict) -> sqlite3.Row:
    """Shopper or helper (US-13): marks items bought, finishes trips, flags unavailable."""
    row = get_list_row(conn, list_id)
    if row["owner_id"] == user["id"]:
        return row
    membership = member_row(conn, list_id, user["id"])
    if membership is not None and membership["role"] == "helper":
        return row
    raise HTTPException(status_code=403, detail="Only the shopper or a helper may do this")


def require_list_member(conn: sqlite3.Connection, list_id: str, user: dict) -> sqlite3.Row:
    """Any item-level write on a list the user is not part of is refused."""
    row = get_list_row(conn, list_id)
    if row["owner_id"] == user["id"] or member_row(conn, list_id, user["id"]) is not None:
        return row
    raise HTTPException(status_code=403, detail="Not a member of this list")


def ensure_not_archived(conn: sqlite3.Connection, list_id: str) -> None:
    """Every write path on a list's data calls this first: archived lists are read-only."""
    row = conn.execute("SELECT archived FROM lists WHERE id = ?", (list_id,)).fetchone()
    if row is not None and row["archived"]:
        raise HTTPException(status_code=409, detail="This list is archived")


def log_activity(
    conn: sqlite3.Connection, list_id: str, user_id: int, action: str, subject: Optional[str]
) -> None:
    conn.execute(
        "INSERT INTO activity (list_id, user_id, action, subject, at) VALUES (?, ?, ?, ?, ?)",
        (list_id, user_id, action, subject, utc_now()),
    )


def list_payload(conn: sqlite3.Connection, row: sqlite3.Row, with_members: bool = False) -> dict:
    out = {
        "id": row["id"],
        "title": row["title"],
        "owner_id": row["owner_id"],
        "owner_name": row["owner_name"],
        "budget": row["budget"],
        "archived": bool(row["archived"]),
    }
    if with_members:
        members = [
            {"id": row["owner_id"], "name": row["owner_name"], "role": "shopper"}
        ]
        rows = conn.execute(
            "SELECT list_members.user_id, list_members.role, users.name FROM list_members "
            "JOIN users ON users.id = list_members.user_id "
            "WHERE list_members.list_id = ? ORDER BY list_members.seq",
            (row["id"],),
        ).fetchall()
        for member in rows:
            members.append(
                {"id": member["user_id"], "name": member["name"], "role": member["role"]}
            )
        out["members"] = members
    return out


def item_row(conn: sqlite3.Connection, item_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT items.*, users.name AS author_name FROM items "
        "JOIN users ON users.id = items.author_id WHERE items.id = ?",
        (item_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Unknown item")
    return row


def live_item_rows(conn: sqlite3.Connection, list_id: str) -> list:
    return conn.execute(
        "SELECT items.*, users.name AS author_name FROM items "
        "JOIN users ON users.id = items.author_id "
        "WHERE items.list_id = ? AND items.deleted_at IS NULL ORDER BY items.id",
        (list_id,),
    ).fetchall()


def item_payload(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    comments = conn.execute(
        "SELECT COUNT(*) FROM comments WHERE item_id = ?", (row["id"],)
    ).fetchone()[0]
    return {
        "id": row["id"],
        "name": row["name"],
        "quantity": row["quantity"],
        "note": row["note"],
        "author_id": row["author_id"],
        "author_name": row["author_name"],
        "created_at": row["created"],
        "category": row["category"],
        "unit": row["unit"],
        "price": row["price"],
        "bought": bool(row["bought"]),
        "unavailable": bool(row["unavailable"]),
        "urgent": bool(row["urgent"]),
        "comments": comments,
    }


def trip_item_payload(row: sqlite3.Row) -> dict:
    return {
        "name": row["name"],
        "quantity": row["quantity"],
        "note": row["note"],
        "author_name": row["author_name"],
        "category": row["category"],
        "unit": row["unit"],
        "price": row["price"],
        "comments": json.loads(row["comments_json"] or "[]"),
    }


def trip_payload(conn: sqlite3.Connection, trip: sqlite3.Row) -> dict:
    items = conn.execute(
        "SELECT * FROM trip_items WHERE trip_id = ? ORDER BY id", (trip["id"],)
    ).fetchall()
    total = sum((item["price"] or 0) * item["quantity"] for item in items)
    return {
        "id": trip["id"],
        "finished_at": trip["finished_at"],
        "total": total,
        "items": [trip_item_payload(item) for item in items],
    }


def template_payload(conn: sqlite3.Connection, template: sqlite3.Row) -> dict:
    items = conn.execute(
        "SELECT name, quantity, unit, note, category, price FROM template_items "
        "WHERE template_id = ? ORDER BY id",
        (template["id"],),
    ).fetchall()
    return {
        "id": template["id"],
        "name": template["name"],
        "items": [dict(item) for item in items],
    }


def merge_or_create_item(
    conn: sqlite3.Connection,
    list_id: str,
    author_id: int,
    name: str,
    quantity: int,
    note: Optional[str],
    category: str,
    unit: str,
    price: Optional[int],
    urgent: bool,
) -> tuple[dict, int]:
    """The shared merge rule (US-06, US-14, US-17, US-18, US-19).

    A repeated request of the same author becomes one line: same list, live, not
    bought, not unavailable, same name (case-insensitive after trim) and same unit.
    Quantities are summed capped at 99; note, category and price stay unchanged;
    the result is urgent if either side was. Returns (payload, 200) when merged or
    (payload, 201) when a new item was created. Activity logging is left to the
    callers: a direct request logs item_added, while re-add and template use log
    only their own entry (US-20).
    """
    existing = conn.execute(
        "SELECT items.*, users.name AS author_name FROM items "
        "JOIN users ON users.id = items.author_id "
        "WHERE items.list_id = ? AND items.author_id = ? AND items.deleted_at IS NULL "
        "AND items.bought = 0 AND items.unavailable = 0 AND items.unit = ? "
        "AND lower(items.name) = lower(?) ORDER BY items.id LIMIT 1",
        (list_id, author_id, unit, name),
    ).fetchone()
    if existing is not None:
        merged_quantity = min(99, existing["quantity"] + quantity)
        merged_urgent = 1 if (existing["urgent"] or urgent) else 0
        conn.execute(
            "UPDATE items SET quantity = ?, urgent = ? WHERE id = ?",
            (merged_quantity, merged_urgent, existing["id"]),
        )
        return item_payload(conn, item_row(conn, existing["id"])), 200
    conn.execute(
        "INSERT INTO items (list_id, author_id, name, quantity, note, category, unit, price, "
        "bought, unavailable, urgent, created, deleted_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, NULL)",
        (
            list_id,
            author_id,
            name,
            quantity,
            note,
            category,
            unit,
            price,
            1 if urgent else 0,
            utc_now(),
        ),
    )
    row = item_row(conn, conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
    return item_payload(conn, row), 201


# ---------------------------------------------------------------------------
# Request models (research.md D1): pydantic 2; invalid input -> 422.
# ---------------------------------------------------------------------------


def _trimmed(value: str, field: str, low: int, high: int) -> str:
    trimmed = value.strip()
    if len(trimmed) < low or len(trimmed) > high:
        raise ValueError(f"{field} must be {low} to {high} characters after trimming")
    return trimmed


class UserBody(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        return _trimmed(value, "name", 1, 40)


class TitleBody(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        return _trimmed(value, "title", 1, 60)


class ItemBody(BaseModel):
    name: str
    quantity: StrictInt = 1
    note: Optional[str] = None
    category: str = "Other"
    unit: str = "pcs"
    price: Optional[StrictInt] = None
    urgent: StrictBool = False

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        return _trimmed(value, "name", 1, 100)

    @field_validator("quantity")
    @classmethod
    def check_quantity(cls, value: int) -> int:
        if value < 1 or value > 99:
            raise ValueError("quantity must be from 1 to 99")
        return value

    @field_validator("note")
    @classmethod
    def check_note(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and len(value) > 200:
            raise ValueError("note must be at most 200 characters")
        return value

    @field_validator("category")
    @classmethod
    def check_category(cls, value: str) -> str:
        if value not in CATEGORIES:
            raise ValueError("category must be one of " + ", ".join(CATEGORIES))
        return value

    @field_validator("unit")
    @classmethod
    def check_unit(cls, value: str) -> str:
        if value not in UNITS:
            raise ValueError("unit must be one of " + ", ".join(UNITS))
        return value

    @field_validator("price")
    @classmethod
    def check_price(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and (value < 0 or value > 100000):
            raise ValueError("price must be from 0 to 100000")
        return value


class ItemPatch(BaseModel):
    """PATCH /api/items/{id}: fields not in the body stay unchanged (model_fields_set)."""

    name: Optional[str] = None
    quantity: Optional[StrictInt] = None
    note: Optional[str] = None
    category: Optional[str] = None
    unit: Optional[str] = None
    price: Optional[StrictInt] = None
    urgent: Optional[StrictBool] = None

    @field_validator("name")
    @classmethod
    def check_name(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("name must not be null")
        return _trimmed(value, "name", 1, 100)

    @field_validator("quantity")
    @classmethod
    def check_quantity(cls, value: Optional[int]) -> int:
        if value is None:
            raise ValueError("quantity must not be null")
        if value < 1 or value > 99:
            raise ValueError("quantity must be from 1 to 99")
        return value

    @field_validator("note")
    @classmethod
    def check_note(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and len(value) > 200:
            raise ValueError("note must be at most 200 characters")
        return value

    @field_validator("category")
    @classmethod
    def check_category(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("category must not be null")
        if value not in CATEGORIES:
            raise ValueError("category must be one of " + ", ".join(CATEGORIES))
        return value

    @field_validator("unit")
    @classmethod
    def check_unit(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("unit must not be null")
        if value not in UNITS:
            raise ValueError("unit must be one of " + ", ".join(UNITS))
        return value

    @field_validator("price")
    @classmethod
    def check_price(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and (value < 0 or value > 100000):
            raise ValueError("price must be from 0 to 100000")
        return value

    @field_validator("urgent")
    @classmethod
    def check_urgent(cls, value: Optional[bool]) -> bool:
        if value is None:
            raise ValueError("urgent must be a boolean")
        return value


class BoughtBody(BaseModel):
    bought: StrictBool


class UnavailableBody(BaseModel):
    unavailable: StrictBool


class TextBody(BaseModel):
    text: str

    @field_validator("text")
    @classmethod
    def check_text(cls, value: str) -> str:
        return _trimmed(value, "text", 1, 300)


class ListPatch(BaseModel):
    """PATCH /api/lists/{id}: any of title, budget (null clears), archived."""

    title: Optional[str] = None
    budget: Optional[StrictInt] = None
    archived: Optional[StrictBool] = None

    @field_validator("title")
    @classmethod
    def check_title(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("title must not be null")
        return _trimmed(value, "title", 1, 60)

    @field_validator("budget")
    @classmethod
    def check_budget(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and (value < 1 or value > 10000000):
            raise ValueError("budget must be from 1 to 10000000")
        return value

    @field_validator("archived")
    @classmethod
    def check_archived(cls, value: Optional[bool]) -> bool:
        if value is None:
            raise ValueError("archived must be a boolean")
        return value


class OwnerBody(BaseModel):
    user_id: StrictInt


class RoleBody(BaseModel):
    role: Literal["helper", "member"]


class TemplateNameBody(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        return _trimmed(value, "name", 1, 60)


# ---------------------------------------------------------------------------
# Users (US-01)
# ---------------------------------------------------------------------------


@router.post("/users", status_code=201)
def create_user(body: UserBody):
    conn = db()
    try:
        token = new_user_token()
        cur = conn.execute(
            "INSERT INTO users (name, token) VALUES (?, ?)", (body.name, token)
        )
        return JSONResponse(
            {"id": cur.lastrowid, "name": body.name, "token": token}, status_code=201
        )
    finally:
        conn.close()


@router.get("/me")
def read_me(user: dict = Depends(current_user)):
    return {"id": user["id"], "name": user["name"]}


# ---------------------------------------------------------------------------
# Lists (US-01, US-09, US-10, US-12)
# ---------------------------------------------------------------------------


@router.post("/lists")
def create_list(body: TitleBody, user: dict = Depends(current_user)):
    conn = db()
    try:
        list_id = new_list_id(conn)
        conn.execute(
            "INSERT INTO lists (id, title, owner_id, budget, archived, created) "
            "VALUES (?, ?, ?, NULL, 0, ?)",
            (list_id, body.title, user["id"], utc_now()),
        )
        row = get_list_row(conn, list_id)
        return JSONResponse(list_payload(conn, row), status_code=201)
    finally:
        conn.close()


@router.get("/lists")
def read_lists(user: dict = Depends(current_user)):
    conn = db()
    try:
        rows = conn.execute(
            "SELECT lists.*, users.name AS owner_name FROM lists "
            "JOIN users ON users.id = lists.owner_id "
            "WHERE lists.owner_id = ? OR lists.id IN "
            "(SELECT list_id FROM list_members WHERE user_id = ?) "
            "ORDER BY lists.created, lists.rowid",
            (user["id"], user["id"]),
        ).fetchall()
        return [list_payload(conn, row) for row in rows]
    finally:
        conn.close()


@router.get("/lists/{list_id}")
def read_list(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = require_member(conn, list_id, user)
        return list_payload(conn, row, with_members=True)
    finally:
        conn.close()


@router.post("/lists/{list_id}/join")
def join_list(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = get_list_row(conn, list_id)  # unknown list: 404
        ensure_not_archived(conn, list_id)  # archived list: 409 (US-12)
        if row["owner_id"] != user["id"] and member_row(conn, list_id, user["id"]) is None:
            seq = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 FROM list_members WHERE list_id = ?",
                (list_id,),
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO list_members (list_id, user_id, role, seq) VALUES (?, ?, 'member', ?)",
                (list_id, user["id"], seq),
            )
            log_activity(conn, list_id, user["id"], "member_joined", None)
        # joining again or joining your own list: 200, nothing changes, no entry
        return list_payload(conn, get_list_row(conn, list_id), with_members=True)
    finally:
        conn.close()


@router.patch("/lists/{list_id}")
def patch_list(
    list_id: str, body: ListPatch, user: dict = Depends(current_user)
):
    conn = db()
    try:
        row = require_shopper(conn, list_id, user)  # only the shopper (403 otherwise)
        fields = body.model_fields_set
        # title and budget changes are gated by the read-only rule; the archive/restore
        # field itself is exempt so that restore works on an archived list (contracts/api.md).
        if row["archived"] and ({"title", "budget"} & fields):
            raise HTTPException(status_code=409, detail="This list is archived")
        if "title" in fields:
            conn.execute("UPDATE lists SET title = ? WHERE id = ?", (body.title, list_id))
            if body.title != row["title"]:
                log_activity(conn, list_id, user["id"], "list_renamed", body.title)
        if "budget" in fields:
            conn.execute("UPDATE lists SET budget = ? WHERE id = ?", (body.budget, list_id))
        if "archived" in fields:
            conn.execute(
                "UPDATE lists SET archived = ? WHERE id = ?", (1 if body.archived else 0, list_id)
            )
            if bool(row["archived"]) != body.archived:
                action = "list_archived" if body.archived else "list_restored"
                log_activity(conn, list_id, user["id"], action, None)
        return list_payload(conn, get_list_row(conn, list_id), with_members=True)
    finally:
        conn.close()


@router.delete("/lists/{list_id}/members/{user_id}")
def remove_member(list_id: str, user_id: int, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_shopper(conn, list_id, user)
        membership = member_row(conn, list_id, user_id)
        if membership is None:
            # not a member; the shopper is never a member row, so the shopper cannot
            # be removed this way either (US-09).
            raise HTTPException(status_code=404, detail="Not a member of this list")
        name = conn.execute("SELECT name FROM users WHERE id = ?", (user_id,)).fetchone()["name"]
        conn.execute(
            "DELETE FROM list_members WHERE list_id = ? AND user_id = ?", (list_id, user_id)
        )
        log_activity(conn, list_id, user["id"], "member_removed", name)
        return Response(status_code=204)
    finally:
        conn.close()


@router.post("/lists/{list_id}/leave")
def leave_list(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = get_list_row(conn, list_id)
        if row["owner_id"] == user["id"]:
            raise HTTPException(status_code=409, detail="The shopper cannot leave the list")
        membership = member_row(conn, list_id, user["id"])
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member of this list")
        conn.execute(
            "DELETE FROM list_members WHERE list_id = ? AND user_id = ?", (list_id, user["id"])
        )
        log_activity(conn, list_id, user["id"], "member_left", None)
        return Response(status_code=204)
    finally:
        conn.close()


@router.put("/lists/{list_id}/owner")
def hand_over(list_id: str, body: OwnerBody, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = require_shopper(conn, list_id, user)
        membership = member_row(conn, list_id, body.user_id)
        if membership is None:
            raise HTTPException(status_code=422, detail="The new shopper must be a member")
        new_owner = conn.execute(
            "SELECT * FROM users WHERE id = ?", (body.user_id,)
        ).fetchone()
        old_owner = conn.execute("SELECT * FROM users WHERE id = ?", (row["owner_id"],)).fetchone()
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "DELETE FROM list_members WHERE list_id = ? AND user_id = ?",
                (list_id, body.user_id),
            )
            seq = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 FROM list_members WHERE list_id = ?",
                (list_id,),
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO list_members (list_id, user_id, role, seq) VALUES (?, ?, 'member', ?)",
                (list_id, row["owner_id"], seq),
            )
            conn.execute("UPDATE lists SET owner_id = ? WHERE id = ?", (body.user_id, list_id))
            log_activity(conn, list_id, user["id"], "shopper_changed", new_owner["name"])
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        return list_payload(conn, get_list_row(conn, list_id), with_members=True)
    finally:
        conn.close()


@router.put("/lists/{list_id}/members/{user_id}/role")
def change_role(
    list_id: str, user_id: int, body: RoleBody, user: dict = Depends(current_user)
):
    conn = db()
    try:
        require_shopper(conn, list_id, user)
        membership = member_row(conn, list_id, user_id)
        if membership is None:
            # not in the list, or the shopper himself (US-13)
            raise HTTPException(status_code=404, detail="User is not a member of this list")
        conn.execute(
            "UPDATE list_members SET role = ? WHERE list_id = ? AND user_id = ?",
            (body.role, list_id, user_id),
        )
        return list_payload(conn, get_list_row(conn, list_id), with_members=True)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Items (US-02..US-04, US-06..US-08, US-14..US-17, US-19)
# ---------------------------------------------------------------------------


@router.get("/lists/{list_id}/items")
def read_items(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_member(conn, list_id, user)
        return [item_payload(conn, row) for row in live_item_rows(conn, list_id)]
    finally:
        conn.close()


@router.post("/lists/{list_id}/items")
def add_item(list_id: str, body: ItemBody, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_member(conn, list_id, user)
        ensure_not_archived(conn, list_id)
        payload, status = merge_or_create_item(
            conn,
            list_id,
            user["id"],
            body.name,
            body.quantity,
            body.note,
            body.category,
            body.unit,
            body.price,
            body.urgent,
        )
        log_activity(conn, list_id, user["id"], "item_added", payload["name"])
        return JSONResponse(payload, status_code=status)
    finally:
        conn.close()


@router.patch("/items/{item_id}")
def patch_item(item_id: int, body: ItemPatch, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = item_row(conn, item_id)  # unknown item: 404
        if row["deleted_at"] is not None:
            raise HTTPException(status_code=404, detail="This item is deleted")
        require_list_member(conn, row["list_id"], user)
        if row["author_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the author may change this item")
        ensure_not_archived(conn, row["list_id"])
        fields = body.model_fields_set
        sets = {
            "name": body.name,
            "quantity": body.quantity,
            "note": body.note,
            "category": body.category,
            "unit": body.unit,
            "price": body.price,
            "urgent": 1 if body.urgent else 0,
        }
        for field, value in sets.items():
            if field in fields:
                conn.execute(f"UPDATE items SET {field} = ? WHERE id = ?", (value, item_id))
        return item_payload(conn, item_row(conn, item_id))
    finally:
        conn.close()


@router.delete("/items/{item_id}")
def delete_item(item_id: int, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = item_row(conn, item_id)
        if row["deleted_at"] is not None:
            raise HTTPException(status_code=404, detail="This item is deleted")
        require_list_member(conn, row["list_id"], user)
        if row["author_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the author may delete this item")
        ensure_not_archived(conn, row["list_id"])
        conn.execute("UPDATE items SET deleted_at = ? WHERE id = ?", (utc_now(), item_id))
        log_activity(conn, row["list_id"], user["id"], "item_deleted", row["name"])
        return Response(status_code=204)
    finally:
        conn.close()


@router.put("/items/{item_id}/bought")
def set_bought(item_id: int, body: BoughtBody, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = item_row(conn, item_id)
        if row["deleted_at"] is not None:
            raise HTTPException(status_code=404, detail="This item is deleted")
        require_shopper_or_helper(conn, row["list_id"], user)
        ensure_not_archived(conn, row["list_id"])
        if bool(row["bought"]) != body.bought:
            # an item is never bought and unavailable at once (US-15)
            conn.execute(
                "UPDATE items SET bought = ?, unavailable = 0 WHERE id = ?",
                (1 if body.bought else 0, item_id),
            )
            action = "item_bought" if body.bought else "item_unbought"
            log_activity(conn, row["list_id"], user["id"], action, row["name"])
        # marking the same flag again changes nothing and logs nothing (US-20)
        return item_payload(conn, item_row(conn, item_id))
    finally:
        conn.close()


@router.put("/items/{item_id}/unavailable")
def set_unavailable(item_id: int, body: UnavailableBody, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = item_row(conn, item_id)
        if row["deleted_at"] is not None:
            raise HTTPException(status_code=404, detail="This item is deleted")
        require_shopper_or_helper(conn, row["list_id"], user)
        ensure_not_archived(conn, row["list_id"])
        if bool(row["unavailable"]) != body.unavailable:
            conn.execute(
                "UPDATE items SET unavailable = ?, bought = 0 WHERE id = ?",
                (1 if body.unavailable else 0, item_id),
            )
            action = "item_unavailable" if body.unavailable else "item_available"
            log_activity(conn, row["list_id"], user["id"], action, row["name"])
        return item_payload(conn, item_row(conn, item_id))
    finally:
        conn.close()


@router.get("/lists/{list_id}/deleted")
def read_deleted(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_member(conn, list_id, user)
        rows = conn.execute(
            "SELECT items.*, users.name AS author_name FROM items "
            "JOIN users ON users.id = items.author_id "
            "WHERE items.list_id = ? AND items.deleted_at IS NOT NULL "
            "ORDER BY items.deleted_at DESC, items.id DESC",
            (list_id,),
        ).fetchall()
        out = []
        for row in rows:
            payload = item_payload(conn, row)
            payload["deleted_at"] = row["deleted_at"]
            out.append(payload)
        return out
    finally:
        conn.close()


@router.post("/items/{item_id}/restore")
def restore_item(item_id: int, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = item_row(conn, item_id)
        if row["deleted_at"] is None:
            raise HTTPException(status_code=404, detail="This item is not deleted")
        require_list_member(conn, row["list_id"], user)
        if row["author_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the author may restore this item")
        ensure_not_archived(conn, row["list_id"])
        conn.execute("BEGIN IMMEDIATE")
        try:
            # merge into the author's live to-buy item with the same name and unit (US-17)
            target = conn.execute(
                "SELECT items.*, users.name AS author_name FROM items "
                "JOIN users ON users.id = items.author_id "
                "WHERE items.list_id = ? AND items.author_id = ? AND items.deleted_at IS NULL "
                "AND items.bought = 0 AND items.unavailable = 0 AND items.unit = ? "
                "AND lower(items.name) = lower(?) ORDER BY items.id LIMIT 1",
                (row["list_id"], row["author_id"], row["unit"], row["name"]),
            ).fetchone()
            if target is not None:
                merged_quantity = min(99, target["quantity"] + row["quantity"])
                merged_urgent = 1 if (target["urgent"] or row["urgent"]) else 0
                conn.execute(
                    "UPDATE items SET quantity = ?, urgent = ? WHERE id = ?",
                    (merged_quantity, merged_urgent, target["id"]),
                )
                conn.execute("DELETE FROM comments WHERE item_id = ?", (item_id,))
                conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
                log_activity(conn, row["list_id"], user["id"], "item_restored", target["name"])
                conn.execute("COMMIT")
                return item_payload(conn, item_row(conn, target["id"]))
            conn.execute(
                "UPDATE items SET deleted_at = NULL, bought = 0, unavailable = 0 WHERE id = ?",
                (item_id,),
            )
            log_activity(conn, row["list_id"], user["id"], "item_restored", row["name"])
            conn.execute("COMMIT")
            return item_payload(conn, item_row(conn, item_id))
        except Exception:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Comments (US-16)
# ---------------------------------------------------------------------------


def comment_payload(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "text": row["text"],
        "author_id": row["author_id"],
        "author_name": row["author_name"],
        "created_at": row["created"],
    }


@router.post("/items/{item_id}/comments")
def add_comment(item_id: int, body: TextBody, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = item_row(conn, item_id)
        if row["deleted_at"] is not None:
            raise HTTPException(status_code=404, detail="This item is deleted")
        require_list_member(conn, row["list_id"], user)
        ensure_not_archived(conn, row["list_id"])
        conn.execute(
            "INSERT INTO comments (item_id, author_id, text, created) VALUES (?, ?, ?, ?)",
            (item_id, user["id"], body.text, utc_now()),
        )
        comment_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        comment = conn.execute(
            "SELECT comments.*, users.name AS author_name FROM comments "
            "JOIN users ON users.id = comments.author_id WHERE comments.id = ?",
            (comment_id,),
        ).fetchone()
        return JSONResponse(comment_payload(comment), status_code=201)
    finally:
        conn.close()


@router.get("/items/{item_id}/comments")
def read_comments(item_id: int, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = item_row(conn, item_id)
        if row["deleted_at"] is not None:
            raise HTTPException(status_code=404, detail="This item is deleted")
        require_list_member(conn, row["list_id"], user)
        # reading works in an archived list (US-16)
        rows = conn.execute(
            "SELECT comments.*, users.name AS author_name FROM comments "
            "JOIN users ON users.id = comments.author_id "
            "WHERE comments.item_id = ? ORDER BY comments.id",
            (item_id,),
        ).fetchall()
        return [comment_payload(comment) for comment in rows]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Trips (US-05, US-06)
# ---------------------------------------------------------------------------


@router.post("/lists/{list_id}/trips")
def finish_trip(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_member(conn, list_id, user)  # non-joined: 403 (US-05.3)
        require_shopper_or_helper(conn, list_id, user)  # members: 403 (US-05, US-13)
        ensure_not_archived(conn, list_id)
        bought = conn.execute(
            "SELECT items.*, users.name AS author_name FROM items "
            "JOIN users ON users.id = items.author_id "
            "WHERE items.list_id = ? AND items.deleted_at IS NULL AND items.bought = 1 "
            "ORDER BY items.id",
            (list_id,),
        ).fetchall()
        if not bought:
            raise HTTPException(status_code=409, detail="Nothing is bought")
        conn.execute("BEGIN IMMEDIATE")
        try:
            now = utc_now()
            conn.execute(
                "INSERT INTO trips (list_id, finished_at, created) VALUES (?, ?, ?)",
                (list_id, now, now),
            )
            trip_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
            for item in bought:
                comments = conn.execute(
                    "SELECT comments.text, users.name AS author_name FROM comments "
                    "JOIN users ON users.id = comments.author_id "
                    "WHERE comments.item_id = ? ORDER BY comments.id",
                    (item["id"],),
                ).fetchall()
                comments_json = json.dumps(
                    [{"text": comment["text"], "author_name": comment["author_name"]} for comment in comments]
                )
                conn.execute(
                    "INSERT INTO trip_items (trip_id, name, quantity, note, author_name, "
                    "category, unit, price, comments_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        trip_id,
                        item["name"],
                        item["quantity"],
                        item["note"],
                        item["author_name"],
                        item["category"],
                        item["unit"],
                        item["price"],
                        comments_json,
                    ),
                )
                conn.execute("DELETE FROM comments WHERE item_id = ?", (item["id"],))
                conn.execute("DELETE FROM items WHERE id = ?", (item["id"],))
            # items that stay are to be bought again (US-15)
            conn.execute(
                "UPDATE items SET unavailable = 0 "
                "WHERE list_id = ? AND deleted_at IS NULL AND unavailable = 1",
                (list_id,),
            )
            names = ", ".join(item["name"] for item in bought)
            log_activity(conn, list_id, user["id"], "trip_finished", names)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
        return JSONResponse(trip_payload(conn, trip), status_code=201)
    finally:
        conn.close()


@router.get("/lists/{list_id}/trips")
def read_trips(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_member(conn, list_id, user)
        trips = conn.execute(
            "SELECT * FROM trips WHERE list_id = ? ORDER BY id DESC", (list_id,)
        ).fetchall()
        return [trip_payload(conn, trip) for trip in trips]
    finally:
        conn.close()


@router.post("/trips/{trip_id}/readd")
def readd_trip(trip_id: int, user: dict = Depends(current_user)):
    conn = db()
    try:
        trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
        if trip is None:
            raise HTTPException(status_code=404, detail="Unknown trip")
        list_id = trip["list_id"]
        require_member(conn, list_id, user)
        ensure_not_archived(conn, list_id)
        trip_items = conn.execute(
            "SELECT * FROM trip_items WHERE trip_id = ? ORDER BY id", (trip_id,)
        ).fetchall()
        conn.execute("BEGIN IMMEDIATE")
        try:
            for item in trip_items:
                # trip items are never urgent on their own (US-19)
                merge_or_create_item(
                    conn,
                    list_id,
                    user["id"],
                    item["name"],
                    item["quantity"],
                    item["note"],
                    item["category"],
                    item["unit"],
                    item["price"],
                    False,
                )
            names = ", ".join(item["name"] for item in trip_items)
            log_activity(conn, list_id, user["id"], "trip_readded", names)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        return [item_payload(conn, row) for row in live_item_rows(conn, list_id)]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Views and statistics (US-08, US-11, US-19, US-20)
# ---------------------------------------------------------------------------


@router.get("/lists/{list_id}/summary")
def read_summary(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        row = require_member(conn, list_id, user)
        items = live_item_rows(conn, list_id)
        to_buy = 0
        bought = 0
        unpriced = 0
        urgent = 0
        for item in items:
            if item["unavailable"]:
                continue  # unavailable items do not count (US-15.3)
            money = (item["price"] or 0) * item["quantity"]
            if item["bought"]:
                bought += money
            else:
                to_buy += money
                if item["urgent"]:
                    urgent += 1
            if item["price"] is None:
                unpriced += 1
        budget = row["budget"]
        over_budget = budget is not None and to_buy + bought > budget
        return {
            "to_buy": to_buy,
            "bought": bought,
            "unpriced": unpriced,
            "urgent": urgent,
            "budget": budget,
            "over_budget": over_budget,
        }
    finally:
        conn.close()


@router.get("/lists/{list_id}/frequent")
def read_frequent(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_member(conn, list_id, user)
        # oldest trip first so the newest spelling wins (research.md D8)
        rows = conn.execute(
            "SELECT trip_items.name, trip_items.quantity, trip_items.unit, trip_items.trip_id "
            "FROM trip_items JOIN trips ON trips.id = trip_items.trip_id "
            "WHERE trips.list_id = ? ORDER BY trip_items.trip_id",
            (list_id,),
        ).fetchall()
        groups: dict[tuple[str, str], dict] = {}
        for row in rows:
            key = (row["name"].lower(), row["unit"])
            group = groups.setdefault(
                key, {"name": row["name"], "unit": row["unit"], "trips": set(), "quantity": 0}
            )
            group["name"] = row["name"]  # newest trip's spelling
            group["trips"].add(row["trip_id"])
            group["quantity"] += row["quantity"]
        entries = [
            {
                "name": group["name"],
                "trips": len(group["trips"]),
                "quantity": group["quantity"],
                "unit": group["unit"],
            }
            for group in groups.values()
        ]
        entries.sort(
            key=lambda entry: (
                -entry["trips"],
                -entry["quantity"],
                entry["name"].lower(),
                entry["unit"],
            )
        )
        return entries[:5]
    finally:
        conn.close()


@router.get("/lists/{list_id}/activity")
def read_activity(list_id: str, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_member(conn, list_id, user)
        # reading works in an archived list (US-20)
        rows = conn.execute(
            "SELECT activity.*, users.name AS user_name FROM activity "
            "JOIN users ON users.id = activity.user_id "
            "WHERE activity.list_id = ? ORDER BY activity.id DESC LIMIT 50",
            (list_id,),
        ).fetchall()
        return [
            {
                "id": row["id"],
                "at": row["at"],
                "user_name": row["user_name"],
                "action": row["action"],
                "subject": row["subject"],
            }
            for row in rows
        ]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Templates (US-18)
# ---------------------------------------------------------------------------


@router.post("/lists/{list_id}/templates")
def save_template(list_id: str, body: TemplateNameBody, user: dict = Depends(current_user)):
    conn = db()
    try:
        require_member(conn, list_id, user)
        # saving a template works in an archived list too (US-18) — no archive gate
        rows = live_item_rows(conn, list_id)
        to_buy = [row for row in rows if not row["bought"] and not row["unavailable"]]
        if not to_buy:
            raise HTTPException(status_code=409, detail="Nothing to buy")
        conn.execute(
            "INSERT INTO templates (user_id, name, created) VALUES (?, ?, ?)",
            (user["id"], body.name, utc_now()),
        )
        template_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        for row in to_buy:
            conn.execute(
                "INSERT INTO template_items (template_id, name, quantity, unit, note, category, price) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (template_id, row["name"], row["quantity"], row["unit"], row["note"], row["category"], row["price"]),
            )
        template = conn.execute("SELECT * FROM templates WHERE id = ?", (template_id,)).fetchone()
        return JSONResponse(template_payload(conn, template), status_code=201)
    finally:
        conn.close()


@router.get("/templates")
def read_templates(user: dict = Depends(current_user)):
    conn = db()
    try:
        templates = conn.execute(
            "SELECT * FROM templates WHERE user_id = ? ORDER BY id", (user["id"],)
        ).fetchall()
        return [template_payload(conn, template) for template in templates]
    finally:
        conn.close()


def own_template_or_404(conn: sqlite3.Connection, template_id: int, user: dict) -> sqlite3.Row:
    template = conn.execute("SELECT * FROM templates WHERE id = ?", (template_id,)).fetchone()
    if template is None or template["user_id"] != user["id"]:
        # templates are private: another user's template is 404 (US-18)
        raise HTTPException(status_code=404, detail="Unknown template")
    return template


@router.post("/lists/{list_id}/templates/{template_id}/use")
def use_template(
    list_id: str, template_id: int, user: dict = Depends(current_user)
):
    conn = db()
    try:
        own_template_or_404(conn, template_id, user)
        require_member(conn, list_id, user)
        ensure_not_archived(conn, list_id)
        template = conn.execute("SELECT * FROM templates WHERE id = ?", (template_id,)).fetchone()
        items = conn.execute(
            "SELECT * FROM template_items WHERE template_id = ? ORDER BY id", (template_id,)
        ).fetchall()
        conn.execute("BEGIN IMMEDIATE")
        try:
            for item in items:
                # template items are never urgent on their own (US-19)
                merge_or_create_item(
                    conn,
                    list_id,
                    user["id"],
                    item["name"],
                    item["quantity"],
                    item["note"],
                    item["category"],
                    item["unit"],
                    item["price"],
                    False,
                )
            log_activity(conn, list_id, user["id"], "template_used", template["name"])
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        return [item_payload(conn, row) for row in live_item_rows(conn, list_id)]
    finally:
        conn.close()


@router.delete("/templates/{template_id}")
def delete_template(template_id: int, user: dict = Depends(current_user)):
    conn = db()
    try:
        own_template_or_404(conn, template_id, user)
        conn.execute("DELETE FROM template_items WHERE template_id = ?", (template_id,))
        conn.execute("DELETE FROM templates WHERE id = ?", (template_id,))
        return Response(status_code=204)
    finally:
        conn.close()