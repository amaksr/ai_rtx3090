"""API tests for US-19.1–US-19.3: urgent items (T083)."""

from conftest import add_item, auth, buy_item, create_list, join_list, register


def _shared(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _set_unavailable(client, user, item_id):
    return client.put(
        f"/api/items/{item_id}/unavailable",
        json={"unavailable": True},
        headers=auth(user),
    )


def test_urgent_flag(client):
    anna, bob, week = _shared(client)

    # a new item has urgent false ...
    item = add_item(client, anna, week["id"], name="Milk").json()
    assert item["urgent"] is False
    # ... an item added with true returns it
    urgent = add_item(client, anna, week["id"], name="Bread", urgent=True).json()
    assert urgent["urgent"] is True

    # the author changes it with PATCH
    r = client.patch(
        f"/api/items/{item['id']}", json={"urgent": True}, headers=auth(anna)
    )
    assert r.status_code == 200 and r.json()["urgent"] is True
    r = client.patch(
        f"/api/items/{item['id']}", json={"urgent": False}, headers=auth(anna)
    )
    assert r.status_code == 200 and r.json()["urgent"] is False

    # "maybe" or null → 422 on adding and on changing
    assert add_item(client, anna, week["id"], name="Eggs", urgent="maybe").status_code == 422
    assert add_item(client, anna, week["id"], name="Eggs", urgent=None).status_code == 422
    assert (
        client.patch(
            f"/api/items/{item['id']}", json={"urgent": "maybe"}, headers=auth(anna)
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/items/{item['id']}", json={"urgent": None}, headers=auth(anna)
        ).status_code
        == 422
    )

    # someone else → 403
    assert (
        client.patch(
            f"/api/items/{item['id']}", json={"urgent": True}, headers=auth(bob)
        ).status_code
        == 403
    )


def test_urgent_merges(client):
    anna, bob, week = _shared(client)

    # adding an urgent Milk onto the user's Milk makes it urgent
    add_item(client, anna, week["id"], name="Milk")
    r = add_item(client, anna, week["id"], name="Milk", urgent=True)
    assert r.status_code == 200 and r.json()["urgent"] is True

    # adding a Milk that is not urgent leaves it urgent
    r = add_item(client, anna, week["id"], name="Milk")
    assert r.status_code == 200 and r.json()["urgent"] is True

    # restoring an urgent Bread into a non-urgent Bread makes that one urgent
    urgent_bread = add_item(client, anna, week["id"], name="Bread", urgent=True).json()
    client.delete(f"/api/items/{urgent_bread['id']}", headers=auth(anna))
    plain = add_item(client, anna, week["id"], name="Bread").json()
    assert plain["urgent"] is False
    r = client.post(f"/api/items/{urgent_bread['id']}/restore", headers=auth(anna))
    assert r.status_code == 200
    assert r.json()["id"] == plain["id"]
    assert r.json()["urgent"] is True


def test_summary_and_trips(client):
    anna, bob, week = _shared(client)

    # one urgent to-buy, one bought, one unavailable, one non-urgent
    add_item(client, anna, week["id"], name="Milk", urgent=True)
    bought = add_item(client, anna, week["id"], name="Bread").json()
    buy_item(client, anna, bought["id"], True)
    unavailable = add_item(client, anna, week["id"], name="Eggs").json()
    _set_unavailable(client, anna, unavailable["id"])
    add_item(client, anna, week["id"], name="Tea")

    s = client.get(f"/api/lists/{week['id']}/summary", headers=auth(anna)).json()
    assert s["urgent"] == 1  # FR-124

    # re-adding a trip with an urgent item gives an item that is not urgent
    fresh = create_list(client, anna, "Fresh").json()
    join_list(client, bob, fresh["id"])
    milk = add_item(client, anna, fresh["id"], name="Milk", urgent=True).json()
    buy_item(client, anna, milk["id"], True)
    trip = client.post(f"/api/lists/{fresh['id']}/trips", headers=auth(anna)).json()
    # the trip removed the bought item; re-adding it inserts urgent = false
    r = client.post(f"/api/trips/{trip['id']}/readd", headers=auth(anna))
    assert r.status_code == 200
    items = r.json()
    assert [i["urgent"] for i in items] == [False]  # FR-123

    # template use never inserts urgent items (the snapshot has no urgent)
    tid = client.post(
        f"/api/lists/{week['id']}/templates", json={"name": "T"}, headers=auth(anna)
    ).json()["id"]
    r = client.post(
        f"/api/lists/{fresh['id']}/templates/{tid}/use", headers=auth(anna)
    )
    assert r.status_code == 200
    assert all(i["urgent"] is False for i in r.json())