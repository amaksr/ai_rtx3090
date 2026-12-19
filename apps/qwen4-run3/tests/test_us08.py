"""US-08.1–US-08.4 API acceptance tests (T040)."""

from tests.helpers import add_item, auth, two_users_with_list


def test_price_field_rules(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    assert item["price"] is None
    r = add_item(client, anna, lst["id"], "Cheese", price=125)
    assert r.json()["price"] == 125
    r = client.patch(f"/api/items/{item['id']}", json={"price": 200}, headers=auth(anna))
    assert r.json()["price"] == 200
    r = client.patch(f"/api/items/{item['id']}", json={"price": None}, headers=auth(anna))
    assert r.json()["price"] is None
    for bad in (-1, 100001, 1.5, "abc"):
        assert add_item(client, anna, lst["id"], "X", price=bad).status_code == 422, bad
        assert client.patch(
            f"/api/items/{item['id']}", json={"price": bad}, headers=auth(anna)
        ).status_code == 422


def _setup_summary(client, anna, lst):
    milk = add_item(client, anna, lst["id"], "Milk", quantity=2, price=125).json()
    bread = add_item(client, anna, lst["id"], "Bread", price=200).json()
    add_item(client, anna, lst["id"], "Eggs")
    client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=auth(anna))
    return milk


def test_summary_figures(client):
    anna, bob, lst = two_users_with_list(client)
    _setup_summary(client, anna, lst)
    r = client.get(f"/api/lists/{lst['id']}/summary", headers=auth(bob))
    assert r.status_code == 200
    assert r.json() == {
        "to_buy": 250, "bought": 200, "unpriced": 1,
        "budget": None, "over_budget": False, "urgent": 0,
    }


def test_budget(client):
    anna, bob, lst = two_users_with_list(client)
    _setup_summary(client, anna, lst)
    # member: 403
    assert client.patch(
        f"/api/lists/{lst['id']}", json={"budget": 400}, headers=auth(bob)
    ).status_code == 403
    # shopper sets 400 -> over_budget flips (250 + 200 = 450 > 400)
    r = client.patch(f"/api/lists/{lst['id']}", json={"budget": 400}, headers=auth(anna))
    assert r.status_code == 200 and r.json()["budget"] == 400
    summary = client.get(f"/api/lists/{lst['id']}/summary", headers=auth(anna)).json()
    assert summary["over_budget"] is True
    # 0 is invalid, null clears
    assert client.patch(
        f"/api/lists/{lst['id']}", json={"budget": 0}, headers=auth(anna)
    ).status_code == 422
    r = client.patch(f"/api/lists/{lst['id']}", json={"budget": None}, headers=auth(anna))
    assert r.json()["budget"] is None
    summary = client.get(f"/api/lists/{lst['id']}/summary", headers=auth(anna)).json()
    assert summary["over_budget"] is False


def test_trip_carries_price_and_total(client):
    anna, bob, lst = two_users_with_list(client)
    milk = add_item(client, anna, lst["id"], "Milk", quantity=2, price=125).json()
    eggs = add_item(client, anna, lst["id"], "Eggs").json()  # no price
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=auth(anna))
    client.put(f"/api/items/{eggs['id']}/bought", json={"bought": True}, headers=auth(anna))
    trip = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    prices = {i["name"]: i["price"] for i in trip["items"]}
    assert prices == {"Milk": 125, "Eggs": None}
    assert trip["total"] == 250  # 2 * 125 + 0