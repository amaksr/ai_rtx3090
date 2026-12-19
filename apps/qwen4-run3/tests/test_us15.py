"""US-15.1–US-15.4 API acceptance tests (T068)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def test_unavailable_endpoint(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    assert item["unavailable"] is False
    # shopper sets, helper clears
    assert client.put(
        f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=auth(anna)
    ).status_code == 200
    client.put(
        f"/api/lists/{lst['id']}/members/{bob['id']}/role",
        json={"role": "helper"}, headers=auth(anna),
    )
    r = client.put(
        f"/api/items/{item['id']}/unavailable", json={"unavailable": False}, headers=auth(bob)
    )
    assert r.status_code == 200 and r.json()["unavailable"] is False
    # member: 403; "maybe": 422; unknown: 404
    client.put(
        f"/api/lists/{lst['id']}/members/{bob['id']}/role",
        json={"role": "member"}, headers=auth(anna),
    )
    assert client.put(
        f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=auth(bob)
    ).status_code == 403
    assert client.put(
        f"/api/items/{item['id']}/unavailable", json={"unavailable": "maybe"}, headers=auth(anna)
    ).status_code == 422
    assert client.put(
        "/api/items/999999/unavailable", json={"unavailable": True}, headers=auth(anna)
    ).status_code == 404
    # archived: 409
    client.patch(f"/api/lists/{lst['id']}", json={"archived": True}, headers=auth(anna))
    assert client.put(
        f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=auth(anna)
    ).status_code == 409


def test_flags_are_mutually_exclusive(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    r = client.put(
        f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=auth(anna)
    )
    assert r.json()["unavailable"] is True and r.json()["bought"] is False
    r = client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    assert r.json()["bought"] is True and r.json()["unavailable"] is False


def test_summary_excludes_unavailable(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Milk", quantity=2, price=125).json()
    bread = add_item(client, anna, lst["id"], "Bread", price=200).json()
    eggs = add_item(client, anna, lst["id"], "Eggs").json()
    client.put(f"/api/items/{bread['id']}/unavailable", json={"unavailable": True}, headers=auth(anna))
    client.put(f"/api/items/{eggs['id']}/unavailable", json={"unavailable": True}, headers=auth(anna))
    summary = client.get(f"/api/lists/{lst['id']}/summary", headers=auth(anna)).json()
    assert summary["to_buy"] == 250
    assert summary["bought"] == 0
    assert summary["unpriced"] == 0


def test_never_merged_into_unavailable(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=auth(anna))
    r = add_item(client, anna, lst["id"], "Milk")
    assert r.status_code == 201  # a new item, not a merge


def test_trip_finish_resets_unavailable(client):
    anna, bob, lst = two_users_with_list(client)
    milk = add_item(client, anna, lst["id"], "Milk").json()
    other = add_item(client, anna, lst["id"], "Butter").json()
    client.put(f"/api/items/{milk['id']}/unavailable", json={"unavailable": True}, headers=auth(anna))
    client.put(f"/api/items/{other['id']}/bought", json={"bought": True}, headers=auth(anna))
    # a refused trip changes nothing
    assert client.post(f"/api/lists/{lst['id']}/trips", headers=auth(bob)).status_code == 403
    client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna))
    items = {i["name"]: i for i in client.get(
        f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()}
    assert items["Milk"]["unavailable"] is False