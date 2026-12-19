"""API tests for US-09.1–US-09.4: members and list title (T043)."""

import sqlite3

import app.db
from conftest import add_item, auth, create_list, join_list, register


def _shared_list(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _actions():
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        return conn.execute(
            "SELECT u.name, a.action, a.subject FROM activity a JOIN users u ON u.id = a.user_id ORDER BY a.id"
        ).fetchall()
    finally:
        conn.close()


def _patch_list(client, user, list_id, **fields):
    return client.patch(f"/api/lists/{list_id}", json=fields, headers=auth(user))


def _remove(client, actor, list_id, user_id):
    return client.delete(f"/api/lists/{list_id}/members/{user_id}", headers=auth(actor))


def test_shopper_renames(client):
    anna, bob, week = _shared_list(client)
    r = _patch_list(client, anna, week["id"], title="  Weekend  ")
    assert r.status_code == 200
    assert r.json()["title"] == "Weekend"
    # also in GET /api/lists/{id}
    assert client.get(f"/api/lists/{week['id']}", headers=auth(anna)).json()["title"] == "Weekend"
    # a member gets 403; an empty title 422
    assert _patch_list(client, bob, week["id"], title="Nope").status_code == 403
    assert _patch_list(client, anna, week["id"], title="").status_code == 422
    assert _patch_list(client, anna, week["id"], title="   ").status_code == 422
    assert _patch_list(client, anna, week["id"], title="x" * 61).status_code == 422
    # activity: list_renamed with the new title
    assert ("Anna", "list_renamed", "Weekend") in _actions()


def test_shopper_removes_member(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()

    r = _remove(client, anna, week["id"], bob["id"])
    assert r.status_code == 204

    # Bob loses access everywhere; the list leaves his lists
    assert client.get(f"/api/lists/{week['id']}", headers=auth(bob)).status_code == 403
    assert client.get(f"/api/lists/{week['id']}/items", headers=auth(bob)).status_code == 403
    assert client.get("/api/lists", headers=auth(bob)).json() == []
    # Bob's items stay in the list with Bob's name
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert items[0]["name"] == "Milk"
    assert items[0]["author_name"] == "Bob"
    # activity: member_removed with the removed person's name
    assert ("Anna", "member_removed", "Bob") in _actions()


def test_leave_remove_rules(client):
    anna, bob, week = _shared_list(client)
    carl = register(client, "Carl").json()

    # Bob leaves: 204, no longer in members
    r = client.post(f"/api/lists/{week['id']}/leave", headers=auth(bob))
    assert r.status_code == 204
    members = client.get(f"/api/lists/{week['id']}", headers=auth(anna)).json()["members"]
    assert [m["name"] for m in members] == ["Anna"]
    assert ("Bob", "member_left", None) in _actions()

    # the shopper gets 409 when leaving
    assert client.post(f"/api/lists/{week['id']}/leave", headers=auth(anna)).status_code == 409
    # a non-member gets 403
    assert client.post(f"/api/lists/{week['id']}/leave", headers=auth(carl)).status_code == 403

    # removing a user who is not a member → 404
    assert _remove(client, anna, week["id"], carl["id"]).status_code == 404
    # a member gets 403 when removing someone
    join_list(client, bob, week["id"])
    assert _remove(client, bob, week["id"], carl["id"]).status_code == 403
    # removing the shopper as target → 409
    assert _remove(client, anna, week["id"], anna["id"]).status_code == 409


def test_removed_user_joins_again(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk")
    _remove(client, anna, week["id"], bob["id"])
    assert join_list(client, bob, week["id"]).status_code == 200
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(bob)).json()
    assert [i["name"] for i in items] == ["Milk"]