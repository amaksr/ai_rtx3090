"""US-09.1–US-09.4 API acceptance tests (T044)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def test_rename(client):
    anna, bob, lst = two_users_with_list(client)
    r = client.patch(f"/api/lists/{lst['id']}", json={"title": "  Weekend  "}, headers=auth(anna))
    assert r.status_code == 200 and r.json()["title"] == "Weekend"
    detail = client.get(f"/api/lists/{lst['id']}", headers=auth(anna))
    assert detail.json()["title"] == "Weekend"
    assert client.patch(
        f"/api/lists/{lst['id']}", json={"title": "Nope"}, headers=auth(bob)
    ).status_code == 403
    assert client.patch(
        f"/api/lists/{lst['id']}", json={"title": ""}, headers=auth(anna)
    ).status_code == 422


def test_remove_member(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, bob, lst["id"], "Bob's Milk").json()
    r = client.delete(f"/api/lists/{lst['id']}/members/{bob['id']}", headers=auth(anna))
    assert r.status_code == 204
    # removed user loses access
    assert client.get(f"/api/lists/{lst['id']}", headers=auth(bob)).status_code == 403
    assert client.get(f"/api/lists/{lst['id']}/items", headers=auth(bob)).status_code == 403
    assert lst["id"] not in [l["id"] for l in client.get("/api/lists", headers=auth(bob)).json()]
    # their items stay with their name
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    assert [(i["name"], i["author_name"]) for i in items] == [("Bob's Milk", "Bob")]
    # removing a non-member: 404; a member actor: 403
    carl = register(client, "Carl")
    assert client.delete(
        f"/api/lists/{lst['id']}/members/{carl['id']}", headers=auth(anna)
    ).status_code == 404
    bob2 = register(client, "Bob2")
    join_list(client, bob2, lst["id"])
    assert client.delete(
        f"/api/lists/{lst['id']}/members/{anna['id']}", headers=auth(bob2)
    ).status_code == 403


def test_leave(client):
    anna, bob, lst = two_users_with_list(client)
    r = client.post(f"/api/lists/{lst['id']}/leave", headers=auth(bob))
    assert r.status_code == 204
    assert client.get(f"/api/lists/{lst['id']}", headers=auth(bob)).status_code == 403
    # shopper: 409
    assert client.post(f"/api/lists/{lst['id']}/leave", headers=auth(anna)).status_code == 409


def test_removed_user_may_rejoin(client):
    anna, bob, lst = two_users_with_list(client)
    client.delete(f"/api/lists/{lst['id']}/members/{bob['id']}", headers=auth(anna))
    assert join_list(client, bob, lst["id"]).status_code == 200
    assert client.get(f"/api/lists/{lst['id']}/items", headers=auth(bob)).status_code == 200