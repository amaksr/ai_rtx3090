"""API tests for US-13.1–US-13.4: the helper role (T059)."""

import sqlite3

import app.db
from conftest import add_item, auth, buy_item, create_list, join_list, register


def _set_role(client, actor, list_id, user_id, role):
    return client.put(
        f"/api/lists/{list_id}/members/{user_id}/role",
        json={"role": role},
        headers=auth(actor),
    )


def _roles(client, user, list_id):
    body = client.get(f"/api/lists/{list_id}", headers=auth(user)).json()
    return {m["name"]: m["role"] for m in body["members"]}


def _shared(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    carl = register(client, "Carl").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    join_list(client, carl, week["id"])
    return anna, bob, carl, week


def _actions():
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        return conn.execute(
            "SELECT u.name, a.action, a.subject FROM activity a JOIN users u ON u.id = a.user_id ORDER BY a.id"
        ).fetchall()
    finally:
        conn.close()


def test_role_change_round_trip(client):
    anna, bob, carl, week = _shared(client)

    r = _set_role(client, anna, week["id"], bob["id"], "helper")
    assert r.status_code == 200
    assert {m["name"]: m["role"] for m in r.json()["members"]} == {
        "Anna": "shopper",
        "Bob": "helper",
        "Carl": "member",
    }

    r = _set_role(client, anna, week["id"], bob["id"], "member")
    assert r.status_code == 200
    assert _roles(client, anna, week["id"]) == {
        "Anna": "shopper",
        "Bob": "member",
        "Carl": "member",
    }

    # role "shopper" or anything else → 422
    assert _set_role(client, anna, week["id"], bob["id"], "shopper").status_code == 422
    assert _set_role(client, anna, week["id"], bob["id"], "admin").status_code == 422
    # user not in the list → 404; the shopper as target → 404
    outsider = register(client, "Otl").json()
    assert _set_role(client, anna, week["id"], outsider["id"], "helper").status_code == 404
    assert _set_role(client, anna, week["id"], anna["id"], "member").status_code == 404
    # a member acting → 403; unknown list → 404
    assert _set_role(client, bob, week["id"], carl["id"], "helper").status_code == 403
    assert _set_role(client, anna, "nope", bob["id"], "helper").status_code == 404

    # no activity entry for a role change (not in the FR-129 table)
    assert not [a for a in _actions() if a[1] in ("role_changed", "member_role_changed")]


def test_helper_powers(client):
    anna, bob, carl, week = _shared(client)
    item = add_item(client, anna, week["id"], name="Milk").json()

    assert _set_role(client, anna, week["id"], bob["id"], "helper").status_code == 200
    # a helper marks someone else's item bought and finishes the trip
    assert buy_item(client, bob, item["id"], True).status_code == 200
    assert client.post(f"/api/lists/{week['id']}/trips", headers=auth(bob)).status_code == 201

    # once a member again, the same person gets 403 for both
    add_item(client, anna, week["id"], name="Eggs")
    assert _set_role(client, anna, week["id"], bob["id"], "member").status_code == 200
    item2 = add_item(client, anna, week["id"], name="Bread").json()
    assert buy_item(client, bob, item2["id"], True).status_code == 403
    assert client.post(f"/api/lists/{week['id']}/trips", headers=auth(bob)).status_code == 403


def test_helper_limits(client):
    anna, bob, carl, week = _shared(client)
    item = add_item(client, anna, week["id"], name="Milk").json()
    assert _set_role(client, anna, week["id"], bob["id"], "helper").status_code == 200

    # shopper-only list actions → 403
    assert client.patch(
        f"/api/lists/{week['id']}", json={"budget": 500}, headers=auth(bob)
    ).status_code == 403
    assert client.patch(
        f"/api/lists/{week['id']}", json={"title": "New"}, headers=auth(bob)
    ).status_code == 403
    assert client.patch(
        f"/api/lists/{week['id']}", json={"archived": True}, headers=auth(bob)
    ).status_code == 403
    assert client.delete(
        f"/api/lists/{week['id']}/members/{carl['id']}", headers=auth(bob)
    ).status_code == 403
    assert client.put(
        f"/api/lists/{week['id']}/owner", json={"user_id": bob["id"]}, headers=auth(bob)
    ).status_code == 403

    # someone else's item: changing and deleting → 403
    assert client.patch(
        f"/api/items/{item['id']}", json={"quantity": 5}, headers=auth(bob)
    ).status_code == 403
    assert client.delete(f"/api/items/{item['id']}", headers=auth(bob)).status_code == 403

    # the helper's own items are fine
    own = add_item(client, bob, week["id"], name="Tea").json()
    assert client.patch(
        f"/api/items/{own['id']}", json={"quantity": 2}, headers=auth(bob)
    ).status_code == 200
    assert client.delete(f"/api/items/{own['id']}", headers=auth(bob)).status_code == 204


def test_handover_to_helper(client):
    anna, bob, carl, week = _shared(client)
    item = add_item(client, anna, week["id"], name="Milk").json()
    assert _set_role(client, anna, week["id"], bob["id"], "helper").status_code == 200

    r = client.put(
        f"/api/lists/{week['id']}/owner", json={"user_id": bob["id"]}, headers=auth(anna)
    )
    assert r.status_code == 200
    assert [m["name"] for m in r.json()["members"]] == ["Bob", "Carl", "Anna"]
    assert _roles(client, bob, week["id"]) == {
        "Bob": "shopper",
        "Carl": "member",
        "Anna": "member",
    }
    # Anna (now a member) gets 403 when marking an item bought
    assert buy_item(client, anna, item["id"], True).status_code == 403

    # a helper who is removed and joins again is a member
    dan = register(client, "Dan").json()
    join_list(client, dan, week["id"])
    assert _set_role(client, bob, week["id"], dan["id"], "helper").status_code == 200
    assert _roles(client, bob, week["id"])["Dan"] == "helper"
    assert client.delete(
        f"/api/lists/{week['id']}/members/{dan['id']}", headers=auth(bob)
    ).status_code == 204
    assert join_list(client, dan, week["id"]).status_code == 200
    assert _roles(client, bob, week["id"])["Dan"] == "member"