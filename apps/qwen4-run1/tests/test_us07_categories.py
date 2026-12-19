"""API tests for US-07.1–US-07.3: categories (T035)."""

from conftest import add_item, auth, buy_item, create_list, join_list, register


def _shared_list(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def test_default_and_explicit_category(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    assert item["category"] == "Other"

    item = add_item(client, bob, week["id"], name="Bread", category="Dairy").json()
    assert item["category"] == "Dairy"


def test_patch_changes_category(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    r = client.patch(
        f"/api/items/{item['id']}", json={"category": "Bakery"}, headers=auth(bob)
    )
    assert r.status_code == 200
    assert r.json()["category"] == "Bakery"


def test_invalid_category(client):
    anna, bob, week = _shared_list(client)
    assert add_item(client, bob, week["id"], name="Milk", category="Fish").status_code == 422
    assert add_item(client, bob, week["id"], name="Milk", category="dairy").status_code == 422
    item = add_item(client, bob, week["id"], name="Bread").json()
    r = client.patch(
        f"/api/items/{item['id']}", json={"category": "dairy"}, headers=auth(bob)
    )
    assert r.status_code == 422


def test_trip_items_keep_category_and_readd_passes_it(client):
    anna, bob, week = _shared_list(client)
    milk = add_item(client, anna, week["id"], name="Milk", category="Dairy").json()
    buy_item(client, anna, milk["id"], True)
    trip = client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).json()
    assert trip["items"][0]["category"] == "Dairy"

    # Bob re-adds the trip: the new item has the trip item's category
    r = client.post(f"/api/trips/{trip['id']}/readd", headers=auth(bob))
    assert r.status_code == 200
    items = r.json()
    assert items[0]["name"] == "Milk"
    assert items[0]["category"] == "Dairy"
    assert items[0]["author_id"] == bob["id"]


def test_merge_keeps_existing_category(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk", category="Other")
    r = add_item(client, bob, week["id"], name="Milk", category="Dairy")
    assert r.status_code == 200
    assert r.json()["category"] == "Other"  # the existing item keeps its category