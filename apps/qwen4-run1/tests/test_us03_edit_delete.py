"""API tests for US-03.1–US-03.4: edit and delete your own items (T019)."""

from conftest import add_item, auth, create_list, join_list, register


def _shared_list(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _patch(client, user, item_id, **fields):
    return client.patch(f"/api/items/{item_id}", json=fields, headers=auth(user))


def _delete(client, user, item_id):
    return client.delete(f"/api/items/{item_id}", headers=auth(user))


def test_author_patches_quantity_and_name(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk", quantity=2).json()

    r = _patch(client, bob, item["id"], quantity=5)
    assert r.status_code == 200
    assert r.json()["quantity"] == 5
    assert r.json()["name"] == "Milk"  # unchanged

    r = _patch(client, bob, item["id"], name="  Oat milk  ")
    assert r.status_code == 200
    assert r.json()["name"] == "Oat milk"  # trimmed


def test_patch_invalid_input(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    assert _patch(client, bob, item["id"], name="").status_code == 422
    assert _patch(client, bob, item["id"], name="   ").status_code == 422
    assert _patch(client, bob, item["id"], quantity=0).status_code == 422
    assert _patch(client, bob, item["id"], quantity=100).status_code == 422
    # the item stayed as it was
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(bob)).json()
    assert items[0]["name"] == "Milk" and items[0]["quantity"] == 1


def test_patch_absent_fields_unchanged_and_null_clears_note(client):
    anna, bob, week = _shared_list(client)
    item = add_item(
        client, bob, week["id"], name="Milk", quantity=2, note="oat"
    ).json()
    r = _patch(client, bob, item["id"], quantity=4)
    assert r.status_code == 200
    assert r.json()["name"] == "Milk"
    assert r.json()["note"] == "oat"  # unchanged

    r = _patch(client, bob, item["id"], note=None)
    assert r.status_code == 200
    assert r.json()["note"] is None  # cleared


def test_author_deletes(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    r = _delete(client, bob, item["id"])
    assert r.status_code == 204
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert items == []


def test_only_author_may_change_or_delete(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk", quantity=2).json()
    # the shopper (Anna) and nobody else: 403, item unchanged
    for user in (anna,):
        assert _patch(client, user, item["id"], quantity=9).status_code == 403
        assert _delete(client, user, item["id"]).status_code == 403
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert items[0]["quantity"] == 2


def test_unknown_item_ids(client):
    anna, bob, week = _shared_list(client)
    assert _patch(client, anna, 999999, quantity=2).status_code == 404
    assert _delete(client, anna, 999999).status_code == 404