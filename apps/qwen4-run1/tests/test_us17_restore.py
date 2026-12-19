"""API tests for US-17.1–US-17.5: restoring deleted items (T075)."""

import sqlite3

import app.db
from conftest import add_item, auth, buy_item, create_list, join_list, register


def _shared(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _deleted(client, user, list_id):
    return client.get(f"/api/lists/{list_id}/deleted", headers=auth(user)).json()


def _names(rows):
    return [i["name"] for i in rows]


def _restore(client, user, item_id):
    return client.post(f"/api/items/{item_id}/restore", headers=auth(user))


def _actions():
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        return conn.execute(
            "SELECT u.name, a.action, a.subject FROM activity a JOIN users u ON u.id = a.user_id ORDER BY a.id"
        ).fetchall()
    finally:
        conn.close()


def test_deleted_list(client):
    anna, bob, week = _shared(client)
    milk = add_item(client, bob, week["id"], name="Milk").json()
    bread = add_item(client, bob, week["id"], name="Bread").json()
    assert client.delete(f"/api/items/{milk['id']}", headers=auth(bob)).status_code == 204
    assert client.delete(f"/api/items/{bread['id']}", headers=auth(bob)).status_code == 204

    # both in "deleted", last deleted first; neither in the items
    deleted = _deleted(client, anna, week["id"])
    assert _names(deleted) == ["Bread", "Milk"]
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert _names(items) == []

    # and out of the summary
    s = client.get(f"/api/lists/{week['id']}/summary", headers=auth(anna)).json()
    assert s["to_buy"] == 0 and s["bought"] == 0 and s["unpriced"] == 0


def test_deleted_item_guards(client):
    anna, bob, week = _shared(client)
    milk = add_item(client, bob, week["id"], name="Milk").json()
    assert client.delete(f"/api/items/{milk['id']}", headers=auth(bob)).status_code == 204

    # changing, marking bought, commenting on or re-deleting → 404
    assert (
        client.patch(
            f"/api/items/{milk['id']}", json={"quantity": 2}, headers=auth(bob)
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"/api/items/{milk['id']}/bought",
            json={"bought": True},
            headers=auth(bob),
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/items/{milk['id']}/comments",
            json={"text": "x"},
            headers=auth(bob),
        ).status_code
        == 404
    )
    assert client.get(f"/api/items/{milk['id']}/comments", headers=auth(bob)).status_code == 404
    assert client.delete(f"/api/items/{milk['id']}", headers=auth(bob)).status_code == 404


def test_restore_plain(client):
    anna, bob, week = _shared(client)
    milk = add_item(
        client,
        bob,
        week["id"],
        name="Milk",
        quantity=2,
        category="Dairy",
        price=125,
        unit="l",
    ).json()
    assert (
        client.post(
            f"/api/items/{milk['id']}/comments", json={"text": "oat"}, headers=auth(anna)
        ).status_code
        == 201
    )
    assert client.delete(f"/api/items/{milk['id']}", headers=auth(bob)).status_code == 204

    r = _restore(client, bob, milk["id"])
    assert r.status_code == 200
    body = r.json()
    # same id, quantity, unit, category, price and comment count (FR-109)
    assert body["id"] == milk["id"]
    assert body["quantity"] == 2
    assert body["unit"] == "l"
    assert body["category"] == "Dairy"
    assert body["price"] == 125
    assert body["comments"] == 1
    assert body["bought"] is False and body["unavailable"] is False

    # back in the items and out of "deleted"
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert _names(items) == ["Milk"]
    assert _deleted(client, anna, week["id"]) == []
    assert ("Bob", "item_restored", "Milk") in _actions()


def test_restore_merges(client):
    anna, bob, week = _shared(client)
    # Bob deletes Milk ×2, then adds Milk ×3 ...
    first = add_item(client, bob, week["id"], name="Milk", quantity=2).json()
    assert client.delete(f"/api/items/{first['id']}", headers=auth(bob)).status_code == 204
    second = add_item(client, bob, week["id"], name="Milk", quantity=3).json()
    # ... and restores the first: the response is the second item, quantity 5
    r = _restore(client, bob, first["id"])
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == second["id"]
    assert body["quantity"] == 5

    # one Milk in the list, "deleted" empty
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert len(items) == 1 and items[0]["quantity"] == 5
    assert _deleted(client, anna, week["id"]) == []
    # activity item_restored, also when merged (FR-110)
    assert ("Bob", "item_restored", "Milk") in _actions()


def test_restore_permissions(client):
    anna, bob, week = _shared(client)
    milk = add_item(client, bob, week["id"], name="Milk").json()
    active = add_item(client, bob, week["id"], name="Bread").json()
    assert client.delete(f"/api/items/{milk['id']}", headers=auth(bob)).status_code == 204

    # a non-author (the shopper) → 403
    assert _restore(client, anna, milk["id"]).status_code == 403
    # restoring a non-deleted or unknown id → 404
    assert _restore(client, bob, active["id"]).status_code == 404
    assert _restore(client, bob, 99999).status_code == 404

    # archived list → 409
    assert client.patch(
        f"/api/lists/{week['id']}", json={"archived": True}, headers=auth(anna)
    ).status_code == 200
    assert _restore(client, bob, milk["id"]).status_code == 409