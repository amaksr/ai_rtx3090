"""API routes for the family shopping list (US-01..US-20).

Paths are relative to the /api prefix: @router.post("/users") serves POST /api/users.
All endpoints and shared helpers live here (plan.md structure decision).
Error precedence everywhere: 401 -> 404 -> 403 -> 409 (research R11);
validation 422 happens via pydantic before the handler runs (research R2).
"""

import json
import secrets
import sqlite3
from datetime import datetime, timezone

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import (
    BaseModel,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)

from app.db import get_db

router = APIRouter(prefix="/api")

CATEGORIES = ("Produce", "Dairy", "Bakery", "Meat", "Household", "Other")
UNITS = ("pcs", "kg", "l", "pack")


# --------------------------------------------------------------------------
# Shared helpers (T005, T006, T007)
# --------------------------------------------------------------------------


def now_utc() -> str:
    """ISO 8601 UTC timestamp (FR-004)."""
    return datetime.now(timezone.utc).isoformat()


def db() -> sqlite3.Connection:
    """One connection per request, closed afterwards."""
    conn = get_db()
    try:
        yield conn
    finally:
        conn.close()


def current_user(request: Request, conn: sqlite3.Connection = Depends(db)) -> dict:
    """Bearer-token auth (research R1, FR-002): missing or unknown token -> 401."""
    header = request.headers.get("authorization") or ""
    token = header[len("Bearer "):] if header.startswith("Bearer ") else ""
    if not token:
        raise HTTPException(status_code=401, detail="Missing or unknown token")
    row = conn.execute(
        "SELECT id, name FROM users WHERE token = ?", (token,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Missing or unknown token")
    return {"id": row["id"], "name": row["name"]}


def get_list(conn: sqlite3.Connection, list_id: str) -> dict:
    """List lookup; unknown id -> 404."""
    row = conn.execute("SELECT * FROM lists WHERE id = ?", (list_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="List not found")
    return dict(row)


def require_member(conn: sqlite3.Connection, list_id: str, user: dict) -> dict:
    """404 for unknown list, 403 when the caller is neither shopper nor member."""
    get_list(conn, list_id)
    row = conn.execute(
        "SELECT * FROM members WHERE list_id = ? AND user_id = ?",
        (list_id, user["id"]),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=403, detail="Not a member of this list")
    return dict(row)


def require_shopper(conn: sqlite3.Connection, list_id: str, user: dict) -> dict:
    membership = require_member(conn, list_id, user)
    if membership["role"] != "shopper":
        raise HTTPException(status_code=403, detail="Only the shopper may do this")
    return membership


def require_shopper_or_helper(
    conn: sqlite3.Connection, list_id: str, user: dict
) -> dict:
    membership = require_member(conn, list_id, user)
    if membership["role"] == "member":
        raise HTTPException(
            status_code=403, detail="Only the shopper or a helper may do this"
        )
    return membership


def require_not_archived(conn: sqlite3.Connection, list_row: dict) -> None:
    """Archived-list write guard: 409, changing nothing (FR-073)."""
    if list_row["archived"]:
        raise HTTPException(status_code=409, detail="This list is archived")


# --------------------------------------------------------------------------
# Serialization (T006) — exactly the objects of contracts/api.md → "Objects"
# --------------------------------------------------------------------------


def user_obj(user: dict) -> dict:
    return {"id": user["id"], "name": user["name"]}


def list_obj(conn: sqlite3.Connection, row: dict) -> dict:
    owner = conn.execute(
        "SELECT name FROM users WHERE id = ?", (row["owner_id"],)
    ).fetchone()
    return {
        "id": row["id"],
        "title": row["title"],
        "owner_id": row["owner_id"],
        "owner_name": owner["name"],
        "budget": row["budget"],
        "archived": bool(row["archived"]),
    }


def members_obj(conn: sqlite3.Connection, list_id: str) -> list:
    """Shopper first, then members in joining order (seq ASC) — FR-014/FR-078."""
    rows = conn.execute(
        """SELECT m.user_id AS id, u.name AS name, m.role AS role
           FROM members m JOIN users u ON u.id = m.user_id
           WHERE m.list_id = ?
           ORDER BY (m.role = 'shopper') DESC, m.seq ASC""",
        (list_id,),
    ).fetchall()
    return [{"id": r["id"], "name": r["name"], "role": r["role"]} for r in rows]


def list_with_members(conn: sqlite3.Connection, row: dict) -> dict:
    obj = list_obj(conn, row)
    obj["members"] = members_obj(conn, row["id"])
    return obj


def item_obj(conn: sqlite3.Connection, row: dict) -> dict:
    author = conn.execute(
        "SELECT name FROM users WHERE id = ?", (row["author_id"],)
    ).fetchone()
    count = conn.execute(
        "SELECT COUNT(*) AS c FROM comments WHERE item_id = ?", (row["id"],)
    ).fetchone()["c"]
    return {
        "id": row["id"],
        "name": row["name"],
        "quantity": row["quantity"],
        "note": row["note"],
        "category": row["category"],
        "unit": row["unit"],
        "price": row["price"],
        "bought": bool(row["bought"]),
        "unavailable": bool(row["unavailable"]),
        "urgent": bool(row["urgent"]),
        "author_id": row["author_id"],
        "author_name": author["name"],
        "created_at": row["created_at"],
        "comments": count,
    }


def deleted_item_obj(conn: sqlite3.Connection, row: dict) -> dict:
    obj = item_obj(conn, row)
    obj["deleted_at"] = row["deleted_at"]
    return obj


def items_obj(conn: sqlite3.Connection, list_id: str, deleted: bool = False) -> list:
    if deleted:
        rows = conn.execute(
            """SELECT * FROM items WHERE list_id = ? AND deleted_at IS NOT NULL
               ORDER BY deleted_at DESC, id DESC""",
            (list_id,),
        ).fetchall()
        return [deleted_item_obj(conn, r) for r in rows]
    rows = conn.execute(
        "SELECT * FROM items WHERE list_id = ? AND deleted_at IS NULL ORDER BY id",
        (list_id,),
    ).fetchall()
    return [item_obj(conn, r) for r in rows]


def comment_obj(conn: sqlite3.Connection, row: dict) -> dict:
    author = conn.execute(
        "SELECT name FROM users WHERE id = ?", (row["author_id"],)
    ).fetchone()
    return {
        "id": row["id"],
        "text": row["text"],
        "author_id": row["author_id"],
        "author_name": author["name"],
        "created_at": row["created_at"],
    }


def trip_obj(conn: sqlite3.Connection, row: dict) -> dict:
    items = conn.execute(
        "SELECT * FROM trip_items WHERE trip_id = ? ORDER BY id", (row["id"],)
    ).fetchall()
    return {
        "id": row["id"],
        "finished_at": row["finished_at"],
        "total": row["total"],
        "items": [
            {
                "name": i["name"],
                "quantity": i["quantity"],
                "note": i["note"],
                "category": i["category"],
                "unit": i["unit"],
                "price": i["price"],
                "author_name": i["author_name"],
                "comments": json.loads(i["comments"]),
            }
            for i in items
        ],
    }


def template_obj(row: dict) -> dict:
    return {"id": row["id"], "name": row["name"], "items": json.loads(row["items"])}


def log_activity(
    conn: sqlite3.Connection, list_id: str, user_id: int, action: str, subject
) -> None:
    """Insert into `activity` inside the caller's write transaction (research R9).

    Refused (401/403/404/409/422) and no-op requests never call this (FR-130/FR-131).
    """
    conn.execute(
        "INSERT INTO activity (list_id, user_id, at, action, subject) VALUES (?, ?, ?, ?, ?)",
        (list_id, user_id, now_utc(), action, subject),
    )


# ---------------------------------------------------------------------------
# Endpoints (added per user story; all 31 live in this module)
# --------------------------------------------------------------------------


def _trimmed(value, max_len):
    """Trim-then-length-check helper: whitespace-only and over-long values are
    invalid (research R2), so the model validators raise and FastAPI answers 422."""
    if not isinstance(value, str):
        return value
    value = value.strip()
    if len(value) < 1 or len(value) > max_len:
        raise ValueError("must be 1 to " + str(max_len) + " characters after trimming")
    return value


# --- US-01: users -----------------------------------------------------------


class UserCreate(BaseModel):
    name: str

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, v):
        return _trimmed(v, 40)


@router.post("/users", status_code=201)
def create_user(body: UserCreate, conn: sqlite3.Connection = Depends(db)):
    token = secrets.token_urlsafe(24)  # 32 chars, ≥ 16 (FR-008, research R1)
    with conn:
        cur = conn.execute(
            "INSERT INTO users (name, token) VALUES (?, ?)", (body.name, token)
        )
        user_id = cur.lastrowid
    return {"id": user_id, "name": body.name, "token": token}


@router.get("/me")
def get_me(
    user: dict = Depends(current_user),
):
    return user_obj(user)


# --- US-01: lists -----------------------------------------------------------


class ListCreate(BaseModel):
    title: str

    @field_validator("title", mode="before")
    @classmethod
    def trim_title(cls, v):
        return _trimmed(v, 60)


@router.post("/lists", status_code=201)
def create_list(
    body: ListCreate,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    list_id = secrets.token_urlsafe(8)  # 11 chars, ≥ 8, URL-safe (FR-011)
    with conn:
        conn.execute(
            "INSERT INTO lists (id, title, owner_id, budget, archived) VALUES (?, ?, ?, NULL, 0)",
            (list_id, body.title, user["id"]),
        )
        conn.execute(
            "INSERT INTO members (list_id, user_id, role, seq) VALUES (?, ?, 'shopper', 0)",
            (list_id, user["id"]),
        )
    row = get_list(conn, list_id)
    return list_with_members(conn, row)


@router.get("/lists")
def list_my_lists(
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    rows = conn.execute(
        """SELECT DISTINCT l.* FROM lists l
           LEFT JOIN members m ON m.list_id = l.id AND m.user_id = ?
           WHERE l.owner_id = ? OR m.id IS NOT NULL
           ORDER BY l.rowid""",
        (user["id"], user["id"]),
    ).fetchall()
    return [list_obj(conn, dict(r)) for r in rows]


@router.get("/lists/{list_id}")
def get_list_endpoint(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    require_member(conn, list_id, user)
    return list_with_members(conn, get_list(conn, list_id))


@router.post("/lists/{list_id}/join")
def join_list_endpoint(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_list(conn, list_id)  # unknown → 404
    existing = conn.execute(
        "SELECT * FROM members WHERE list_id = ? AND user_id = ?",
        (list_id, user["id"]),
    ).fetchone()
    if existing is not None:
        return list_with_members(conn, row)  # joining twice / own list: 200, unchanged
    require_not_archived(conn, row)  # joining an archived list → 409 (FR-073)
    with conn:
        seq = conn.execute(
            "SELECT COALESCE(MAX(seq), 0) + 1 AS s FROM members WHERE list_id = ?",
            (list_id,),
        ).fetchone()["s"]
        conn.execute(
            "INSERT INTO members (list_id, user_id, role, seq) VALUES (?, ?, 'member', ?)",
            (list_id, user["id"], seq),
        )
        log_activity(conn, list_id, user["id"], "member_joined", None)  # FR-129
    return list_with_members(conn, get_list(conn, list_id))


# --- US-08/US-09/US-12: change the list (shopper only; never 409 — R14.5) ---


class ListPatch(BaseModel):
    title: str | None = None
    budget: int | None = Field(None, ge=1, le=10000000)
    archived: StrictBool | None = None

    @field_validator("title", mode="before")
    @classmethod
    def trim_title(cls, v):
        if v is None:
            return v
        return _trimmed(v, 60)


@router.patch("/lists/{list_id}")
def patch_list(
    list_id: str,
    body: ListPatch,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_list(conn, list_id)  # 404
    require_shopper(conn, list_id, user)  # member/helper → 403

    # This endpoint never 409s — while the list is archived it is the restore
    # path (research R14.5). Only the keys present in the body are applied
    # (research R3); no-op requests add nothing (FR-131).
    with conn:
        if "title" in body.model_fields_set and body.title is not None:
            if body.title != row["title"]:
                conn.execute(
                    "UPDATE lists SET title = ? WHERE id = ?", (body.title, list_id)
                )
                log_activity(
                    conn, list_id, user["id"], "list_renamed", body.title
                )  # only when the title changes (FR-131)
        if "budget" in body.model_fields_set:
            conn.execute(
                "UPDATE lists SET budget = ? WHERE id = ?", (body.budget, list_id)
            )
        if "archived" in body.model_fields_set and body.archived is not None:
            if bool(row["archived"]) != body.archived:
                conn.execute(
                    "UPDATE lists SET archived = ? WHERE id = ?",
                    (int(body.archived), list_id),
                )
                action = "list_archived" if body.archived else "list_restored"
                log_activity(conn, list_id, user["id"], action, None)
    return list_with_members(conn, get_list(conn, list_id))


@router.get("/lists/{list_id}/summary")
def list_summary(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_list(conn, list_id)  # 404
    require_member(conn, list_id, user)  # 403
    agg = conn.execute(
        """SELECT
             COALESCE(SUM(CASE WHEN bought = 0 AND unavailable = 0
                               THEN COALESCE(price, 0) * quantity END), 0) AS to_buy,
             COALESCE(SUM(CASE WHEN bought = 1
                               THEN COALESCE(price, 0) * quantity END), 0) AS bought,
             COALESCE(SUM(CASE WHEN price IS NULL AND unavailable = 0
                              THEN 1 ELSE 0 END), 0) AS unpriced,
             COALESCE(SUM(CASE WHEN urgent = 1 AND bought = 0 AND unavailable = 0
                              THEN 1 ELSE 0 END), 0) AS urgent
           FROM items WHERE list_id = ? AND deleted_at IS NULL""",
        (list_id,),
    ).fetchone()
    budget = row["budget"]
    return {
        "to_buy": agg["to_buy"],
        "bought": agg["bought"],
        "unpriced": agg["unpriced"],
        "urgent": agg["urgent"],
        "budget": budget,
        "over_budget": budget is not None and agg["to_buy"] + agg["bought"] > budget,
    }


# --- US-09: remove a member, leave a list ------------------------------------


@router.delete("/lists/{list_id}/members/{user_id}", status_code=204)
def remove_member(
    list_id: str,
    user_id: int,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    get_list(conn, list_id)  # 404
    require_shopper(conn, list_id, user)  # a member removing someone → 403

    target = conn.execute(
        "SELECT * FROM members WHERE list_id = ? AND user_id = ?",
        (list_id, user_id),
    ).fetchone()
    if target is None:
        raise HTTPException(status_code=404, detail="User is not a member")
    if target["role"] == "shopper":
        # the shopper cannot be removed this way (assumption R14.1)
        raise HTTPException(status_code=409, detail="The shopper cannot be removed")

    name = conn.execute(
        "SELECT name FROM users WHERE id = ?", (user_id,)
    ).fetchone()["name"]
    with conn:
        conn.execute(
            "DELETE FROM members WHERE list_id = ? AND user_id = ?",
            (list_id, user_id),
        )
        log_activity(conn, list_id, user["id"], "member_removed", name)


@router.post("/lists/{list_id}/leave", status_code=204)
def leave_list(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    get_list(conn, list_id)  # 404
    membership = require_member(conn, list_id, user)  # non-member → 403 (R14.2)
    if membership["role"] == "shopper":
        # a list cannot stay without a shopper (FR-060)
        raise HTTPException(status_code=409, detail="The shopper cannot leave")
    with conn:
        conn.execute(
            "DELETE FROM members WHERE list_id = ? AND user_id = ?",
            (list_id, user["id"]),
        )
        log_activity(conn, list_id, user["id"], "member_left", None)


# --- US-10: hand over the shopper role ----------------------------------------


class OwnerChange(BaseModel):
    user_id: int


@router.put("/lists/{list_id}/owner")
def hand_over(
    list_id: str,
    body: OwnerChange,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    get_list(conn, list_id)  # 404
    require_shopper(conn, list_id, user)  # member/helper → 403

    target = conn.execute(
        "SELECT * FROM members WHERE list_id = ? AND user_id = ?",
        (list_id, body.user_id),
    ).fetchone()
    if target is None:
        raise HTTPException(status_code=422, detail="User is not a member")
    if target["role"] == "shopper":
        raise HTTPException(status_code=422, detail="User is already the shopper")

    name = conn.execute(
        "SELECT name FROM users WHERE id = ?", (body.user_id,)
    ).fetchone()["name"]
    with conn:
        # the target becomes the shopper; the former shopper becomes a member
        # with a fresh seq, so it comes last "as if they had just joined" (R5)
        conn.execute(
            "UPDATE members SET role = 'shopper' WHERE list_id = ? AND user_id = ?",
            (list_id, body.user_id),
        )
        seq = conn.execute(
            "SELECT COALESCE(MAX(seq), 0) + 1 AS s FROM members WHERE list_id = ?",
            (list_id,),
        ).fetchone()["s"]
        conn.execute(
            "UPDATE members SET role = 'member', seq = ? WHERE list_id = ? AND user_id = ?",
            (seq, list_id, user["id"]),
        )
        conn.execute(
            "UPDATE lists SET owner_id = ? WHERE id = ?", (body.user_id, list_id)
        )
        log_activity(conn, list_id, user["id"], "shopper_changed", name)
    return list_with_members(conn, get_list(conn, list_id))


class RoleChange(BaseModel):
    """US-13.1: only "helper" or "member"; anything else (incl. "shopper") → 422."""

    role: str

    @field_validator("role")
    @classmethod
    def check_role(cls, v):
        if v not in ("helper", "member"):
            raise ValueError("role must be 'helper' or 'member'")
        return v


@router.put("/lists/{list_id}/members/{user_id}/role")
def set_role(
    list_id: str,
    user_id: int,
    body: RoleChange,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    require_shopper(conn, list_id, user)  # helper/member → 403; unknown list → 404

    target = conn.execute(
        "SELECT * FROM members WHERE list_id = ? AND user_id = ?",
        (list_id, user_id),
    ).fetchone()
    # not in the list, or the shopper themself → 404 (FR-079)
    if target is None or target["role"] == "shopper":
        raise HTTPException(status_code=404, detail="User not found in this list")

    with conn:
        conn.execute(
            "UPDATE members SET role = ? WHERE list_id = ? AND user_id = ?",
            (body.role, list_id, user_id),
        )
        # no activity entry: a role change is not in the FR-129 table
    return list_with_members(conn, get_list(conn, list_id))


# --- US-02: items -----------------------------------------------------------


class ItemCreate(BaseModel):
    name: str
    quantity: int = Field(1, ge=1, le=99)
    note: str | None = Field(None, max_length=200)
    category: Literal["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"] = (
        "Other"
    )
    unit: Literal["pcs", "kg", "l", "pack"] = "pcs"
    price: int | None = Field(None, ge=0, le=100000)
    urgent: StrictBool = False

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, v):
        return _trimmed(v, 100)


@router.get("/lists/{list_id}/items")
def list_items(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    require_member(conn, list_id, user)
    return items_obj(conn, list_id)


@router.post("/lists/{list_id}/items")
def add_item(
    list_id: str,
    body: ItemCreate,
    response: Response,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_list(conn, list_id)  # 404
    require_member(conn, list_id, user)  # 403
    require_not_archived(conn, row)  # 409 (US-12)

    # the merge rule (US-06, research R7): a repeated request by the same author
    # becomes one line; no target → a new item with 201
    target = merge_target(conn, list_id, user["id"], body.name, body.unit)
    if target is not None:
        with conn:
            conn.execute(
                "UPDATE items SET quantity = ?, urgent = ? WHERE id = ?",
                (
                    min(target["quantity"] + body.quantity, 99),
                    int(bool(target["urgent"]) or bool(body.urgent)),
                    target["id"],
                ),
            )
            log_activity(conn, list_id, user["id"], "item_added", target["name"])
        response.status_code = 200
    else:
        with conn:
            cur = conn.execute(
                """INSERT INTO items
                   (list_id, author_id, name, quantity, note, category, unit, price,
                    bought, unavailable, urgent, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)""",
                (
                    list_id,
                    user["id"],
                    body.name,
                    body.quantity,
                    body.note,
                    body.category,
                    body.unit,
                    body.price,
                    int(body.urgent),
                    now_utc(),
                ),
            )
            log_activity(conn, list_id, user["id"], "item_added", body.name)
        response.status_code = 201
    row = conn.execute(
        "SELECT * FROM items WHERE id = ?", (target["id"] if target else cur.lastrowid,)
    ).fetchone()
    return item_obj(conn, dict(row))


def merge_target(
    conn: sqlite3.Connection, list_id: str, author_id: int, name: str, unit: str
):
    """The merge rule (research R7): same list, same author, active, not bought,
    not unavailable, same unit, name equal case-insensitively after trimming."""
    row = conn.execute(
        """SELECT * FROM items
           WHERE list_id = ? AND author_id = ? AND deleted_at IS NULL
             AND bought = 0 AND unavailable = 0 AND unit = ?
             AND lower(name) = lower(?)""",
        (list_id, author_id, unit, name.strip()),
    ).fetchone()
    return dict(row) if row is not None else None


# --- US-03: edit and delete your own items ----------------------------------


class ItemPatch(BaseModel):
    name: str | None = None
    quantity: int | None = Field(None, ge=1, le=99)
    note: str | None = Field(None, max_length=200)
    category: Literal["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"] | None = (
        None
    )
    unit: Literal["pcs", "kg", "l", "pack"] | None = None
    price: int | None = Field(None, ge=0, le=100000)
    urgent: StrictBool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, v):
        if v is None:
            return v
        return _trimmed(v, 100)

    @model_validator(mode="after")
    def urgent_not_null(self):
        # "urgent": null → 422 (US-19.1); absent stays unchanged
        if "urgent" in self.__pydantic_fields_set__ and self.urgent is None:
            raise ValueError("urgent must be a boolean")
        return self


def get_item_row_or_404(conn: sqlite3.Connection, item_id: int) -> dict:
    """Item lookup including deleted items; only unknown ids are 404 here."""
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return dict(row)


def require_author(row: dict, user: dict) -> None:
    """Only the author may change, delete or restore; anyone else gets 403 (FR-028)."""
    if row["author_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Only the author may do this")


@router.patch("/items/{item_id}")
def patch_item(
    item_id: int,
    body: ItemPatch,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_item_row_or_404(conn, item_id)
    if row["deleted_at"] is not None:
        raise HTTPException(status_code=404, detail="Item not found")  # US-17.2
    require_author(row, user)
    require_not_archived(conn, get_list(conn, row["list_id"]))

    # only the keys present in the body are applied (research R3);
    # "note": null / "price": null clear, absent keys stay unchanged
    updates = {}
    for key in ("name", "quantity", "note", "category", "unit", "price", "urgent"):
        if key in body.model_fields_set:
            value = getattr(body, key)
            if value is not None or key in ("note", "price"):
                updates[key] = value
    if "urgent" in updates:
        updates["urgent"] = int(bool(updates["urgent"]))
    if updates:
        set_clause = ", ".join(k + " = ?" for k in updates)
        with conn:
            conn.execute(
                f"UPDATE items SET {set_clause} WHERE id = ?",
                (*updates.values(), item_id),
            )
    row = get_item_row_or_404(conn, item_id)
    return item_obj(conn, row)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(
    item_id: int,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_item_row_or_404(conn, item_id)
    if row["deleted_at"] is not None:
        raise HTTPException(status_code=404, detail="Item not found")
    require_author(row, user)
    require_not_archived(conn, get_list(conn, row["list_id"]))
    with conn:
        conn.execute(
            "UPDATE items SET deleted_at = ? WHERE id = ?", (now_utc(), item_id)
        )
        log_activity(conn, row["list_id"], user["id"], "item_deleted", row["name"])


# --- US-04: the shopper marks items as bought -------------------------------


class BoughtFlag(BaseModel):
    bought: StrictBool


@router.put("/items/{item_id}/bought")
def set_bought(
    item_id: int,
    body: BoughtFlag,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_item_row_or_404(conn, item_id)
    if row["deleted_at"] is not None:
        raise HTTPException(status_code=404, detail="Item not found")
    # shopper or helper (FR-080); plain members get 403
    require_shopper_or_helper(conn, row["list_id"], user)
    require_not_archived(conn, get_list(conn, row["list_id"]))

    if bool(row["bought"]) != body.bought:
        with conn:
            conn.execute(
                # marking bought clears "unavailable" (FR-093)
                "UPDATE items SET bought = ?, unavailable = 0 WHERE id = ?",
                (int(body.bought), item_id),
            )
            action = "item_bought" if body.bought else "item_unbought"
            log_activity(conn, row["list_id"], user["id"], action, row["name"])
    row = get_item_row_or_404(conn, item_id)
    return item_obj(conn, row)


class UnavailableFlag(BaseModel):
    unavailable: StrictBool


@router.put("/items/{item_id}/unavailable")
def set_unavailable(
    item_id: int,
    body: UnavailableFlag,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_item_row_or_404(conn, item_id)
    if row["deleted_at"] is not None:
        raise HTTPException(status_code=404, detail="Item not found")
    # shopper or helper (FR-092); plain members get 403
    require_shopper_or_helper(conn, row["list_id"], user)
    require_not_archived(conn, get_list(conn, row["list_id"]))

    if bool(row["unavailable"]) != body.unavailable:
        with conn:
            # setting unavailable clears "bought" (FR-093); a compound request
            # logs only its own entry (FR-130)
            conn.execute(
                "UPDATE items SET unavailable = ?, bought = 0 WHERE id = ?",
                (int(body.unavailable), item_id),
            )
            action = "item_unavailable" if body.unavailable else "item_available"
            log_activity(conn, row["list_id"], user["id"], action, row["name"])
    row = get_item_row_or_404(conn, item_id)
    return item_obj(conn, row)


# --- US-16: comments on items --------------------------------------------------


class CommentCreate(BaseModel):
    text: str

    @field_validator("text", mode="before")
    @classmethod
    def trim_text(cls, v):
        return _trimmed(v, 300)


@router.get("/items/{item_id}/comments")
def list_comments(
    item_id: int,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_item_row_or_404(conn, item_id)
    if row["deleted_at"] is not None:
        raise HTTPException(status_code=404, detail="Item not found")  # R14.4
    require_member(conn, row["list_id"], user)  # outsider → 403
    # reading works in an archived list (FR-101)
    rows = conn.execute(
        "SELECT * FROM comments WHERE item_id = ? ORDER BY id", (item_id,)
    ).fetchall()
    return [comment_obj(conn, r) for r in rows]


@router.post("/items/{item_id}/comments", status_code=201)
def add_comment(
    item_id: int,
    body: CommentCreate,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_item_row_or_404(conn, item_id)
    if row["deleted_at"] is not None:
        raise HTTPException(status_code=404, detail="Item not found")  # US-17.2
    require_member(conn, row["list_id"], user)  # any member may comment (FR-099)
    require_not_archived(conn, get_list(conn, row["list_id"]))  # 409 (FR-101)

    with conn:
        cur = conn.execute(
            "INSERT INTO comments (item_id, author_id, text, created_at) VALUES (?, ?, ?, ?)",
            (item_id, user["id"], body.text, now_utc()),
        )
        # no activity entry: comments are not in the FR-129 table
    r = conn.execute("SELECT * FROM comments WHERE id = ?", (cur.lastrowid,)).fetchone()
    return comment_obj(conn, r)


# --- US-17: recently deleted and restore --------------------------------------


@router.get("/lists/{list_id}/deleted")
def deleted_items(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    require_member(conn, list_id, user)  # outsider → 403
    # last deleted first (FR-108); everyone in the list sees them (FR-112)
    return items_obj(conn, list_id, deleted=True)


@router.get("/lists/{list_id}/activity")
def list_activity(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    require_member(conn, list_id, user)  # outsider → 403 (FR-128)
    # readable in an archived list; the last 50 entries, newest first
    rows = conn.execute(
        """SELECT a.id AS id, a.at AS at, u.name AS user_name,
                  a.action AS action, a.subject AS subject
           FROM activity a JOIN users u ON u.id = a.user_id
           WHERE a.list_id = ?
           ORDER BY a.id DESC LIMIT 50""",
        (list_id,),
    ).fetchall()
    return [dict(r) for r in rows]


@router.post("/items/{item_id}/restore")
def restore_item(
    item_id: int,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_item_row_or_404(conn, item_id)
    if row["deleted_at"] is None:
        raise HTTPException(status_code=404, detail="Item not found")  # FR-111
    require_author(row, user)  # only the author restores (FR-109, US-17.5)
    require_not_archived(conn, get_list(conn, row["list_id"]))  # 409 (FR-111)

    # if the author already re-added a matching to-buy item, the restored item
    # merges into it and is gone for good, comments included (FR-110, US-17.4)
    target = merge_target(
        conn, row["list_id"], row["author_id"], row["name"], row["unit"]
    )
    with conn:
        if target is not None:
            conn.execute(
                "UPDATE items SET quantity = ?, urgent = ? WHERE id = ?",
                (
                    min(target["quantity"] + row["quantity"], 99),
                    int(bool(target["urgent"] or row["urgent"])),
                    target["id"],
                ),
            )
            conn.execute("DELETE FROM comments WHERE item_id = ?", (item_id,))
            conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
            log_activity(conn, row["list_id"], user["id"], "item_restored", row["name"])
            return item_obj(conn, get_item_row_or_404(conn, target["id"]))
        # plain restore: same id, fields and comments (FR-109)
        conn.execute(
            """UPDATE items
               SET deleted_at = NULL, bought = 0, unavailable = 0
               WHERE id = ?""",
            (item_id,),
        )
        log_activity(conn, row["list_id"], user["id"], "item_restored", row["name"])
    return item_obj(conn, get_item_row_or_404(conn, item_id))


# --- US-18: templates -----------------------------------------------------------


class TemplateCreate(BaseModel):
    name: str

    @field_validator("name", mode="before")
    @classmethod
    def trim_template_name(cls, v):
        return _trimmed(v, 60)


@router.post("/lists/{list_id}/templates", status_code=201)
def save_template(
    list_id: str,
    body: TemplateCreate,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    get_list(conn, list_id)  # 404
    require_member(conn, list_id, user)  # outsider → 403 (FR-114)
    # the items still to be bought, from all authors, in list order (FR-115);
    # saving works in an archived list (FR-114)
    rows = conn.execute(
        """SELECT * FROM items
           WHERE list_id = ? AND deleted_at IS NULL AND bought = 0 AND unavailable = 0
           ORDER BY id""",
        (list_id,),
    ).fetchall()
    if not rows:
        raise HTTPException(status_code=409, detail="Nothing to buy in this list")
    snapshot = [
        {
            "name": r["name"],
            "quantity": r["quantity"],
            "unit": r["unit"],
            "note": r["note"],
            "category": r["category"],
            "price": r["price"],
        }
        for r in rows
    ]
    with conn:
        cur = conn.execute(
            "INSERT INTO templates (user_id, name, items) VALUES (?, ?, ?)",
            (user["id"], body.name, json.dumps(snapshot)),
        )
        # no activity entry: saving is not in the FR-129 table
    row = conn.execute(
        "SELECT * FROM templates WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return template_obj(row)


@router.get("/templates")
def my_templates(
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    # private: only the current user's templates, in creation order (FR-116)
    rows = conn.execute(
        "SELECT * FROM templates WHERE user_id = ? ORDER BY id", (user["id"],)
    ).fetchall()
    return [template_obj(r) for r in rows]


@router.post("/lists/{list_id}/templates/{template_id}/use")
def use_template(
    list_id: str,
    template_id: int,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    get_list(conn, list_id)  # 404
    require_member(conn, list_id, user)  # outsider → 403 (FR-119)
    trow = conn.execute(
        "SELECT * FROM templates WHERE id = ? AND user_id = ?",
        (template_id, user["id"]),
    ).fetchone()
    if trow is None:
        # another user's template is invisible → 404 (FR-119)
        raise HTTPException(status_code=404, detail="Template not found")
    require_not_archived(conn, get_list(conn, list_id))  # 409 (US-18.4)

    with conn:
        for ti in json.loads(trow["items"]):
            # every template item becomes an item of the current user,
            # merged per the merge rule; template items are never urgent on
            # insert, merged into an urgent item it stays urgent (FR-123)
            target = merge_target(conn, list_id, user["id"], ti["name"], ti["unit"])
            if target is not None:
                conn.execute(
                    "UPDATE items SET quantity = ?, urgent = ? WHERE id = ?",
                    (
                        min(target["quantity"] + ti["quantity"], 99),
                        int(bool(target["urgent"])),
                        target["id"],
                    ),
                )
            else:
                conn.execute(
                    """INSERT INTO items
                       (list_id, author_id, name, quantity, note, category, unit, price,
                        bought, unavailable, urgent, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, ?)""",
                    (
                        list_id,
                        user["id"],
                        ti["name"],
                        ti["quantity"],
                        ti["note"],
                        ti["category"],
                        ti["unit"],
                        ti["price"],
                        now_utc(),
                    ),
                )
        log_activity(conn, list_id, user["id"], "template_used", trow["name"])
    return items_obj(conn, list_id)


@router.delete("/templates/{template_id}", status_code=204)
def delete_template(
    template_id: int,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = conn.execute(
        "SELECT * FROM templates WHERE id = ? AND user_id = ?",
        (template_id, user["id"]),
    ).fetchone()
    if row is None:
        # another user's template is invisible → 404 (FR-118/FR-119)
        raise HTTPException(status_code=404, detail="Template not found")
    with conn:
        conn.execute("DELETE FROM templates WHERE id = ?", (template_id,))


# --- US-05: finish a shopping trip -------------------------------------------


@router.post("/lists/{list_id}/trips", status_code=201)
def finish_trip(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    row = get_list(conn, list_id)  # 404
    # shopper or helper (FR-033, FR-080); plain members get 403
    require_shopper_or_helper(conn, list_id, user)  # 403
    require_not_archived(conn, row)  # 409

    bought = conn.execute(
        "SELECT * FROM items WHERE list_id = ? AND deleted_at IS NULL AND bought = 1 ORDER BY id",
        (list_id,),
    ).fetchall()
    if not bought:
        raise HTTPException(status_code=409, detail="No items are bought")

    with conn:
        total = sum((r["price"] or 0) * r["quantity"] for r in bought)
        cur = conn.execute(
            "INSERT INTO trips (list_id, finished_at, total) VALUES (?, ?, ?)",
            (list_id, now_utc(), total),
        )
        trip_id = cur.lastrowid
        names = []
        for r in bought:
            comments = conn.execute(
                """SELECT c.text AS text, u.name AS author_name
                   FROM comments c JOIN users u ON u.id = c.author_id
                   WHERE c.item_id = ? ORDER BY c.id""",
                (r["id"],),
            ).fetchall()
            conn.execute(
                """INSERT INTO trip_items
                   (trip_id, name, quantity, note, category, unit, price, author_name, comments)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    trip_id,
                    r["name"],
                    r["quantity"],
                    r["note"],
                    r["category"],
                    r["unit"],
                    r["price"],
                    conn.execute(
                        "SELECT name FROM users WHERE id = ?", (r["author_id"],)
                    ).fetchone()["name"],
                    json.dumps(
                        [{"text": c["text"], "author_name": c["author_name"]} for c in comments]
                    ),
                ),
            )
            names.append(r["name"])
        # hard-delete the bought items and their comments (research R6)
        for r in bought:
            conn.execute("DELETE FROM comments WHERE item_id = ?", (r["id"],))
            conn.execute("DELETE FROM items WHERE id = ?", (r["id"],))
        # remaining items are to be bought again (FR-096)
        conn.execute(
            "UPDATE items SET unavailable = 0 WHERE list_id = ? AND deleted_at IS NULL",
            (list_id,),
        )
        log_activity(
            conn, list_id, user["id"], "trip_finished", ", ".join(names)
        )
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    return trip_obj(conn, dict(trip))


@router.get("/lists/{list_id}/trips")
def list_trips(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    require_member(conn, list_id, user)
    rows = conn.execute(
        "SELECT * FROM trips WHERE list_id = ? ORDER BY id DESC", (list_id,)
    ).fetchall()
    return [trip_obj(conn, dict(r)) for r in rows]


# --- US-06: re-add a past trip ------------------------------------------------


@router.post("/trips/{trip_id}/readd")
def readd_trip(
    trip_id: int,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    trip = dict(trip)
    list_row = get_list(conn, trip["list_id"])
    require_member(conn, trip["list_id"], user)  # shopper/helper/member; others 403
    require_not_archived(conn, list_row)

    trip_items = conn.execute(
        "SELECT * FROM trip_items WHERE trip_id = ? ORDER BY id", (trip_id,)
    ).fetchall()
    with conn:
        for ti in trip_items:
            # trip items are never urgent on insert; merged into an urgent item
            # it stays urgent (FR-123)
            target = merge_target(
                conn, trip["list_id"], user["id"], ti["name"], ti["unit"]
            )
            if target is not None:
                conn.execute(
                    "UPDATE items SET quantity = ?, urgent = ? WHERE id = ?",
                    (
                        min(target["quantity"] + ti["quantity"], 99),
                        int(bool(target["urgent"])),
                        target["id"],
                    ),
                )
            else:
                conn.execute(
                    """INSERT INTO items
                       (list_id, author_id, name, quantity, note, category, unit, price,
                        bought, unavailable, urgent, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, ?)""",
                    (
                        trip["list_id"],
                        user["id"],
                        ti["name"],
                        ti["quantity"],
                        ti["note"],
                        ti["category"],
                        ti["unit"],
                        ti["price"],
                        now_utc(),
                    ),
                )
        log_activity(
            conn,
            trip["list_id"],
            user["id"],
            "trip_readded",
            ", ".join(ti["name"] for ti in trip_items),
        )
    return items_obj(conn, trip["list_id"])


# --- US-11/US-14: often bought -------------------------------------------------


@router.get("/lists/{list_id}/frequent")
def frequent_items(
    list_id: str,
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(db),
):
    require_member(conn, list_id, user)  # outsider → 403
    # group by name (case-insensitive) and unit across all trips of the list
    # (FR-069, FR-088); name spelled as in the newest trip containing the group
    rows = conn.execute(
        """SELECT lower(ti.name) AS key_name, ti.unit AS unit,
                  COUNT(DISTINCT ti.trip_id) AS trips,
                  SUM(ti.quantity) AS quantity
           FROM trip_items ti JOIN trips t ON t.id = ti.trip_id
           WHERE t.list_id = ?
           GROUP BY lower(ti.name), ti.unit
           ORDER BY trips DESC, quantity DESC, lower(ti.name) ASC, ti.unit ASC
           LIMIT 5""",
        (list_id,),
    ).fetchall()
    entries = []
    for r in rows:
        name = conn.execute(
            """SELECT ti.name AS name
               FROM trip_items ti JOIN trips t ON t.id = ti.trip_id
               WHERE t.list_id = ? AND lower(ti.name) = ? AND ti.unit = ?
               ORDER BY t.id DESC LIMIT 1""",
            (list_id, r["key_name"], r["unit"]),
        ).fetchone()["name"]
        entries.append(
            {"name": name, "unit": r["unit"], "trips": r["trips"], "quantity": r["quantity"]}
        )
    return entries