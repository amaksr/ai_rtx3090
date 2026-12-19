"""US-12.1–US-12.3 API acceptance tests (T056)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def _archive(client, anna, lst):
    return client.patch(f"/api/lists/{lst['id']}", json={"archived": True}, headers=auth(anna))


def test_archive_flag_and_permissions(client):
    anna, bob, lst = two_users_with_list(client)
    assert lst["archived"] is False
    r = _archive(client, anna, lst)
    assert r.status_code == 200 and r.json()["archived"] is True
    # member: 403; "yes": 422
    assert client.patch(
        f"/api/lists/{lst['id']}", json={"archived": False}, headers=auth(bob)
    ).status_code == 403
    assert client.patch(
        f"/api/lists/{lst['id']}", json={"archived": "yes"}, headers=auth(anna)
    ).status_code == 422


def test_archived_list_is_read_only(client):
    anna, bob, lst = two_users_with_list(client)
    kept = add_item(client, anna, lst["id"], "Milk").json()   # stays in the list
    gone = add_item(client, anna, lst["id"], "Butter").json() # will be bought
    client.put(f"/api/items/{gone['id']}/bought", json={"bought": True}, headers=auth(anna))
    trip = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    assert _archive(client, anna, lst).status_code == 200

    # all writes: 409 and change nothing
    assert add_item(client, anna, lst["id"], "Bread").status_code == 409
    assert client.patch(
        f"/api/items/{kept['id']}", json={"quantity": 5}, headers=auth(anna)
    ).status_code == 409
    assert client.delete(f"/api/items/{kept['id']}", headers=auth(anna)).status_code == 409
    assert client.put(
        f"/api/items/{kept['id']}/bought", json={"bought": True}, headers=auth(anna)
    ).status_code == 409
    assert client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).status_code == 409
    assert client.post(f"/api/trips/{trip['id']}/readd", headers=auth(anna)).status_code == 409
    from tests.helpers import register

    stranger = register(client, "Stranger")  # a non-member joining an archived list: 409
    assert join_list(client, stranger, lst["id"]).status_code == 409
    # list title/budget PATCH: 409 while archived
    assert client.patch(
        f"/api/lists/{lst['id']}", json={"title": "X"}, headers=auth(anna)
    ).status_code == 409

    # reads keep working
    assert client.get(f"/api/lists/{lst['id']}", headers=auth(anna)).status_code == 200
    assert client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).status_code == 200
    assert client.get(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).status_code == 200
    assert client.get(f"/api/lists/{lst['id']}/summary", headers=auth(anna)).status_code == 200
    assert client.get(f"/api/lists/{lst['id']}/frequent", headers=auth(anna)).status_code == 200
    assert lst["id"] in [l["id"] for l in client.get("/api/lists", headers=auth(anna)).json()]


def test_restore(client):
    anna, bob, lst = two_users_with_list(client)
    _archive(client, anna, lst)
    r = client.patch(f"/api/lists/{lst['id']}", json={"archived": False}, headers=auth(anna))
    assert r.status_code == 200 and r.json()["archived"] is False
    assert add_item(client, anna, lst["id"], "Milk").status_code == 201