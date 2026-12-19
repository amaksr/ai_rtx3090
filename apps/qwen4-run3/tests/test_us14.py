"""US-14.1–US-14.4 API acceptance tests (T064)."""

from tests.helpers import add_item, auth, two_users_with_list


def _finish_trip_with(client, anna, lst, entries):
    for name, qty, unit in entries:
        item = add_item(client, anna, lst["id"], name, quantity=qty, unit=unit).json()
        client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    return client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()


def test_unit_field_rules(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    assert item["unit"] == "pcs"
    r = add_item(client, anna, lst["id"], "Flour", unit="kg")
    assert r.status_code == 201 and r.json()["unit"] == "kg"
    r = client.patch(f"/api/items/{item['id']}", json={"unit": "pack"}, headers=auth(anna))
    assert r.json()["unit"] == "pack"
    for bad in ("g", "KG", "L"):
        assert add_item(client, anna, lst["id"], "X", unit=bad).status_code == 422
        assert client.patch(
            f"/api/items/{item['id']}", json={"unit": bad}, headers=auth(anna)
        ).status_code == 422


def test_merge_respects_units(client):
    anna, bob, lst = two_users_with_list(client)
    milk_l = add_item(client, anna, lst["id"], "Milk", quantity=2, unit="l").json()
    r = add_item(client, anna, lst["id"], "Milk", unit="pcs")
    assert r.status_code == 201  # different unit: a second item
    r = add_item(client, anna, lst["id"], "Milk", quantity=3, unit="l")
    assert r.status_code == 200
    assert r.json()["id"] == milk_l["id"] and r.json()["quantity"] == 5


def test_trip_item_carries_unit_and_readd_uses_it(client):
    anna, bob, lst = two_users_with_list(client)
    _finish_trip_with(client, anna, lst, [("Flour", 2, "kg")])
    trip = client.get(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()[0]
    assert trip["items"][0]["unit"] == "kg"
    # the user has Flour x1 kg and Flour x1 pcs
    add_item(client, anna, lst["id"], "Flour", quantity=1, unit="kg").json()
    add_item(client, anna, lst["id"], "Flour", quantity=1, unit="pcs").json()
    items = client.post(f"/api/trips/{trip['id']}/readd", headers=auth(anna)).json()
    flours = {(i["unit"]): i["quantity"] for i in items if i["name"] == "Flour"}
    assert flours == {"kg": 3, "pcs": 1}


def test_frequent_groups_by_name_and_unit(client):
    anna, bob, lst = two_users_with_list(client)
    _finish_trip_with(client, anna, lst, [("Flour", 2, "kg")])
    _finish_trip_with(client, anna, lst, [("Flour", 1, "kg")])
    _finish_trip_with(client, anna, lst, [("Flour", 1, "pcs")])
    entries = client.get(f"/api/lists/{lst['id']}/frequent", headers=auth(bob)).json()
    assert [(e["name"], e["unit"], e["trips"], e["quantity"]) for e in entries] == [
        ("Flour", "kg", 2, 3), ("Flour", "pcs", 1, 1)
    ]
    # unit tie-break: equal trips and quantity sorted by unit asc
    _finish_trip_with(client, anna, lst, [("Sugar", 1, "pcs")])
    _finish_trip_with(client, anna, lst, [("Sugar", 1, "kg")])
    entries = client.get(f"/api/lists/{lst['id']}/frequent", headers=auth(bob)).json()
    sugar = [e for e in entries if e["name"] == "Sugar"]
    assert [e["unit"] for e in sugar] == ["kg", "pcs"]  # trips=1, qty=1 both; unit asc