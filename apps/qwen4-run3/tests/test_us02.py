"""US-02.1–US-02.5 API acceptance tests (T016)."""

from fastapi.testclient import TestClient

import app.db as db
from app.main import app
from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def test_add_item_defaults(client):
    anna, bob, lst = two_users_with_list(client)
    r = add_item(client, bob, lst["id"], "Milk")
    assert r.status_code == 201
    item = r.json()
    assert item["name"] == "Milk"
    assert item["quantity"] == 1
    assert item["note"] is None
    assert item["author_id"] == bob["id"]
    assert item["author_name"] == "Bob"
    assert item["bought"] is False
    assert isinstance(item["created_at"], str)


def test_add_item_with_quantity_and_note(client):
    anna, bob, lst = two_users_with_list(client)
    r = add_item(client, anna, lst["id"], "Bread", quantity=3, note="rye")
    assert r.status_code == 201
    assert r.json()["quantity"] == 3
    assert r.json()["note"] == "rye"
    assert r.json()["name"] == "Bread"


def test_add_item_invalid_input(client):
    anna, bob, lst = two_users_with_list(client)
    bad = [
        {"name": ""}, {"name": "   "}, {"name": "x" * 101}, {},
        {"name": "Milk", "quantity": 0},
        {"name": "Milk", "quantity": 100},
        {"name": "Milk", "quantity": 1.5},
        {"name": "Milk", "quantity": "abc"},
        {"name": "Milk", "note": "x" * 201},
    ]
    for body in bad:
        assert client.post(
            f"/api/lists/{lst['id']}/items", json=body, headers=auth(anna)
        ).status_code == 422, body
    assert add_item(client, anna, lst["id"], "  Tea  ").json()["name"] == "Tea"


def test_items_in_creation_order_with_author_names(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Milk")
    add_item(client, bob, lst["id"], "Bread")
    add_item(client, anna, lst["id"], "Eggs")
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(bob))
    assert items.status_code == 200
    assert [i["name"] for i in items.json()] == ["Milk", "Bread", "Eggs"]
    assert [i["author_name"] for i in items.json()] == ["Anna", "Bob", "Anna"]


def test_access_control(client):
    anna, bob, lst = two_users_with_list(client)
    carl = register(client, "Carl")
    add_item(client, anna, lst["id"], "Milk")
    other = create_list(client, carl, "Carl's")
    add_item(client, carl, other["id"], "Secret")
    # non-member: 403 for reading and adding
    assert client.get(f"/api/lists/{lst['id']}/items", headers=auth(carl)).status_code == 403
    assert add_item(client, carl, lst["id"], "Nope").status_code == 403
    # unknown list: 404
    assert client.get("/api/lists/nope/items", headers=auth(anna)).status_code == 404
    # items of another list are not shown
    names = [i["name"] for i in client.get(
        f"/api/lists/{other['id']}/items", headers=auth(carl)).json()]
    assert "Milk" not in names


def test_items_survive_an_app_restart(client, tmp_path, monkeypatch):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Milk", quantity=2, note="oat")
    with TestClient(app) as restarted:
        items = restarted.get(f"/api/lists/{lst['id']}/items", headers=auth(anna))
        assert items.status_code == 200
        assert len(items.json()) == 1
        assert items.json()[0]["name"] == "Milk"
        assert items.json()[0]["quantity"] == 2
        assert items.json()[0]["note"] == "oat"