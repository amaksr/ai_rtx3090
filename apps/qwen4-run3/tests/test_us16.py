"""US-16.1–US-16.4 API acceptance tests (T072)."""

from tests.helpers import add_item, auth, register, two_users_with_list


def test_comment_rules(client):
    anna, bob, lst = two_users_with_list(client)
    carl = register(client, "Carl")
    item = add_item(client, anna, lst["id"], "Milk").json()
    r = client.post(
        f"/api/items/{item['id']}/comments", json={"text": "  which one?  "}, headers=auth(bob)
    )
    assert r.status_code == 201
    comment = r.json()
    assert comment["text"] == "which one?"
    assert comment["author_id"] == bob["id"]
    assert comment["author_name"] == "Bob"
    assert isinstance(comment["created_at"], str)
    for bad in ({"text": ""}, {"text": "x" * 301}, {}):
        assert client.post(
            f"/api/items/{item['id']}/comments", json=bad, headers=auth(bob)
        ).status_code == 422
    # non-member: 403; unknown item: 404
    assert client.post(
        f"/api/items/{item['id']}/comments", json={"text": "hi"}, headers=auth(carl)
    ).status_code == 403
    assert client.post(
        "/api/items/999999/comments", json={"text": "hi"}, headers=auth(bob)
    ).status_code == 404


def test_comments_oldest_first_and_count(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    assert item["comments"] == 0
    client.post(f"/api/items/{item['id']}/comments", json={"text": "one"}, headers=auth(anna))
    client.post(f"/api/items/{item['id']}/comments", json={"text": "two"}, headers=auth(bob))
    comments = client.get(f"/api/items/{item['id']}/comments", headers=auth(anna)).json()
    assert [c["text"] for c in comments] == ["one", "two"]
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    assert items[0]["comments"] == 2


def test_deleted_item_comments_404(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    client.delete(f"/api/items/{item['id']}", headers=auth(anna))
    assert client.post(
        f"/api/items/{item['id']}/comments", json={"text": "x"}, headers=auth(bob)
    ).status_code == 404
    assert client.get(f"/api/items/{item['id']}/comments", headers=auth(bob)).status_code == 404


def test_archived_write_409_read_works(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    client.post(f"/api/items/{item['id']}/comments", json={"text": "one"}, headers=auth(bob))
    client.patch(f"/api/lists/{lst['id']}", json={"archived": True}, headers=auth(anna))
    assert client.post(
        f"/api/items/{item['id']}/comments", json={"text": "two"}, headers=auth(bob)
    ).status_code == 409
    assert client.get(f"/api/items/{item['id']}/comments", headers=auth(bob)).status_code == 200


def test_trip_keeps_comment_snapshot(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    client.post(f"/api/items/{item['id']}/comments", json={"text": "one"}, headers=auth(bob))
    client.post(f"/api/items/{item['id']}/comments", json={"text": "two"}, headers=auth(anna))
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    trip = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    assert trip["items"][0]["comments"] == [
        {"text": "one", "author_name": "Bob"},
        {"text": "two", "author_name": "Anna"},
    ]