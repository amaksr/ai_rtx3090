"""US-03.1–US-03.4 API acceptance tests (T020)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def test_patch_is_partial(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk", quantity=2, note="cold").json()
    r = client.patch(f"/api/items/{item['id']}", json={"quantity": 5}, headers=auth(anna))
    assert r.status_code == 200
    assert r.json()["quantity"] == 5
    assert r.json()["name"] == "Milk"  # absent fields unchanged
    assert r.json()["note"] == "cold"
    # trimmed name
    r = client.patch(f"/api/items/{item['id']}", json={"name": "  Oat Milk "}, headers=auth(anna))
    assert r.json()["name"] == "Oat Milk"
    # note null clears
    r = client.patch(f"/api/items/{item['id']}", json={"note": None}, headers=auth(anna))
    assert r.json()["note"] is None


def test_patch_invalid(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    for body in ({"name": ""}, {"name": "   "}, {"quantity": 0}, {"quantity": 1.5},
                 {"quantity": "abc"}, {"note": "x" * 201}):
        assert client.patch(
            f"/api/items/{item['id']}", json=body, headers=auth(anna)
        ).status_code == 422, body


def test_delete_removes_item(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, bob, lst["id"], "Milk").json()
    r = client.delete(f"/api/items/{item['id']}", headers=auth(bob))
    assert r.status_code == 204
    names = [i["name"] for i in client.get(
        f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()]
    assert "Milk" not in names


def test_only_author_may_change_or_delete(client):
    anna, bob, lst = two_users_with_list(client)
    carl = register(client, "Carl")
    join_list(client, carl, lst["id"])
    item = add_item(client, bob, lst["id"], "Milk").json()
    # shopper (anna) and another member (carl) are refused, item unchanged
    for actor in (anna, carl):
        assert client.patch(
            f"/api/items/{item['id']}", json={"quantity": 9}, headers=auth(actor)
        ).status_code == 403
        assert client.delete(f"/api/items/{item['id']}", headers=auth(actor)).status_code == 403
    unchanged = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    assert len(unchanged) == 1 and unchanged[0]["quantity"] == 1


def test_unknown_item_ids(client):
    anna, bob, lst = two_users_with_list(client)
    assert client.patch("/api/items/999999", json={"quantity": 2}, headers=auth(anna)).status_code == 404
    assert client.delete("/api/items/999999", headers=auth(anna)).status_code == 404