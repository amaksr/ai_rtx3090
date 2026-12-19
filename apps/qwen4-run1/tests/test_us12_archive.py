"""API tests for US-12.1–US-12.3: archiving a list (T055).

An archived list is read-only: writes return 409 and change nothing; reads keep
working. The guard tests for endpoints that arrive with later stories
(unavailable, comments, restore, template use) live in their own test files
(T067, T071, T075, T079) and are re-audited in T089.
"""

import sqlite3

import app.db
from conftest import add_item, auth, buy_item, create_list, join_list, register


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


def _archive(client, anna, week):
    r = _patch_list(client, anna, week["id"], archived=True)
    assert r.status_code == 200
    assert r.json()["archived"] is True


def test_archived_flag_rules(client):
    anna, bob, week = _shared_list(client)
    assert week["archived"] is False

    r = _patch_list(client, anna, week["id"], archived=True)
    assert r.status_code == 200
    assert r.json()["archived"] is True

    # a member gets 403; "yes" → 422
    assert _patch_list(client, bob, week["id"], archived=False).status_code == 403
    assert _patch_list(client, anna, week["id"], archived="yes").status_code == 422

    # activity entries with subject null
    assert ("Anna", "list_archived", None) in _actions()


def test_archived_list_refuses_writes(client):
    anna, bob, week = _shared_list(client)
    milk = add_item(client, bob, week["id"], name="Milk").json()
    buy_item(client, anna, milk["id"], True)
    trip = client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).json()
    bread = add_item(client, bob, week["id"], name="Bread").json()  # stays in the list
    _archive(client, anna, week)

    # every write is refused with 409 and changes nothing
    assert add_item(client, bob, week["id"], name="Eggs").status_code == 409
    assert client.patch(f"/api/items/{bread['id']}", json={"quantity": 5}, headers=auth(bob)).status_code == 409
    assert client.delete(f"/api/items/{bread['id']}", headers=auth(bob)).status_code == 409
    assert buy_item(client, anna, bread["id"], True).status_code == 409
    assert client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).status_code == 409
    assert client.post(f"/api/trips/{trip['id']}/readd", headers=auth(bob)).status_code == 409
    carl = register(client, "Carl").json()
    assert join_list(client, carl, week["id"]).status_code == 409

    # reads still work
    assert client.get(f"/api/lists/{week['id']}", headers=auth(anna)).status_code == 200
    assert client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).status_code == 200
    assert client.get(f"/api/lists/{week['id']}/trips", headers=auth(anna)).status_code == 200
    assert client.get(f"/api/lists/{week['id']}/summary", headers=auth(anna)).status_code == 200
    assert client.get(f"/api/lists/{week['id']}/frequent", headers=auth(anna)).status_code == 200


def test_patch_list_never_409s_and_restore_works(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk")
    _archive(client, anna, week)

    # PATCH /api/lists/{id} itself works while archived — that is the restore path
    r = _patch_list(client, anna, week["id"], archived=False)
    assert r.status_code == 200
    assert r.json()["archived"] is False

    # after restore, adding an item works again
    assert add_item(client, bob, week["id"], name="Eggs").status_code == 201
    assert ("Anna", "list_restored", None) in _actions()


def test_archived_lists_still_listed(client):
    anna, bob, week = _shared_list(client)
    _archive(client, anna, week)
    lists = client.get("/api/lists", headers=auth(anna)).json()
    assert [lst["id"] for lst in lists] == [week["id"]]
    assert lists[0]["archived"] is True