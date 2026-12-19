"""API tests for US-08.1–US-08.4: prices, budget and the summary (T039)."""

from conftest import add_item, auth, buy_item, create_list, join_list, register


def _shared_list(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _summary(client, user, list_id):
    return client.get(f"/api/lists/{list_id}/summary", headers=auth(user))


def _patch_list(client, user, list_id, **fields):
    return client.patch(f"/api/lists/{list_id}", json=fields, headers=auth(user))


def test_item_price_default_set_change_clear(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    assert item["price"] is None

    item = add_item(client, bob, week["id"], name="Bread", price=125).json()
    assert item["price"] == 125

    r = client.patch(
        f"/api/items/{item['id']}", json={"price": 200}, headers=auth(bob)
    )
    assert r.status_code == 200
    assert r.json()["price"] == 200

    r = client.patch(
        f"/api/items/{item['id']}", json={"price": None}, headers=auth(bob)
    )
    assert r.status_code == 200
    assert r.json()["price"] is None  # cleared


def test_invalid_prices(client):
    anna, bob, week = _shared_list(client)
    for price in (-1, 100001, 1.5, "abc"):
        r = add_item(client, bob, week["id"], name="Milk", price=price)
        assert r.status_code == 422, price
    item = add_item(client, bob, week["id"], name="Bread").json()
    r = client.patch(
        f"/api/items/{item['id']}", json={"price": 100001}, headers=auth(bob)
    )
    assert r.status_code == 422


def test_summary(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk", quantity=2, price=125)
    bread = add_item(client, anna, week["id"], name="Bread", price=200).json()
    add_item(client, bob, week["id"], name="Eggs")
    buy_item(client, anna, bread["id"], True)

    r = _summary(client, anna, week["id"])
    assert r.status_code == 200
    body = r.json()
    assert body["to_buy"] == 250
    assert body["bought"] == 200
    assert body["unpriced"] == 1
    assert body["budget"] is None
    assert body["over_budget"] is False


def test_budget(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk", quantity=2, price=125)
    bread = add_item(client, anna, week["id"], name="Bread", price=200).json()
    buy_item(client, anna, bread["id"], True)

    # shopper sets a budget of 400: over_budget becomes true
    r = _patch_list(client, anna, week["id"], budget=400)
    assert r.status_code == 200
    assert r.json()["budget"] == 400
    body = _summary(client, anna, week["id"]).json()
    assert body["over_budget"] is True

    # null clears it
    r = _patch_list(client, anna, week["id"], budget=None)
    assert r.status_code == 200
    assert r.json()["budget"] is None
    assert _summary(client, anna, week["id"]).json()["over_budget"] is False

    # a member gets 403; budget 0 → 422
    assert _patch_list(client, bob, week["id"], budget=400).status_code == 403
    assert _patch_list(client, anna, week["id"], budget=0).status_code == 422
    assert _patch_list(client, anna, week["id"], budget=10000001).status_code == 422
    # unknown list → 404
    assert _patch_list(client, anna, "nope", budget=400).status_code == 404


def test_trip_items_keep_price_and_total(client):
    anna, bob, week = _shared_list(client)
    milk = add_item(client, bob, week["id"], name="Milk", quantity=2, price=125).json()
    buy_item(client, anna, milk["id"], True)
    trip = client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).json()
    assert trip["items"][0]["price"] == 125
    assert trip["total"] == 250  # 125 × 2