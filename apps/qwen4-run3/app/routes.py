"""API routes. Paths are relative to the /api prefix: @router.post("/users") serves POST /api/users.

All request handlers of the family shopping list live here (plan.md Structure Decision).
Every path, status code and field name follows contracts/api.md verbatim.
"""

import json
import secrets
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, StrictInt, field_validator

from app.db import get_db

router = APIRouter(prefix="/api")

Category = Literal["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"]
Unit = Literal["pcs", "kg", "l", "pack"]


# ---------------------------------------------------------------- infrastructure


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_conn():
    conn = get_db()
    try:
        yield conn
    finally:
        conn.close()


# ------------------------------------------------------- auth and access (R1/R16)


def current_user(
    authorization: Optional[str] = Header(default=None),
    conn=Depends(get_conn),
):
    """Resolve `Authorization: Bearer <token>` or raise 401 before any other check."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization[len("Bearer "):].strip()
    row = conn.execute("SELECT * FROM users WHERE token = ?", (token,)).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Unknown token")
    return dict(row)


def list_or_404(conn, list_id: str):
    row = conn.execute("SELECT * FROM lists WHERE id = ?", (list_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="List not found")
    return row


def membership_row(conn, list_id: str, user_id: int):
    return conn.execute(
        "SELECT * FROM memberships WHERE list_id = ? AND user_id = ?", (list_id, user_id)
    ).fetchone()


def require_member(conn, list_row, user) -> dict:
    m = membership_row(conn, list_row["id"], user["id"])
    if m is None:
        raise HTTPException(status_code=403, detail="Not a member of this list")
    return dict(m)


def is_shopper(list_row, user) -> bool:
    return list_row["owner_id"] == user["id"]


def role_in(conn, list_row, user) -> Optional[str]:
    if is_shopper(list_row, user):
        return "shopper"
    m = membership_row(conn, list_row["id"], user["id"])
    return m["role"] if m is not None else None


def require_shopper_or_helper(conn, list_row, user) -> None:
    if role_in(conn, list_row, user) not in ("shopper", "helper"):
        raise HTTPException(status_code=403, detail="Shopper or helpers only")


def require_shopper(list_row, user) -> None:
    if not is_shopper(list_row, user):
        raise HTTPException(status_code=403, detail="Shopper only")


def item_or_404(conn, item_id: int, *, allow_deleted: bool = False):
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None or (row["deleted_at"] is not None and not allow_deleted):
        raise HTTPException(status_code=404, detail="Item not found")
    return row


# ------------------------------------------------------------- JSON representations


def user_name(conn, user_id: int) -> str:
    return conn.execute("SELECT name FROM users WHERE id = ?", (user_id,)).fetchone()["name"]


def list_json(conn, row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "owner_id": row["owner_id"],
        "owner_name": user_name(conn, row["owner_id"]),
        "budget": row["budget"],
        "archived": bool(row["archived"]),
    }


def members_json(conn, list_row) -> list:
    rows = conn.execute(
        "SELECT m.user_id, u.name, m.role, m.joined_seq FROM memberships m"
        " JOIN users u ON u.id = m.user_id WHERE m.list_id = ?",
        (list_row["id"],),
    ).fetchall()
    by_id = {r["user_id"]: r for r in rows}
    owner = by_id.pop(list_row["owner_id"], None)
    out = []
    if owner is not None:
        out.append({"id": owner["user_id"], "name": owner["name"], "role": owner["role"]})
    for r in sorted(by_id.values(), key=lambda r: r["joined_seq"]):
        out.append({"id": r["user_id"], "name": r["name"], "role": r["role"]})
    return out


_ITEM_SELECT = (
    "SELECT i.*, u.name AS author_name,"
    " (SELECT COUNT(*) FROM comments c WHERE c.item_id = i.id) AS comment_count"
    " FROM items i JOIN users u ON u.id = i.author_id"
)


def item_json(row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "quantity": row["quantity"],
        "unit": row["unit"],
        "note": row["note"],
        "category": row["category"],
        "price": row["price"],
        "urgent": bool(row["urgent"]),
        "bought": bool(row["bought"]),
        "unavailable": bool(row["unavailable"]),
        "author_id": row["author_id"],
        "author_name": row["author_name"],
        "created_at": row["created_at"],
        "comments": row["comment_count"],
    }


def deleted_item_json(row) -> dict:
    data = item_json(row)
    data["deleted_at"] = row["deleted_at"]
    return data


def comment_json(row) -> dict:
    return {
        "id": row["id"],
        "text": row["text"],
        "author_id": row["author_id"],
        "author_name": row["author_name"],
        "created_at": row["created_at"],
    }


def trip_json(conn, trip_row) -> dict:
    items = conn.execute(
        "SELECT * FROM trip_items WHERE trip_id = ? ORDER BY id", (trip_row["id"],)
    ).fetchall()
    return {
        "id": trip_row["id"],
        "finished_at": trip_row["finished_at"],
        "total": trip_row["total"],
        "items": [
            {
                "name": ti["name"],
                "quantity": ti["quantity"],
                "unit": ti["unit"],
                "note": ti["note"],
                "category": ti["category"],
                "price": ti["price"],
                "author_name": ti["author_name"],
                "comments": json.loads(ti["comments_json"]),
            }
            for ti in items
        ],
    }


def template_json(conn, tpl_row) -> dict:
    items = conn.execute(
        "SELECT * FROM template_items WHERE template_id = ? ORDER BY id", (tpl_row["id"],)
    ).fetchall()
    return {
        "id": tpl_row["id"],
        "name": tpl_row["name"],
        "items": [
            {
                "name": ti["name"],
                "quantity": ti["quantity"],
                "unit": ti["unit"],
                "note": ti["note"],
                "category": ti["category"],
                "price": ti["price"],
            }
            for ti in items
        ],
    }


# ------------------------------------------------------------------ shared helpers


def log_activity(conn, list_id: str, user_id: int, action: str, subject) -> None:
    """Insert one activity row inside the caller's transaction (research.md R9).

    Called ONLY on the successful-change path — never for refused or no-op requests.
    """
    conn.execute(
        "INSERT INTO activity (list_id, user_id, action, subject, at) VALUES (?, ?, ?, ?, ?)",
        (list_id, user_id, action, subject, now_iso()),
    )


def fetch_item(conn, item_id: int):
    return conn.execute(_ITEM_SELECT + " WHERE i.id = ?", (item_id,)).fetchone()


def live_items(conn, list_id: str):
    return conn.execute(
        _ITEM_SELECT + " WHERE i.list_id = ? AND i.deleted_at IS NULL ORDER BY i.id",
        (list_id,),
    ).fetchall()


def merge_or_create(conn, list_id: str, author_id: int, name: str, quantity: int, unit: str,
                    *, note, category, price, urgent):
    """The one merge rule (research.md R11). Returns (item_row, "merged"|"created").

    Match: same list and author, deleted_at IS NULL, bought = 0, unavailable = 0,
    equal LOWER(name) (trimmed) and equal unit. On a match: quantity = min(sum, 99),
    urgent = existing OR new, note and category unchanged. On a miss: insert.
    """
    name = name.strip()
    existing = conn.execute(
        "SELECT * FROM items WHERE list_id = ? AND author_id = ? AND deleted_at IS NULL"
        " AND bought = 0 AND unavailable = 0 AND unit = ? AND LOWER(TRIM(name)) = LOWER(?)",
        (list_id, author_id, unit, name),
    ).fetchone()
    if existing is not None:
        new_quantity = min(existing["quantity"] + quantity, 99)
        new_urgent = 1 if (existing["urgent"] or urgent) else 0
        conn.execute(
            "UPDATE items SET quantity = ?, urgent = ? WHERE id = ?",
            (new_quantity, new_urgent, existing["id"]),
        )
        return fetch_item(conn, existing["id"]), "merged"
    cur = conn.execute(
        "INSERT INTO items (list_id, author_id, name, quantity, unit, category, price, note,"
        " urgent, bought, unavailable, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?)",
        (list_id, author_id, name, quantity, unit, category, price, note, int(bool(urgent)),
         now_iso()),
    )
    return fetch_item(conn, cur.lastrowid), "created"


# ---------------------------------------------------------------- request models


def _trimmed(value: str, lo: int, hi: int) -> str:
    v = value.strip()
    if not lo <= len(v) <= hi:
        raise ValueError(f"must be {lo}-{hi} characters after trimming")
    return v


def _trimmed_len_1_40(v: str) -> str:
    return _trimmed(v, 1, 40)


def _trimmed_len_1_60(v: str) -> str:
    return _trimmed(v, 1, 60)


def _trimmed_len_1_100(v: str) -> str:
    return _trimmed(v, 1, 100)


def _trimmed_len_1_300(v: str) -> str:
    return _trimmed(v, 1, 300)


class UserIn(BaseModel):
    name: str

    _check = field_validator("name")(_trimmed_len_1_40)


class TitleIn(BaseModel):
    title: str

    _check = field_validator("title")(_trimmed_len_1_60)


class TemplateNameIn(BaseModel):
    name: str

    _check = field_validator("name")(_trimmed_len_1_60)


class CommentIn(BaseModel):
    text: str

    _check = field_validator("text")(_trimmed_len_1_300)


class ItemIn(BaseModel):
    name: str
    quantity: StrictInt = Field(1, ge=1, le=99)
    note: Optional[str] = Field(None, max_length=200)
    category: Category = "Other"
    unit: Unit = "pcs"
    price: Optional[StrictInt] = Field(None, ge=0, le=100000)
    urgent: StrictBool = False

    _check = field_validator("name")(_trimmed_len_1_100)


class ItemPatch(BaseModel):
    """Partial item update; absent fields stay unchanged, explicit nulls are refused
    where the stories demand a value (handled in the route)."""

    name: Optional[str] = None
    quantity: Optional[StrictInt] = Field(None, ge=1, le=99)
    note: Optional[str] = Field(None, max_length=200)
    category: Optional[Category] = None
    unit: Optional[Unit] = None
    price: Optional[StrictInt] = Field(None, ge=0, le=100000)
    urgent: Optional[StrictBool] = None

    @field_validator("name")
    @classmethod
    def _check_name(cls, v):
        if v is None:
            return v
        return _trimmed(v, 1, 100)


class ListPatch(BaseModel):
    title: Optional[str] = None
    budget: Optional[StrictInt] = Field(None, ge=1, le=10000000)
    archived: Optional[StrictBool] = None

    @field_validator("title")
    @classmethod
    def _check_title(cls, v):
        if v is None:
            return v
        return _trimmed(v, 1, 60)


class BoughtIn(BaseModel):
    bought: StrictBool


class UnavailableIn(BaseModel):
    unavailable: StrictBool


class OwnerIn(BaseModel):
    user_id: StrictInt


class RoleIn(BaseModel):
    role: Literal["helper", "member"]


# ---------------------------------------------------------- users and lists (US1)


@router.post("/users", status_code=201)
def create_user(body: UserIn, conn=Depends(get_conn)):
    token = secrets.token_urlsafe(12)
    cur = conn.execute(
        "INSERT INTO users (name, token, created_at) VALUES (?, ?, ?)",
        (body.name, token, now_iso()),
    )
    conn.commit()
    return {"id": cur.lastrowid, "name": body.name, "token": token}


@router.get("/me")
def me(user=Depends(current_user)):
    return {"id": user["id"], "name": user["name"]}


@router.post("/lists", status_code=201)
def create_list(body: TitleIn, user=Depends(current_user), conn=Depends(get_conn)):
    list_id = secrets.token_urlsafe(8)
    with conn:
        conn.execute(
            "INSERT INTO lists (id, title, owner_id, budget, archived, created_at)"
            " VALUES (?, ?, ?, NULL, 0, ?)",
            (list_id, body.title, user["id"], now_iso()),
        )
        conn.execute(
            "INSERT INTO memberships (list_id, user_id, role, joined_seq) VALUES (?, ?, 'shopper', 1)",
            (list_id, user["id"]),
        )
    return list_json(conn, list_or_404(conn, list_id))


@router.get("/lists")
def my_lists(user=Depends(current_user), conn=Depends(get_conn)):
    rows = conn.execute(
        "SELECT l.* FROM lists l JOIN memberships m ON m.list_id = l.id"
        " WHERE m.user_id = ? ORDER BY l.rowid",
        (user["id"],),
    ).fetchall()
    return [list_json(conn, r) for r in rows]


@router.get("/lists/{list_id}")
def get_list(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    data = list_json(conn, row)
    data["members"] = members_json(conn, row)
    return data


@router.post("/lists/{list_id}/join")
def join_list(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    if membership_row(conn, list_id, user["id"]) is not None:
        return list_json(conn, row)  # joining twice or one's own list: 200, nothing changes
    if row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    seq = conn.execute(
        "SELECT COALESCE(MAX(joined_seq), 0) + 1 FROM memberships WHERE list_id = ?",
        (list_id,),
    ).fetchone()[0]
    with conn:
        conn.execute(
            "INSERT INTO memberships (list_id, user_id, role, joined_seq) VALUES (?, ?, 'member', ?)",
            (list_id, user["id"], seq),
        )
        log_activity(conn, list_id, user["id"], "member_joined", None)
    return list_json(conn, row)


@router.patch("/lists/{list_id}")
def patch_list(
    list_id: str, body: ListPatch, user=Depends(current_user), conn=Depends(get_conn)
):
    row = list_or_404(conn, list_id)
    require_shopper(row, user)
    fields = body.model_fields_set
    if "title" in fields:
        if body.title is None:
            raise HTTPException(status_code=422, detail="title must be a string")
        if row["archived"]:
            raise HTTPException(status_code=409, detail="List is archived")
    if "budget" in fields and row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    if not fields:
        return list_json(conn, row)
    with conn:
        if "title" in fields and body.title != row["title"]:
            conn.execute("UPDATE lists SET title = ? WHERE id = ?", (body.title, list_id))
            log_activity(conn, list_id, user["id"], "list_renamed", body.title)
        if "budget" in fields and body.budget != row["budget"]:
            conn.execute("UPDATE lists SET budget = ? WHERE id = ?", (body.budget, list_id))
        if "archived" in fields and body.archived is not None and bool(body.archived) != bool(row["archived"]):
            conn.execute(
                "UPDATE lists SET archived = ? WHERE id = ?", (int(body.archived), list_id)
            )
            log_activity(
                conn, list_id, user["id"],
                "list_archived" if body.archived else "list_restored", None,
            )
    return list_json(conn, list_or_404(conn, list_id))


@router.delete("/lists/{list_id}/members/{user_id}", status_code=204)
def remove_member(
    list_id: str, user_id: int, user=Depends(current_user), conn=Depends(get_conn)
):
    row = list_or_404(conn, list_id)
    require_shopper(row, user)
    if user_id == row["owner_id"]:
        raise HTTPException(status_code=409, detail="The shopper cannot be removed")
    if membership_row(conn, list_id, user_id) is None:
        raise HTTPException(status_code=404, detail="User is not a member of this list")
    removed_name = user_name(conn, user_id)
    with conn:
        conn.execute(
            "DELETE FROM memberships WHERE list_id = ? AND user_id = ?", (list_id, user_id)
        )
        log_activity(conn, list_id, user["id"], "member_removed", removed_name)


@router.post("/lists/{list_id}/leave", status_code=204)
def leave_list(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    if is_shopper(row, user):
        raise HTTPException(status_code=409, detail="The shopper cannot leave")
    if membership_row(conn, list_id, user["id"]) is None:
        raise HTTPException(status_code=403, detail="Not a member of this list")
    with conn:
        conn.execute(
            "DELETE FROM memberships WHERE list_id = ? AND user_id = ?", (list_id, user["id"])
        )
        log_activity(conn, list_id, user["id"], "member_left", None)


@router.put("/lists/{list_id}/owner")
def set_owner(
    list_id: str, body: OwnerIn, user=Depends(current_user), conn=Depends(get_conn)
):
    row = list_or_404(conn, list_id)
    require_shopper(row, user)
    if body.user_id == row["owner_id"]:
        return list_json(conn, row)
    target = membership_row(conn, list_id, body.user_id)
    if target is None:
        raise HTTPException(status_code=422, detail="User is not a member of this list")
    new_shopper_name = user_name(conn, body.user_id)
    seq = conn.execute(
        "SELECT COALESCE(MAX(joined_seq), 0) + 1 FROM memberships WHERE list_id = ?",
        (list_id,),
    ).fetchone()[0]
    with conn:
        conn.execute(
            "UPDATE memberships SET role = 'shopper' WHERE list_id = ? AND user_id = ?",
            (list_id, body.user_id),
        )
        conn.execute("UPDATE lists SET owner_id = ? WHERE id = ?", (body.user_id, list_id))
        # the former shopper comes last, "as if they had just joined" (research.md R7)
        conn.execute(
            "UPDATE memberships SET role = 'member', joined_seq = ? WHERE list_id = ? AND user_id = ?",
            (seq, list_id, row["owner_id"]),
        )
        log_activity(conn, list_id, user["id"], "shopper_changed", new_shopper_name)
    return list_json(conn, list_or_404(conn, list_id))


@router.put("/lists/{list_id}/members/{user_id}/role")
def set_role(
    list_id: str, user_id: int, body: RoleIn, user=Depends(current_user), conn=Depends(get_conn)
):
    row = list_or_404(conn, list_id)
    require_shopper(row, user)
    if user_id == row["owner_id"] or membership_row(conn, list_id, user_id) is None:
        raise HTTPException(status_code=404, detail="User is not a member of this list")
    conn.execute(
        "UPDATE memberships SET role = ? WHERE list_id = ? AND user_id = ?",
        (body.role, list_id, user_id),
    )
    conn.commit()
    data = list_json(conn, row)
    data["members"] = members_json(conn, row)
    return data


# ------------------------------------------------------------------ items (US2/3)


@router.get("/lists/{list_id}/items")
def get_items(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    return [item_json(r) for r in live_items(conn, list_id)]


@router.post("/lists/{list_id}/items")
def add_item(
    list_id: str, body: ItemIn, user=Depends(current_user), conn=Depends(get_conn)
):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    if row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    with conn:
        item, status = merge_or_create(
            conn, list_id, user["id"], body.name, body.quantity, body.unit,
            note=body.note, category=body.category, price=body.price, urgent=body.urgent,
        )
        log_activity(conn, list_id, user["id"], "item_added", item["name"])
    return JSONResponse(
        content=item_json(item), status_code=200 if status == "merged" else 201
    )


@router.patch("/items/{item_id}")
def patch_item(
    item_id: int, body: ItemPatch, user=Depends(current_user), conn=Depends(get_conn)
):
    item = item_or_404(conn, item_id)
    if item["author_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Only the author may change this item")
    list_row = list_or_404(conn, item["list_id"])
    if list_row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    fields = body.model_fields_set
    updates = {}
    if "name" in fields:
        if body.name is None:
            raise HTTPException(status_code=422, detail="name must be a string")
        updates["name"] = body.name
    if "quantity" in fields:
        if body.quantity is None:
            raise HTTPException(status_code=422, detail="quantity must be an integer")
        updates["quantity"] = body.quantity
    if "note" in fields:
        updates["note"] = body.note
    if "category" in fields:
        if body.category is None:
            raise HTTPException(status_code=422, detail="category must be a string")
        updates["category"] = body.category
    if "unit" in fields:
        if body.unit is None:
            raise HTTPException(status_code=422, detail="unit must be a string")
        updates["unit"] = body.unit
    if "price" in fields:
        updates["price"] = body.price
    if "urgent" in fields:
        if body.urgent is None:
            raise HTTPException(status_code=422, detail="urgent must be a boolean")
        updates["urgent"] = int(body.urgent)
    if updates:
        sets = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(f"UPDATE items SET {sets} WHERE id = ?", (*updates.values(), item_id))
        conn.commit()
    return item_json(fetch_item(conn, item_id))


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    item = item_or_404(conn, item_id)
    if item["author_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Only the author may delete this item")
    list_row = list_or_404(conn, item["list_id"])
    if list_row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    with conn:
        conn.execute("UPDATE items SET deleted_at = ? WHERE id = ?", (now_iso(), item_id))
        log_activity(conn, item["list_id"], user["id"], "item_deleted", item["name"])


@router.post("/items/{item_id}/restore")
def restore_item(item_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    item = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if item is None or item["deleted_at"] is None:
        raise HTTPException(status_code=404, detail="Item is not deleted")
    if item["author_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Only the author may restore this item")
    list_row = list_or_404(conn, item["list_id"])
    if list_row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    with conn:
        target = conn.execute(
            "SELECT * FROM items WHERE list_id = ? AND author_id = ? AND deleted_at IS NULL"
            " AND bought = 0 AND unavailable = 0 AND unit = ? AND LOWER(TRIM(name)) = LOWER(?)",
            (item["list_id"], item["author_id"], item["unit"], item["name"]),
        ).fetchone()
        if target is not None:
            # merge into the existing to-buy line, then destroy the deleted row for good
            new_quantity = min(target["quantity"] + item["quantity"], 99)
            new_urgent = 1 if (target["urgent"] or item["urgent"]) else 0
            conn.execute(
                "UPDATE items SET quantity = ?, urgent = ? WHERE id = ?",
                (new_quantity, new_urgent, target["id"]),
            )
            conn.execute("DELETE FROM comments WHERE item_id = ?", (item_id,))
            conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
            log_activity(conn, item["list_id"], user["id"], "item_restored", item["name"])
            return item_json(fetch_item(conn, target["id"]))
        conn.execute(
            "UPDATE items SET deleted_at = NULL, bought = 0, unavailable = 0 WHERE id = ?",
            (item_id,),
        )
        log_activity(conn, item["list_id"], user["id"], "item_restored", item["name"])
    return item_json(fetch_item(conn, item_id))


@router.get("/lists/{list_id}/deleted")
def get_deleted(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    rows = conn.execute(
        _ITEM_SELECT + " WHERE i.list_id = ? AND i.deleted_at IS NOT NULL"
        " ORDER BY i.deleted_at DESC, i.id DESC",
        (list_id,),
    ).fetchall()
    return [deleted_item_json(r) for r in rows]


# ------------------------------------------------------------ flags (US4/US15)


def _set_flag(conn, item_id: int, flag: str, value: bool, user, actions):
    item = item_or_404(conn, item_id)
    list_row = list_or_404(conn, item["list_id"])
    require_shopper_or_helper(conn, list_row, user)
    if list_row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    flip = bool(item[flag]) != value
    other = "unavailable" if flag == "bought" else "bought"
    with conn:
        conn.execute(f"UPDATE items SET {flag} = ? WHERE id = ?", (int(value), item_id))
        if value:
            conn.execute(f"UPDATE items SET {other} = 0 WHERE id = ?", (item_id,))
        if flip:
            log_activity(conn, item["list_id"], user["id"], actions[0 if value else 1], item["name"])
    return item_json(fetch_item(conn, item_id))


@router.put("/items/{item_id}/bought")
def set_bought(
    item_id: int, body: BoughtIn, user=Depends(current_user), conn=Depends(get_conn)
):
    return _set_flag(conn, item_id, "bought", body.bought, user, ("item_bought", "item_unbought"))


@router.put("/items/{item_id}/unavailable")
def set_unavailable(
    item_id: int, body: UnavailableIn, user=Depends(current_user), conn=Depends(get_conn)
):
    return _set_flag(
        conn, item_id, "unavailable", body.unavailable, user,
        ("item_unavailable", "item_available"),
    )


# ---------------------------------------------------------------- comments (US16)


@router.post("/items/{item_id}/comments", status_code=201)
def add_comment(
    item_id: int, body: CommentIn, user=Depends(current_user), conn=Depends(get_conn)
):
    item = item_or_404(conn, item_id)
    list_row = list_or_404(conn, item["list_id"])
    require_member(conn, list_row, user)
    if list_row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    cur = conn.execute(
        "INSERT INTO comments (item_id, text, author_id, created_at) VALUES (?, ?, ?, ?)",
        (item_id, body.text, user["id"], now_iso()),
    )
    conn.commit()
    row = conn.execute(
        "SELECT c.*, u.name AS author_name FROM comments c JOIN users u ON u.id = c.author_id"
        " WHERE c.id = ?",
        (cur.lastrowid,),
    ).fetchone()
    return comment_json(row)


@router.get("/items/{item_id}/comments")
def get_comments(item_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    item = item_or_404(conn, item_id)
    list_row = list_or_404(conn, item["list_id"])
    require_member(conn, list_row, user)
    rows = conn.execute(
        "SELECT c.*, u.name AS author_name FROM comments c JOIN users u ON u.id = c.author_id"
        " WHERE c.item_id = ? ORDER BY c.id",
        (item_id,),
    ).fetchall()
    return [comment_json(r) for r in rows]


# ------------------------------------------------------------------- trips (US5/6)


@router.post("/lists/{list_id}/trips", status_code=201)
def finish_trip(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    require_shopper_or_helper(conn, row, user)
    if row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    bought = conn.execute(
        _ITEM_SELECT + " WHERE i.list_id = ? AND i.bought = 1 AND i.deleted_at IS NULL"
        " ORDER BY i.id",
        (list_id,),
    ).fetchall()
    if not bought:
        raise HTTPException(status_code=409, detail="Nothing is bought")
    total = sum((it["price"] or 0) * it["quantity"] for it in bought)
    with conn:
        cur = conn.execute(
            "INSERT INTO trips (list_id, finished_at, total) VALUES (?, ?, ?)",
            (list_id, now_iso(), total),
        )
        trip_id = cur.lastrowid
        names = []
        for it in bought:
            comments = conn.execute(
                "SELECT c.text, u.name AS author_name FROM comments c"
                " JOIN users u ON u.id = c.author_id WHERE c.item_id = ? ORDER BY c.id",
                (it["id"],),
            ).fetchall()
            conn.execute(
                "INSERT INTO trip_items (trip_id, name, quantity, unit, note, category, price,"
                " author_name, comments_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    trip_id, it["name"], it["quantity"], it["unit"], it["note"],
                    it["category"], it["price"], it["author_name"],
                    json.dumps([dict(c) for c in comments]),
                ),
            )
            # bought items leave the list for good (US-05); their comments go with them
            conn.execute("DELETE FROM comments WHERE item_id = ?", (it["id"],))
            conn.execute("DELETE FROM items WHERE id = ?", (it["id"],))
            names.append(it["name"])
        # every item that stays is to be bought again (US-15)
        conn.execute(
            "UPDATE items SET unavailable = 0 WHERE list_id = ? AND deleted_at IS NULL",
            (list_id,),
        )
        log_activity(conn, list_id, user["id"], "trip_finished", ", ".join(names))
    trip_row = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    return trip_json(conn, trip_row)


@router.get("/lists/{list_id}/trips")
def get_trips(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    trips = conn.execute(
        "SELECT * FROM trips WHERE list_id = ? ORDER BY id DESC", (list_id,)
    ).fetchall()
    return [trip_json(conn, t) for t in trips]


@router.post("/trips/{trip_id}/readd")
def readd_trip(trip_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    list_row = list_or_404(conn, trip["list_id"])
    require_member(conn, list_row, user)
    if list_row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    trip_items = conn.execute(
        "SELECT * FROM trip_items WHERE trip_id = ? ORDER BY id", (trip_id,)
    ).fetchall()
    with conn:
        for ti in trip_items:
            # re-added items are never urgent on their own (US-19)
            merge_or_create(
                conn, list_row["id"], user["id"], ti["name"], ti["quantity"], ti["unit"],
                note=ti["note"], category=ti["category"], price=ti["price"], urgent=False,
            )
        log_activity(
            conn, list_row["id"], user["id"], "trip_readded",
            ", ".join(ti["name"] for ti in trip_items),
        )
    return [item_json(r) for r in live_items(conn, list_row["id"])]


# ------------------------------------------------- summary, frequent, activity


@router.get("/lists/{list_id}/summary")
def get_summary(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    items = conn.execute(
        "SELECT * FROM items WHERE list_id = ? AND deleted_at IS NULL", (list_id,)
    ).fetchall()
    to_buy = bought_sum = 0
    unpriced = urgent = 0
    for it in items:
        if it["unavailable"]:
            continue
        money = (it["price"] or 0) * it["quantity"]
        if it["bought"]:
            bought_sum += money
        else:
            to_buy += money
            if it["urgent"]:
                urgent += 1
        if it["price"] is None:
            unpriced += 1
    budget = row["budget"]
    over_budget = budget is not None and to_buy + bought_sum > budget
    return {
        "to_buy": to_buy,
        "bought": bought_sum,
        "unpriced": unpriced,
        "budget": budget,
        "over_budget": over_budget,
        "urgent": urgent,
    }


@router.get("/lists/{list_id}/frequent")
def get_frequent(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    rows = conn.execute(
        "SELECT ti.name, ti.unit, ti.trip_id, ti.quantity, t.id AS tid"
        " FROM trip_items ti JOIN trips t ON t.id = ti.trip_id WHERE t.list_id = ?",
        (list_id,),
    ).fetchall()
    groups = {}
    for r in rows:
        key = (r["name"].strip().lower(), r["unit"])
        g = groups.setdefault(
            key, {"name": r["name"], "unit": r["unit"], "trips": set(), "quantity": 0, "tid": -1}
        )
        g["trips"].add(r["trip_id"])
        g["quantity"] += r["quantity"]
        if r["tid"] > g["tid"]:  # the newest trip containing the group spells the name
            g["tid"] = r["tid"]
            g["name"] = r["name"]
    entries = [
        {"name": g["name"], "unit": g["unit"], "trips": len(g["trips"]), "quantity": g["quantity"]}
        for g in groups.values()
    ]
    entries.sort(key=lambda e: (-e["trips"], -e["quantity"], e["name"].lower(), e["unit"]))
    return entries[:5]


@router.get("/lists/{list_id}/activity")
def get_activity(list_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    rows = conn.execute(
        "SELECT a.id, a.at, u.name AS user_name, a.action, a.subject FROM activity a"
        " JOIN users u ON u.id = a.user_id WHERE a.list_id = ? ORDER BY a.id DESC LIMIT 50",
        (list_id,),
    ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- templates (US18)


@router.post("/lists/{list_id}/templates", status_code=201)
def save_template(
    list_id: str, body: TemplateNameIn, user=Depends(current_user), conn=Depends(get_conn)
):
    row = list_or_404(conn, list_id)
    require_member(conn, row, user)
    # saving works when the list is archived (US-18)
    items = conn.execute(
        "SELECT * FROM items WHERE list_id = ? AND deleted_at IS NULL AND bought = 0"
        " AND unavailable = 0 ORDER BY id",
        (list_id,),
    ).fetchall()
    if not items:
        raise HTTPException(status_code=409, detail="Nothing to buy")
    with conn:
        cur = conn.execute(
            "INSERT INTO templates (user_id, name, created_at) VALUES (?, ?, ?)",
            (user["id"], body.name, now_iso()),
        )
        for it in items:
            conn.execute(
                "INSERT INTO template_items (template_id, name, quantity, unit, note,"
                " category, price) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (cur.lastrowid, it["name"], it["quantity"], it["unit"], it["note"],
                 it["category"], it["price"]),
            )
    tpl = conn.execute("SELECT * FROM templates WHERE id = ?", (cur.lastrowid,)).fetchone()
    return template_json(conn, tpl)


@router.get("/templates")
def my_templates(user=Depends(current_user), conn=Depends(get_conn)):
    rows = conn.execute(
        "SELECT * FROM templates WHERE user_id = ? ORDER BY id", (user["id"],)
    ).fetchall()
    return [template_json(conn, t) for t in rows]


@router.post("/lists/{list_id}/templates/{template_id}/use")
def use_template(
    list_id: str, template_id: int, user=Depends(current_user), conn=Depends(get_conn)
):
    tpl = conn.execute("SELECT * FROM templates WHERE id = ?", (template_id,)).fetchone()
    if tpl is None or tpl["user_id"] != user["id"]:
        raise HTTPException(status_code=404, detail="Template not found")
    list_row = list_or_404(conn, list_id)
    require_member(conn, list_row, user)
    if list_row["archived"]:
        raise HTTPException(status_code=409, detail="List is archived")
    items = conn.execute(
        "SELECT * FROM template_items WHERE template_id = ? ORDER BY id", (template_id,)
    ).fetchall()
    with conn:
        for ti in items:
            # template items are never urgent on their own (US-19)
            merge_or_create(
                conn, list_row["id"], user["id"], ti["name"], ti["quantity"], ti["unit"],
                note=ti["note"], category=ti["category"], price=ti["price"], urgent=False,
            )
        log_activity(conn, list_row["id"], user["id"], "template_used", tpl["name"])
    return [item_json(r) for r in live_items(conn, list_row["id"])]


@router.delete("/templates/{template_id}", status_code=204)
def delete_template(template_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    tpl = conn.execute("SELECT * FROM templates WHERE id = ?", (template_id,)).fetchone()
    if tpl is None or tpl["user_id"] != user["id"]:
        raise HTTPException(status_code=404, detail="Template not found")
    with conn:
        conn.execute("DELETE FROM template_items WHERE template_id = ?", (template_id,))
        conn.execute("DELETE FROM templates WHERE id = ?", (template_id,))