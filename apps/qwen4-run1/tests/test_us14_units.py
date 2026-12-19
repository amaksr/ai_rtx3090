"""API tests for US-14.1–US-14.4: units (T063)."""

from conftest import add_item, auth, buy_item, create_list, register


def _week(client):
    anna = register(client, "Anna").json()
    week = create_list(client, anna, "Week").json()
    return anna, week


def _finish(client, user, list_id):
    return client.post(f"/api/lists/{list_id}/trips", headers=auth(user))


def test_unit_default_and_validation(client):
    anna, week = _week(client)

    # a new item has unit "pcs"
    item = add_item(client, anna, week["id"], name="Milk").json()
    assert item["unit"] == "pcs"

    # added with "kg" it comes back with "kg" (a different unit: no merge)
    r2 = add_item(client, anna, week["id"], name="Milk", unit="kg")
    assert r2.status_code == 201
    item2 = r2.json()
    assert item2["unit"] == "kg"
    assert item2["id"] != item["id"]

    # PATCH changes it to "pack"
    r = client.patch(
        f"/api/items/{item2['id']}", json={"unit": "pack"}, headers=auth(anna)
    )
    assert r.status_code == 200
    assert r.json()["unit"] == "pack"

    # "g" or "KG" → 422 on adding and on changing (FR-085)
    assert add_item(client, anna, week["id"], name="Salt", unit="g").status_code == 422
    assert add_item(client, anna, week["id"], name="Salt", unit="KG").status_code == 422
    assert (
        client.patch(
            f"/api/items/{item['id']}", json={"unit": "g"}, headers=auth(anna)
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/items/{item['id']}", json={"unit": "KG"}, headers=auth(anna)
        ).status_code
        == 422
    )


def test_merge_only_within_same_unit(client):
    anna, week = _week(client)

    # Milk ×2 in l
    first = add_item(client, anna, week["id"], name="Milk", quantity=2, unit="l").json()
    assert first["quantity"] == 2

    # Milk in pcs → a second item (201)
    second = add_item(client, anna, week["id"], name="Milk", unit="pcs")
    assert second.status_code == 201
    assert second.json()["unit"] == "pcs"

    # Milk ×3 in l → merges into the first (200, quantity 5)
    merged = add_item(client, anna, week["id"], name="Milk", quantity=3, unit="l")
    assert merged.status_code == 200
    assert merged.json()["id"] == first["id"]
    assert merged.json()["quantity"] == 5


def test_trip_items_keep_their_unit(client):
    anna, week = _week(client)

    # Flour ×2 kg bought first, then Flour ×1 kg and Flour ×1 pcs stay active
    bought = add_item(client, anna, week["id"], name="Flour", quantity=2, unit="kg").json()
    assert buy_item(client, anna, bought["id"], True).status_code == 200
    add_item(client, anna, week["id"], name="Flour", quantity=1, unit="kg")
    pcs = add_item(client, anna, week["id"], name="Flour", quantity=1, unit="pcs").json()

    trip = _finish(client, anna, week["id"]).json()
    assert [i["unit"] for i in trip["items"]] == ["kg"]
    assert [i["quantity"] for i in trip["items"]] == [2]

    # re-adding the trip merges the kg flour onto the active kg item (×3),
    # and leaves the pcs item at 1
    r = client.post(f"/api/trips/{trip['id']}/readd", headers=auth(anna))
    assert r.status_code == 200
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    kg = [i for i in items if i["unit"] == "kg"]
    pcs_items = [i for i in items if i["unit"] == "pcs"]
    assert len(kg) == 1 and kg[0]["quantity"] == 3
    assert len(pcs_items) == 1 and pcs_items[0]["id"] == pcs["id"]
    assert pcs_items[0]["quantity"] == 1


def test_frequent_groups_by_unit(client):
    anna, week = _week(client)

    # two trips with Flour in kg ...
    for _ in range(2):
        flour = add_item(client, anna, week["id"], name="Flour", quantity=1, unit="kg").json()
        buy_item(client, anna, flour["id"], True)
        _finish(client, anna, week["id"])
    # ... and one with Flour in pcs
    flour = add_item(client, anna, week["id"], name="Flour", quantity=1, unit="pcs").json()
    buy_item(client, anna, flour["id"], True)
    _finish(client, anna, week["id"])

    entries = client.get(f"/api/lists/{week['id']}/frequent", headers=auth(anna)).json()
    assert len(entries) == 2
    assert entries[0] == {"name": "Flour", "unit": "kg", "trips": 2, "quantity": 2}
    assert entries[1] == {"name": "Flour", "unit": "pcs", "trips": 1, "quantity": 1}