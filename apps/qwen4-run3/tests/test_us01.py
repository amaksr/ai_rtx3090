"""US-01.1–US-01.5 API acceptance tests (T012)."""

from tests.helpers import auth, create_list, join_list, register


def test_register_returns_id_trimmed_name_and_long_token(client):
    r = client.post("/api/users", json={"name": "  Anna  "})
    assert r.status_code == 201
    body = r.json()
    assert isinstance(body["id"], int)
    assert body["name"] == "Anna"
    assert len(body["token"]) >= 16
    # names are not unique
    r2 = client.post("/api/users", json={"name": "Anna"})
    assert r2.status_code == 201 and r2.json()["id"] != body["id"]


def test_register_invalid_names(client):
    for name in ("", "   ", "x" * 41, None):
        body = {"name": name} if name is not None else {}
        assert client.post("/api/users", json=body).status_code == 422, name
    assert client.post("/api/users", json={"name": "x" * 40}).status_code == 201


def test_me_requires_valid_token(client):
    anna = register(client, "Anna")
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers=auth({"token": "unknown"})).status_code == 401
    r = client.get("/api/me", headers=auth(anna))
    assert r.status_code == 200
    assert r.json() == {"id": anna["id"], "name": "Anna"}


def test_create_list(client):
    anna = register(client, "Anna")
    r = client.post("/api/lists", json={"title": "  Weekend  "}, headers=auth(anna))
    assert r.status_code == 201
    lst = r.json()
    assert isinstance(lst["id"], str) and len(lst["id"]) >= 8
    assert lst["title"] == "Weekend"
    assert lst["owner_id"] == anna["id"]
    assert lst["budget"] is None and lst["archived"] is False
    r2 = client.post("/api/lists", json={"title": "Other"}, headers=auth(anna))
    assert r2.json()["id"] != lst["id"]


def test_create_list_invalid_title(client):
    anna = register(client, "Anna")
    for title in ("", "   ", "x" * 61, {}):
        body = {"title": title} if not isinstance(title, dict) else title
        assert client.post("/api/lists", json=body, headers=auth(anna)).status_code == 422
    assert client.post("/api/lists", json={"title": "x" * 60}, headers=auth(anna)).status_code == 201


def test_my_lists_shows_only_own_or_joined_in_creation_order(client):
    anna = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    first = create_list(client, anna, "One")
    second = create_list(client, bob, "Two")
    assert join_list(client, anna, second["id"]).status_code == 200
    assert [l["id"] for l in client.get("/api/lists", headers=auth(anna)).json()] == [
        first["id"], second["id"]
    ]
    assert [l["id"] for l in client.get("/api/lists", headers=auth(bob)).json()] == [
        second["id"]
    ]
    assert client.get("/api/lists", headers=auth(carl)).json() == []


def test_join_is_idempotent_and_protected(client):
    anna = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lst = create_list(client, anna, "Weekend")

    assert join_list(client, bob, lst["id"]).status_code == 200
    again = join_list(client, bob, lst["id"])
    assert again.status_code == 200
    # joining twice changed nothing: still two members
    detail = client.get(f"/api/lists/{lst['id']}", headers=auth(anna))
    assert len(detail.json()["members"]) == 2
    # joining your own list: 200, nothing changes
    own = client.post(f"/api/lists/{lst['id']}/join", headers=auth(anna))
    assert own.status_code == 200
    # unknown id: 404
    assert join_list(client, bob, "no-such-list").status_code == 404
    # non-member: 403
    assert client.get(f"/api/lists/{lst['id']}", headers=auth(carl)).status_code == 403


def test_members_shopper_first_then_joining_order(client):
    anna = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lst = create_list(client, anna, "Weekend")
    join_list(client, carl, lst["id"])
    join_list(client, bob, lst["id"])
    detail = client.get(f"/api/lists/{lst['id']}", headers=auth(anna))
    assert detail.status_code == 200
    members = detail.json()["members"]
    assert [(m["name"], m["role"]) for m in members] == [
        ("Anna", "shopper"), ("Carl", "member"), ("Bob", "member")
    ]