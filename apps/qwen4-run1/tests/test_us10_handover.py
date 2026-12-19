"""API tests for US-10.1–US-10.3: handing over the shopper role (T047)."""

import sqlite3

import app.db
from conftest import add_item, auth, buy_item, create_list, join_list, register


def _handover(client, actor, list_id, user_id):
    return client.put(
        f"/api/lists/{list_id}/owner", json={"user_id": user_id}, headers=auth(actor)
    )


def _actions():
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        return conn.execute(
            "SELECT u.name, a.action, a.subject FROM activity a JOIN users u ON u.id = a.user_id ORDER BY a.id"
        ).fetchall()
    finally:
        conn.close()


def test_handover_reorders_members(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    carl = register(client, "Carl").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    join_list(client, carl, week["id"])

    r = _handover(client, anna, week["id"], bob["id"])
    assert r.status_code == 200
    body = r.json()
    assert body["owner_id"] == bob["id"]
    # Bob, then Carl, then Anna (former shopper last, as if just joined)
    assert [m["name"] for m in body["members"]] == ["Bob", "Carl", "Anna"]
    assert [m["role"] for m in body["members"]] == ["shopper", "member", "member"]

    # one shopper_changed entry with the new shopper's name
    assert ("Anna", "shopper_changed", "Bob") in _actions()


def test_powers_move(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    item = add_item(client, anna, week["id"], name="Milk").json()
    buy_item(client, anna, item["id"], True)

    assert _handover(client, anna, week["id"], bob["id"]).status_code == 200

    # Anna (now a member) is refused; Bob can do both
    assert buy_item(client, anna, item["id"], False).status_code == 403
    assert client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).status_code == 403
    # Anna's items keep their author (checked on an item that stays)
    add_item(client, anna, week["id"], name="Eggs")
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(bob)).json()
    assert [i["author_name"] for i in items] == ["Anna", "Anna"]
    assert client.post(f"/api/lists/{week['id']}/trips", headers=auth(bob)).status_code == 201


def test_handover_invalid(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    carl = register(client, "Carl").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])

    # handing over to a non-member → 422
    assert _handover(client, anna, week["id"], carl["id"]).status_code == 422
    # a member doing it → 403
    assert _handover(client, bob, week["id"], anna["id"]).status_code == 403
    # unknown list → 404
    assert _handover(client, anna, "nope", bob["id"]).status_code == 404