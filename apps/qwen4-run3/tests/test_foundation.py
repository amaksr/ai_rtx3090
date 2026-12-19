"""Foundational smoke tests (T011): schema at startup, persistence across a restart,
auth precedence, and extra-body-field tolerance."""

from fastapi.testclient import TestClient

import app.db as db
from app.main import app
from tests.helpers import add_item, auth, create_list, register, two_users_with_list

TABLES = [
    "users", "lists", "memberships", "items", "comments",
    "trips", "trip_items", "templates", "template_items", "activity",
]


def test_all_tables_exist_at_startup(client):
    conn = db.get_db()
    try:
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()
    for table in TABLES:
        assert table in names, f"missing table {table}"


def test_data_survives_a_simulated_restart(client):
    """SC-003/T097: restarting the app on the same SHOPPING_DB keeps lists, items,
    trips, templates, comments and activity unchanged."""
    anna, bob, lst = two_users_with_list(client, "Weekend")
    lid = lst["id"]
    milk = add_item(client, anna, lid, "Milk", quantity=2).json()
    bread = add_item(client, anna, lid, "Bread").json()
    # comments: one on a live item, one that ends up in the trip snapshot
    assert client.post(f"/api/items/{milk['id']}/comments",
                       json={"text": "oat"}, headers=auth(bob)).status_code == 201
    assert client.post(f"/api/items/{bread['id']}/comments",
                       json={"text": "rye"}, headers=auth(bob)).status_code == 201
    # a finished trip with the milk item
    assert client.put(f"/api/items/{milk['id']}/bought",
                      json={"bought": True}, headers=auth(anna)).status_code == 200
    trip = client.post(f"/api/lists/{lid}/trips", headers=auth(anna))
    assert trip.status_code == 201
    # a template of the remaining to-buy items
    tpl = client.post(f"/api/lists/{lid}/templates", json={"name": "Weekly"},
                      headers=auth(anna))
    assert tpl.status_code == 201
    before = {
        "lists": client.get("/api/lists", headers=auth(anna)).json(),
        "items": client.get(f"/api/lists/{lid}/items", headers=auth(anna)).json(),
        "trips": client.get(f"/api/lists/{lid}/trips", headers=auth(anna)).json(),
        "templates": client.get("/api/templates", headers=auth(anna)).json(),
        "activity": client.get(f"/api/lists/{lid}/activity", headers=auth(anna)).json(),
        "comments": client.get(f"/api/items/{bread['id']}/comments",
                               headers=auth(anna)).json(),
    }
    assert [(cm["text"], cm["author_name"]) for cm in before["comments"]] == [("rye", "Bob")]
    assert before["trips"][0]["items"][0]["comments"] == [
        {"text": "oat", "author_name": "Bob"}]

    # simulate a restart: a brand-new app instance on the same database file
    with TestClient(app) as restarted:
        me = restarted.get("/api/me", headers=auth(anna))
        assert me.status_code == 200 and me.json()["name"] == "Anna"
        assert restarted.get("/api/lists", headers=auth(anna)).json() == before["lists"]
        assert restarted.get(f"/api/lists/{lid}/items", headers=auth(anna)).json() == before["items"]
        assert restarted.get(f"/api/lists/{lid}/trips", headers=auth(anna)).json() == before["trips"]
        assert restarted.get("/api/templates", headers=auth(anna)).json() == before["templates"]
        act = restarted.get(f"/api/lists/{lid}/activity", headers=auth(anna)).json()
        assert act == before["activity"]
        com = restarted.get(f"/api/items/{bread['id']}/comments", headers=auth(anna)).json()
        assert com == before["comments"]


def test_protected_route_without_or_unknown_token_returns_401(client):
    for headers in ({}, {"Authorization": "Bearer nope"}, {"Authorization": "nonsense"}):
        assert client.get("/api/me", headers=headers).status_code == 401
        assert client.get("/api/lists", headers=headers).status_code == 401
        assert client.post("/api/lists", json={"title": "X"}, headers=headers).status_code == 401


def test_401_beats_every_other_check(client):
    # unknown list + no token -> 401 (auth runs before 404)
    assert client.get("/api/lists/does-not-exist").status_code == 401
    # invalid body + no token -> 401 (auth runs before 422)
    assert client.post("/api/lists", json={"title": ""}).status_code == 401


def test_extra_body_fields_are_ignored(client):
    anna = register(client, "Anna")
    r = client.post(
        "/api/lists", json={"title": "Weekend", "unknown": 1, "owner_id": 999},
        headers=auth(anna),
    )
    assert r.status_code == 201
    assert r.json()["owner_id"] == anna["id"]
    item = client.post(
        f"/api/lists/{r.json()['id']}/items",
        json={"name": "Milk", "hacker": True, "author_id": 42},
        headers=auth(anna),
    )
    assert item.status_code == 201
    assert item.json()["author_id"] == anna["id"]