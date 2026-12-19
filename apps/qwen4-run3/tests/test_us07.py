"""US-07.1–US-07.3 API acceptance tests (T036)."""

from tests.helpers import add_item, auth, two_users_with_list

CATEGORIES = ["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"]


def test_default_category_and_enum(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    assert item["category"] == "Other"
    r = add_item(client, anna, lst["id"], "Cheese", category="Dairy")
    assert r.status_code == 201 and r.json()["category"] == "Dairy"
    # PATCH changes it
    r = client.patch(f"/api/items/{item['id']}", json={"category": "Bakery"}, headers=auth(anna))
    assert r.json()["category"] == "Bakery"
    # exact case only
    for bad in ("Fish", "dairy", "DAIRY"):
        assert add_item(client, anna, lst["id"], "X", category=bad).status_code == 422
        assert client.patch(
            f"/api/items/{item['id']}", json={"category": bad}, headers=auth(anna)
        ).status_code == 422


def test_merge_keeps_existing_category(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Milk", category="Other").json()
    r = add_item(client, anna, lst["id"], "Milk", category="Dairy")
    assert r.status_code == 200
    assert r.json()["category"] == "Other"


def test_trip_round_trip_keeps_category(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Cheese", category="Dairy", quantity=2).json()
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    trip = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    assert trip["items"][0]["category"] == "Dairy"
    items = client.post(f"/api/trips/{trip['id']}/readd", headers=auth(anna)).json()
    cheese = next(i for i in items if i["name"] == "Cheese")
    assert cheese["category"] == "Dairy"
    assert cheese["quantity"] == 2