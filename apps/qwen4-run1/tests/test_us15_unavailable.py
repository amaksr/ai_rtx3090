"""API tests for US-15.1–US-15.4: the unavailable flag (T067)."""

import sqlite3

import app.db
from conftest import add_item, auth, buy_item, create_list, join_list, register


def _set_unavailable(client, user, item_id, unavailable):
    return client.put(
        f"/api/items/{item_id}/unavailable",
        json={"unavailable": unavailable},
        headers=auth(user),
    )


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


def test_unavailable_flag_permissions(client):
    anna, bob, carl, week = _shared(client)
    # make Bob a helper, Carl stays a member
    assert (
        client.put(
            f"/api/lists/{week['id']}/members/{bob['id']}/role",
            json={"role": "helper"},
            headers=auth(anna),
        ).status_code
        == 200
    )

    item = add_item(client, anna, week["id"], name="Milk").json()
    # a new item has unavailable false
    assert item["unavailable"] is False

    # the shopper sets it, a helper clears it: 200 each time
    r = _set_unavailable(client, anna, item["id"], True)
    assert r.status_code == 200 and r.json()["unavailable"] is True
    r = _set_unavailable(client, bob, item["id"], False)
    assert r.status_code == 200 and r.json()["unavailable"] is False

    # a member → 403; "maybe" → 422; unknown item → 404
    assert _set_unavailable(client, carl, item["id"], True).status_code == 403
    assert _set_unavailable(client, anna, item["id"], "maybe").status_code == 422
    assert _set_unavailable(client, anna, 99999, True).status_code == 404

    # activity: item_unavailable / item_available, subject = item name (FR-130)
    acts = _actions()
    assert ("Anna", "item_unavailable", "Milk") in acts
    assert ("Bob", "item_available", "Milk") in acts


def test_mutual_exclusion(client):
    anna, bob, carl, week = _shared(client)
    item = add_item(client, anna, week["id"], name="Milk").json()

    # marking a bought item unavailable makes bought false
    assert buy_item(client, anna, item["id"], True).status_code == 200
    r = _set_unavailable(client, anna, item["id"], True)
    assert r.status_code == 200
    assert r.json()["bought"] is False and r.json()["unavailable"] is True
    # ... and only its own entry: no item_unbought alongside
    assert not [a for a in _actions() if a[1] == "item_unbought"]

    # marking it bought again makes unavailable false
    r = buy_item(client, anna, item["id"], True)
    assert r.status_code == 200
    assert r.json()["bought"] is True and r.json()["unavailable"] is False
    # only item_bought, no item_available alongside
    assert not [a for a in _actions() if a[1] == "item_available"]


def test_summary_excludes_unavailable(client):
    anna, bob, carl, week = _shared(client)
    milk = add_item(
        client, anna, week["id"], name="Milk", quantity=2, price=125
    ).json()
    bread = add_item(client, anna, week["id"], name="Bread", price=200).json()
    eggs = add_item(client, anna, week["id"], name="Eggs").json()
    assert _set_unavailable(client, anna, bread["id"], True).status_code == 200
    assert _set_unavailable(client, anna, eggs["id"], True).status_code == 200

    s = client.get(f"/api/lists/{week['id']}/summary", headers=auth(anna)).json()
    assert s["to_buy"] == 250  # Milk 2 × 125 only
    assert s["bought"] == 0
    assert s["unpriced"] == 0
    assert milk["unavailable"] is False


def test_no_merge_and_trip_reset(client):
    anna, bob, carl, week = _shared(client)
    # Bob's Milk becomes unavailable
    milk = add_item(client, bob, week["id"], name="Milk").json()
    assert _set_unavailable(client, anna, milk["id"], True).status_code == 200

    # Bob's new request for Milk → 201, no merge (FR-095)
    r = add_item(client, bob, week["id"], name="Milk")
    assert r.status_code == 201

    # a trip with another item: after it, every remaining item is available again
    bread = add_item(client, anna, week["id"], name="Bread").json()
    assert buy_item(client, anna, bread["id"], True).status_code == 200
    assert (
        client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).status_code
        == 201
    )
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert [i["name"] for i in items] == ["Milk", "Milk"]
    assert all(i["unavailable"] is False for i in items)