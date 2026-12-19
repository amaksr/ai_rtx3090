"""US-18.1–US-18.4 API acceptance tests (T080)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def test_save_template_snapshot(client):
    anna, bob, lst = two_users_with_list(client)
    milk = add_item(client, anna, lst["id"], "Milk", quantity=2, unit="l",
                    category="Dairy", price=125, note="oat").json()
    bread = add_item(client, bob, lst["id"], "Bread").json()
    eggs = add_item(client, anna, lst["id"], "Eggs").json()
    client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=auth(anna))
    client.put(f"/api/items/{eggs['id']}/unavailable", json={"unavailable": True}, headers=auth(anna))
    r = client.post(
        f"/api/lists/{lst['id']}/templates", json={"name": "  Weekly  "}, headers=auth(bob)
    )
    assert r.status_code == 201
    tpl = r.json()
    assert tpl["name"] == "Weekly"
    assert [i["name"] for i in tpl["items"]] == ["Milk"]  # only the to-buy item
    milk_snap = tpl["items"][0]
    assert milk_snap == {"name": "Milk", "quantity": 2, "unit": "l", "note": "oat",
                         "category": "Dairy", "price": 125}
    for bad in ({"name": ""}, {"name": "x" * 61}, {}):
        assert client.post(
            f"/api/lists/{lst['id']}/templates", json=bad, headers=auth(bob)
        ).status_code == 422


def test_save_nothing_to_buy_and_privacy(client):
    anna, bob, lst = two_users_with_list(client)
    # empty list: 409
    assert client.post(
        f"/api/lists/{lst['id']}/templates", json={"name": "Empty"}, headers=auth(bob)
    ).status_code == 409
    # non-member: 403
    carl = register(client, "Carl")
    add_item(client, anna, lst["id"], "Milk")
    assert client.post(
        f"/api/lists/{lst['id']}/templates", json={"name": "X"}, headers=auth(carl)
    ).status_code == 403
    # templates are private
    client.post(f"/api/lists/{lst['id']}/templates", json={"name": "Bob's"}, headers=auth(bob))
    assert [t["name"] for t in client.get("/api/templates", headers=auth(bob)).json()] == ["Bob's"]
    assert client.get("/api/templates", headers=auth(anna)).json() == []
    assert client.get("/api/templates", headers=auth(carl)).json() == []


def test_use_template(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Milk", quantity=2, unit="l",
             category="Dairy", price=125, note="oat").json()
    tpl = client.post(
        f"/api/lists/{lst['id']}/templates", json={"name": "Weekly"}, headers=auth(bob)
    ).json()
    # another list of Bob's: a fresh use carries every template field (US-18.3)
    other = create_list(client, bob, "Bob's other")
    r = client.post(f"/api/lists/{other['id']}/templates/{tpl['id']}/use", headers=auth(bob))
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1
    milk = items[0]
    assert milk["author_name"] == "Bob"
    assert (milk["quantity"], milk["unit"], milk["category"], milk["price"], milk["note"]) == \
           (2, "l", "Dairy", 125, "oat")
    # merge case: Bob has Milk x1 in the same unit -> using the template gives one Milk x3
    third = create_list(client, bob, "Bob's third")
    add_item(client, bob, third["id"], "Milk", quantity=1, unit="l").json()
    items = client.post(
        f"/api/lists/{third['id']}/templates/{tpl['id']}/use", headers=auth(bob)
    ).json()
    assert len(items) == 1 and items[0]["quantity"] == 3


def test_use_and_delete_privacy(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Milk").json()
    tpl = client.post(
        f"/api/lists/{lst['id']}/templates", json={"name": "A's"}, headers=auth(anna)
    ).json()
    other = create_list(client, bob, "Bob's")
    # Anna's template used or deleted by Bob: 404
    assert client.post(
        f"/api/lists/{other['id']}/templates/{tpl['id']}/use", headers=auth(bob)
    ).status_code == 404
    assert client.delete(f"/api/templates/{tpl['id']}", headers=auth(bob)).status_code == 404
    # archived list: use is 409 (for the owner)
    client.patch(f"/api/lists/{lst['id']}", json={"archived": True}, headers=auth(anna))
    assert client.post(
        f"/api/lists/{lst['id']}/templates/{tpl['id']}/use", headers=auth(anna)
    ).status_code == 409
    # saving works when archived
    assert client.post(
        f"/api/lists/{lst['id']}/templates", json={"name": "Archived"}, headers=auth(anna)
    ).status_code == 201
    # delete: 204 and gone; only the archived-saved template remains
    assert client.delete(f"/api/templates/{tpl['id']}", headers=auth(anna)).status_code == 204
    assert [t["name"] for t in client.get("/api/templates", headers=auth(anna)).json()] == ["Archived"]