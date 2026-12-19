"""Small helpers shared by the API acceptance tests."""


def register(client, name):
    r = client.post("/api/users", json={"name": name})
    assert r.status_code == 201, r.text
    user = r.json()
    return {"id": user["id"], "name": user["name"], "token": user["token"]}


def auth(user):
    return {"Authorization": f"Bearer {user['token']}"}


def create_list(client, user, title):
    r = client.post("/api/lists", json={"title": title}, headers=auth(user))
    assert r.status_code == 201, r.text
    return r.json()


def join_list(client, user, list_id):
    return client.post(f"/api/lists/{list_id}/join", headers=auth(user))


def add_item(client, user, list_id, name, **fields):
    return client.post(
        f"/api/lists/{list_id}/items", json={"name": name, **fields}, headers=auth(user)
    )


def two_users_with_list(client, title="Weekend"):
    """Anna (shopper) and Bob (member) around a fresh list. Returns (anna, bob, list)."""
    anna = register(client, "Anna")
    bob = register(client, "Bob")
    lst = create_list(client, anna, title)
    r = join_list(client, bob, lst["id"])
    assert r.status_code == 200, r.text
    return anna, bob, lst