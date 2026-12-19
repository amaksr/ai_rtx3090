"""US-06.1–US-06.4 API acceptance tests (T032)."""

from tests.helpers import add_item, auth, register, two_users_with_list


def test_merge_same_author_case_insensitive(client):
    anna, bob, lst = two_users_with_list(client)
    first = add_item(client, anna, lst["id"], "Milk", quantity=2, note="cold").json()
    r = add_item(client, anna, lst["id"], "  milk ", quantity=3)
    assert r.status_code == 200
    assert r.json()["id"] == first["id"]
    assert r.json()["quantity"] == 5
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    assert len(items) == 1  # one line
    assert items[0]["note"] == "cold"  # note unchanged


def test_merge_caps_at_99(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Rice", quantity=98).json()
    r = add_item(client, anna, lst["id"], "rice", quantity=5)
    assert r.status_code == 200
    assert r.json()["quantity"] == 99


def test_no_merge_across_authors_or_bought(client):
    anna, bob, lst = two_users_with_list(client)
    anna_milk = add_item(client, anna, lst["id"], "Milk").json()
    # different author: new item 201
    r = add_item(client, bob, lst["id"], "Milk")
    assert r.status_code == 201 and r.json()["id"] != anna_milk["id"]
    # bought item: new item 201
    client.put(f"/api/items/{anna_milk['id']}/bought", json={"bought": True}, headers=auth(anna))
    r = add_item(client, anna, lst["id"], "Milk")
    assert r.status_code == 201
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    assert len(items) == 3


def test_readd_trip(client):
    anna, bob, lst = two_users_with_list(client)
    carl = register(client, "Carl")
    # trip with Milk x2 and Eggs x1 (by anna, both bought)
    milk = add_item(client, anna, lst["id"], "Milk", quantity=2, note="oat").json()
    eggs = add_item(client, anna, lst["id"], "Eggs").json()
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=auth(anna))
    client.put(f"/api/items/{eggs['id']}/bought", json={"bought": True}, headers=auth(anna))
    trip = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    # a member who has Milk x1
    add_item(client, bob, lst["id"], "Milk", quantity=1).json()
    r = client.post(f"/api/trips/{trip['id']}/readd", headers=auth(bob))
    assert r.status_code == 200
    items = r.json()
    bob_milk = next(i for i in items if i["author_name"] == "Bob" and i["name"] == "Milk")
    assert bob_milk["quantity"] == 3  # merged 1 + 2
    bob_eggs = next(i for i in items if i["author_name"] == "Bob" and i["name"] == "Eggs")
    assert bob_eggs["quantity"] == 1
    assert bob_eggs["note"] is None
    # unknown trip: 404; non-member: 403
    assert client.post("/api/trips/999999/readd", headers=auth(bob)).status_code == 404
    assert client.post(f"/api/trips/{trip['id']}/readd", headers=auth(carl)).status_code == 403