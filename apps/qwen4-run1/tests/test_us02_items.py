"""API tests for US-02.1–US-02.5: items in a list (T015)."""

from fastapi.testclient import TestClient

from app.main import app as fastapi_app
from conftest import add_item, auth, create_list, join_list, register


def _shared_list(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def test_member_adds_item_with_defaults(client):
    anna, bob, week = _shared_list(client)
    r = add_item(client, bob, week["id"], name="  Milk  ")
    assert r.status_code == 201
    item = r.json()
    assert item["name"] == "Milk"  # trimmed
    assert item["quantity"] == 1
    assert item["note"] is None
    assert item["author_id"] == bob["id"]
    assert item["author_name"] == "Bob"


def test_add_item_with_quantity_and_note(client):
    anna, bob, week = _shared_list(client)
    r = add_item(client, bob, week["id"], name="Milk", quantity=3, note="oat")
    assert r.status_code == 201
    item = r.json()
    assert item["quantity"] == 3
    assert item["note"] == "oat"


def test_invalid_item_input(client):
    anna, bob, week = _shared_list(client)
    bad = [
        {},  # missing name
        {"name": ""},
        {"name": "    "},
        {"name": "x" * 101},
        {"name": "Milk", "quantity": 0},
        {"name": "Milk", "quantity": 100},
        {"name": "Milk", "quantity": 1.5},
        {"name": "Milk", "quantity": "abc"},
        {"name": "Milk", "note": "x" * 201},
    ]
    for payload in bad:
        r = add_item(client, bob, week["id"], **payload)
        assert r.status_code == 422, payload


def test_items_in_creation_order_with_authors(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk")
    add_item(client, anna, week["id"], name="Bread")
    add_item(client, bob, week["id"], name="Eggs")
    r = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna))
    assert r.status_code == 200
    items = r.json()
    assert [i["name"] for i in items] == ["Milk", "Bread", "Eggs"]
    assert [i["author_name"] for i in items] == ["Bob", "Anna", "Bob"]


def test_items_of_another_list_not_shown(client):
    anna, bob, week = _shared_list(client)
    other = create_list(client, anna, "Other").json()
    add_item(client, bob, other["id"], name="Secret")
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(bob)).json()
    assert items == []


def test_non_member_and_unknown_list(client):
    anna, bob, week = _shared_list(client)
    carl = register(client, "Carl").json()
    # non-member: read and add → 403
    assert (
        client.get(f"/api/lists/{week['id']}/items", headers=auth(carl)).status_code
        == 403
    )
    assert add_item(client, carl, week["id"], name="Milk").status_code == 403
    # unknown list → 404
    assert (
        client.get("/api/lists/nope/items", headers=auth(anna)).status_code == 404
    )
    assert add_item(client, anna, "nope", name="Milk").status_code == 404


def test_items_survive_a_restart(client, db_path):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk", quantity=2)
    # a brand-new app instance against the same database file
    with TestClient(fastapi_app) as client2:
        items = client2.get(
            f"/api/lists/{week['id']}/items", headers=auth(anna)
        ).json()
    assert [i["name"] for i in items] == ["Milk"]
    assert items[0]["quantity"] == 2