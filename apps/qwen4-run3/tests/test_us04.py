"""US-04.1–US-04.3 API acceptance tests (T024)."""

from tests.helpers import add_item, auth, two_users_with_list


def test_new_item_is_not_bought(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, bob, lst["id"], "Milk").json()
    assert item["bought"] is False


def test_shopper_toggles_any_item(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, bob, lst["id"], "Milk").json()
    r = client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    assert r.status_code == 200 and r.json()["bought"] is True
    # also in the list
    listed = client.get(f"/api/lists/{lst['id']}/items", headers=auth(bob)).json()
    assert [i["bought"] for i in listed if i["id"] == item["id"]] == [True]
    r = client.put(f"/api/items/{item['id']}/bought", json={"bought": False}, headers=auth(anna))
    assert r.status_code == 200 and r.json()["bought"] is False


def test_member_is_refused_and_validation(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    r = client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(bob))
    assert r.status_code == 403
    assert client.put(
        f"/api/items/{item['id']}/bought", json={"bought": "maybe"}, headers=auth(anna)
    ).status_code == 422
    assert client.put(
        "/api/items/999999/bought", json={"bought": True}, headers=auth(anna)
    ).status_code == 404