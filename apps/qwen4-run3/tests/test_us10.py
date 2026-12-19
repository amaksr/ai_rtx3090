"""US-10.1–US-10.3 API acceptance tests (T048)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def _handover_setup(client):
    anna = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lst = create_list(client, anna, "Weekend")
    join_list(client, bob, lst["id"])
    join_list(client, carl, lst["id"])
    item = add_item(client, anna, lst["id"], "Milk").json()
    return anna, bob, carl, lst, item


def test_handover(client):
    anna, bob, carl, lst, item = _handover_setup(client)
    r = client.put(
        f"/api/lists/{lst['id']}/owner", json={"user_id": bob["id"]}, headers=auth(anna)
    )
    assert r.status_code == 200
    assert r.json()["owner_id"] == bob["id"]
    detail = client.get(f"/api/lists/{lst['id']}", headers=auth(anna)).json()
    assert [(m["name"], m["role"]) for m in detail["members"]] == [
        ("Bob", "shopper"), ("Carl", "member"), ("Anna", "member")
    ]


def test_rights_move(client):
    anna, bob, carl, lst, item = _handover_setup(client)
    client.put(
        f"/api/lists/{lst['id']}/owner", json={"user_id": bob["id"]}, headers=auth(anna)
    )
    # Anna loses shopper rights
    assert client.put(
        f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna)
    ).status_code == 403
    assert client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).status_code == 403
    # Bob gains them
    assert client.put(
        f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(bob)
    ).status_code == 200
    # items keep their authors (checked before the trip removes the bought item)
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(bob)).json()
    assert items[0]["author_name"] == "Anna"
    assert client.post(f"/api/lists/{lst['id']}/trips", headers=auth(bob)).status_code == 201


def test_handover_validation(client):
    anna, bob, carl, lst, item = _handover_setup(client)
    carl2 = register(client, "Carl2")
    # non-member user id: 422
    assert client.put(
        f"/api/lists/{lst['id']}/owner", json={"user_id": carl2["id"]}, headers=auth(anna)
    ).status_code == 422
    # member actor: 403
    assert client.put(
        f"/api/lists/{lst['id']}/owner", json={"user_id": carl["id"]}, headers=auth(bob)
    ).status_code == 403
    # unknown list: 404
    assert client.put(
        "/api/lists/nope/owner", json={"user_id": bob["id"]}, headers=auth(anna)
    ).status_code == 404