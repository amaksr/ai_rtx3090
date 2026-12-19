"""US-13.1–US-13.4 API acceptance tests (T060)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def _setup(client):
    anna = register(client, "Anna")
    bob = register(client, "Bob")
    lst = create_list(client, anna, "Weekend")
    join_list(client, bob, lst["id"])
    return anna, bob, lst


def test_members_carry_role_and_role_changes(client):
    anna, bob, lst = _setup(client)
    detail = client.get(f"/api/lists/{lst['id']}", headers=auth(anna)).json()
    roles = {m["name"]: m["role"] for m in detail["members"]}
    assert roles == {"Anna": "shopper", "Bob": "member"}
    r = client.put(
        f"/api/lists/{lst['id']}/members/{bob['id']}/role",
        json={"role": "helper"}, headers=auth(anna),
    )
    assert r.status_code == 200
    roles = {m["name"]: m["role"] for m in r.json()["members"]}
    assert roles["Bob"] == "helper"
    r = client.put(
        f"/api/lists/{lst['id']}/members/{bob['id']}/role",
        json={"role": "member"}, headers=auth(anna),
    )
    assert {m["name"]: m["role"] for m in r.json()["members"]}["Bob"] == "member"
    # shopper role is not settable; unknown user or the shopper: 404; member actor: 403
    assert client.put(
        f"/api/lists/{lst['id']}/members/{bob['id']}/role",
        json={"role": "shopper"}, headers=auth(anna),
    ).status_code == 422
    carl = register(client, "Carl")
    assert client.put(
        f"/api/lists/{lst['id']}/members/{carl['id']}/role",
        json={"role": "helper"}, headers=auth(anna),
    ).status_code == 404
    assert client.put(
        f"/api/lists/{lst['id']}/members/{anna['id']}/role",
        json={"role": "member"}, headers=auth(anna),
    ).status_code == 404
    assert client.put(
        f"/api/lists/{lst['id']}/members/{anna['id']}/role",
        json={"role": "helper"}, headers=auth(bob),
    ).status_code == 403


def test_helper_rights(client):
    anna, bob, lst = _setup(client)
    item = add_item(client, bob, lst["id"], "Milk").json()
    other_item = add_item(client, anna, lst["id"], "Bread").json()  # survives the trip
    client.put(
        f"/api/lists/{lst['id']}/members/{bob['id']}/role",
        json={"role": "helper"}, headers=auth(anna),
    )
    # helper may mark bought and finish trips
    assert client.put(
        f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(bob)
    ).status_code == 200
    assert client.post(f"/api/lists/{lst['id']}/trips", headers=auth(bob)).status_code == 201
    # but nothing else shopper-only
    for path, body in [
        (f"/api/lists/{lst['id']}", {"budget": 100}),
        (f"/api/lists/{lst['id']}", {"title": "X"}),
        (f"/api/lists/{lst['id']}", {"archived": True}),
    ]:
        assert client.patch(path, json=body, headers=auth(bob)).status_code == 403
    assert client.delete(
        f"/api/lists/{lst['id']}/members/{bob['id']}", headers=auth(bob)
    ).status_code == 403
    assert client.put(
        f"/api/lists/{lst['id']}/owner", json={"user_id": anna["id"]}, headers=auth(bob)
    ).status_code == 403
    other = add_item(client, anna, lst["id"], "Butter").json()
    assert client.patch(
        f"/api/items/{other['id']}", json={"quantity": 3}, headers=auth(bob)
    ).status_code == 403
    # member again: bought and trips refused
    client.put(
        f"/api/lists/{lst['id']}/members/{bob['id']}/role",
        json={"role": "member"}, headers=auth(anna),
    )
    assert client.put(
        f"/api/items/{other_item['id']}/bought", json={"bought": True}, headers=auth(bob)
    ).status_code == 403


def test_handover_to_helper_and_rejoin(client):
    anna, bob, lst = _setup(client)
    client.put(
        f"/api/lists/{lst['id']}/members/{bob['id']}/role",
        json={"role": "helper"}, headers=auth(anna),
    )
    client.put(f"/api/lists/{lst['id']}/owner", json={"user_id": bob["id"]}, headers=auth(anna))
    detail = client.get(f"/api/lists/{lst['id']}", headers=auth(bob)).json()
    roles = {m["name"]: m["role"] for m in detail["members"]}
    assert roles == {"Bob": "shopper", "Anna": "member"}
    # a helper who was removed and joins again is a member
    client.put(
        f"/api/lists/{lst['id']}/members/{anna['id']}/role",
        json={"role": "helper"}, headers=auth(bob),
    )
    client.delete(f"/api/lists/{lst['id']}/members/{anna['id']}", headers=auth(bob))
    join_list(client, anna, lst["id"])
    detail = client.get(f"/api/lists/{lst['id']}", headers=auth(bob)).json()
    roles = {m["name"]: m["role"] for m in detail["members"]}
    assert roles["Anna"] == "member"