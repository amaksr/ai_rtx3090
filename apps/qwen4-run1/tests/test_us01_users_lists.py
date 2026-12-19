"""API tests for US-01.1–US-01.5: users and shared lists (T010)."""

from conftest import auth, create_list, join_list, register


def test_register_returns_trimmed_name_and_long_token(client):
    r = register(client, "  Anna  ")
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Anna"
    assert isinstance(body["id"], int)
    assert isinstance(body["token"], str) and len(body["token"]) >= 16


def test_register_invalid_name(client):
    for payload in ({}, {"name": ""}, {"name": "    "}, {"name": "x" * 41}):
        r = client.post("/api/users", json=payload)
        assert r.status_code == 422, payload


def test_me_and_lists_need_a_valid_token(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/lists").status_code == 401
    assert (
        client.get("/api/me", headers={"Authorization": "Bearer wrong-token"}).status_code
        == 401
    )
    anna = register(client, "Anna").json()
    r = client.get("/api/me", headers=auth(anna))
    assert r.status_code == 200
    assert r.json() == {"id": anna["id"], "name": "Anna"}


def test_create_list(client):
    anna = register(client, "Anna").json()
    r = create_list(client, anna, "  Week  ")
    assert r.status_code == 201
    body = r.json()
    assert isinstance(body["id"], str) and len(body["id"]) >= 8
    assert body["title"] == "Week"
    assert body["owner_id"] == anna["id"]
    assert body["owner_name"] == "Anna"

    r2 = create_list(client, anna, "Other")
    assert r2.status_code == 201
    assert r2.json()["id"] != body["id"]

    for payload in ({}, {"title": ""}, {"title": "   "}, {"title": "x" * 61}):
        assert client.post("/api/lists", json=payload, headers=auth(anna)).status_code == 422, payload


def test_lists_show_only_owned_or_joined(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    carl = register(client, "Carl").json()
    week = create_list(client, anna, "Week").json()

    assert client.get("/api/lists", headers=auth(bob)).json() == []
    assert client.get("/api/lists", headers=auth(carl)).json() == []

    join_list(client, bob, week["id"])
    titles = [lst["title"] for lst in client.get("/api/lists", headers=auth(bob)).json()]
    assert titles == ["Week"]

    # creation order for Anna: Week first, then a second list
    second = create_list(client, anna, "Second").json()
    titles = [lst["title"] for lst in client.get("/api/lists", headers=auth(anna)).json()]
    assert titles == ["Week", "Second"]
    assert second["id"] != week["id"]


def test_get_list_before_joining(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    assert client.get(f"/api/lists/{week['id']}", headers=auth(bob)).status_code == 403
    assert client.get("/api/lists/does-not-exist", headers=auth(anna)).status_code == 404


def test_join_is_idempotent_and_members_ordered(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()

    r = join_list(client, bob, week["id"])
    assert r.status_code == 200

    # second join: 200, unchanged, exactly one membership
    r2 = join_list(client, bob, week["id"])
    assert r2.status_code == 200
    members = client.get(f"/api/lists/{week['id']}", headers=auth(bob)).json()["members"]
    assert [m["name"] for m in members] == ["Anna", "Bob"]
    assert [m["id"] for m in members] == [anna["id"], bob["id"]]

    # joining one's own list: 200, unchanged
    r3 = join_list(client, anna, week["id"])
    assert r3.status_code == 200
    members = client.get(f"/api/lists/{week['id']}", headers=auth(bob)).json()["members"]
    assert [m["name"] for m in members] == ["Anna", "Bob"]

    # unknown list id on join → 404
    assert join_list(client, bob, "unknown-list-id").status_code == 404

    # Bob sees the list now
    titles = [lst["title"] for lst in client.get("/api/lists", headers=auth(bob)).json()]
    assert titles == ["Week"]