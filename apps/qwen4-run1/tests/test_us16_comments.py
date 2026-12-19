"""API tests for US-16.1–US-16.4: comments on items (T071)."""

import sqlite3

import app.db
from conftest import add_item, auth, buy_item, create_list, join_list, register


def _shared(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _comment(client, user, item_id, text):
    return client.post(f"/api/items/{item_id}/comments", json={"text": text}, headers=auth(user))


def _read(client, user, item_id):
    return client.get(f"/api/items/{item_id}/comments", headers=auth(user))


def _actions():
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        return conn.execute("SELECT action FROM activity ORDER BY id").fetchall()
    finally:
        conn.close()


def test_comment_write(client):
    anna, bob, week = _shared(client)
    item = add_item(client, anna, week["id"], name="Milk").json()

    # Bob comments on Anna's item: 201, trimmed text, Bob as author
    r = _comment(client, bob, item["id"], "  which one?  ")
    assert r.status_code == 201
    body = r.json()
    assert body["text"] == "which one?"
    assert body["author_id"] == bob["id"]
    assert body["author_name"] == "Bob"
    assert body["created_at"]

    # empty or >300-char text → 422
    assert _comment(client, bob, item["id"], "").status_code == 422
    assert _comment(client, bob, item["id"], "   ").status_code == 422
    assert _comment(client, bob, item["id"], "x" * 301).status_code == 422
    # 300 chars is fine
    assert _comment(client, bob, item["id"], "x" * 300).status_code == 201

    # no activity entries for comments (not in the FR-129 table)
    assert not [a for a in _actions() if "comment" in a[0]]


def test_comment_read_order_and_count(client):
    anna, bob, week = _shared(client)
    item = add_item(client, anna, week["id"], name="Milk").json()
    fresh = add_item(client, anna, week["id"], name="Bread").json()

    assert _comment(client, anna, item["id"], "first").status_code == 201
    assert _comment(client, bob, item["id"], "second").status_code == 201

    # oldest first
    texts = [c["text"] for c in _read(client, anna, item["id"]).json()]
    assert texts == ["first", "second"]

    # the item carries the count; a new item has 0
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    counts = {i["name"]: i["comments"] for i in items}
    assert counts == {"Milk": 2, "Bread": 0}
    assert fresh["comments"] == 0


def test_comment_permissions(client):
    anna, bob, week = _shared(client)
    outsider = register(client, "Otl").json()
    item = add_item(client, anna, week["id"], name="Milk").json()
    assert _comment(client, bob, item["id"], "hello").status_code == 201

    # a non-joined user → 403 on read and write
    assert _read(client, outsider, item["id"]).status_code == 403
    assert _comment(client, outsider, item["id"], "hey").status_code == 403

    # unknown item → 404
    assert _read(client, anna, 99999).status_code == 404
    assert _comment(client, anna, 99999, "x").status_code == 404

    # deleted item → 404 (R14.4)
    client.delete(f"/api/items/{item['id']}", headers=auth(anna))
    assert _read(client, anna, item["id"]).status_code == 404
    assert _comment(client, bob, item["id"], "x").status_code == 404


def test_archived_read_but_no_write(client):
    anna, bob, week = _shared(client)
    item = add_item(client, anna, week["id"], name="Milk").json()
    assert _comment(client, bob, item["id"], "hello").status_code == 201

    assert client.patch(
        f"/api/lists/{week['id']}", json={"archived": True}, headers=auth(anna)
    ).status_code == 200

    # writing → 409; reading still works (FR-101)
    assert _comment(client, bob, item["id"], "again").status_code == 409
    r = _read(client, bob, item["id"])
    assert r.status_code == 200
    assert [c["text"] for c in r.json()] == ["hello"]


def test_trip_snapshot_has_comments(client):
    anna, bob, week = _shared(client)
    item = add_item(client, anna, week["id"], name="Milk").json()
    assert _comment(client, anna, item["id"], "oat").status_code == 201
    assert _comment(client, bob, item["id"], "which brand?").status_code == 201
    assert buy_item(client, anna, item["id"], True).status_code == 200

    trip = client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).json()
    assert len(trip["items"]) == 1
    # both comments with text and author name, oldest first (US-16.4)
    assert trip["items"][0]["comments"] == [
        {"text": "oat", "author_name": "Anna"},
        {"text": "which brand?", "author_name": "Bob"},
    ]