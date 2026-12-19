"""API tests for US-05.1–US-05.4: finishing a shopping trip (T027)."""

import sqlite3

import app.db
from conftest import add_item, auth, buy_item, create_list, join_list, register


def _shared_list(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _finish(client, user, list_id):
    return client.post(f"/api/lists/{list_id}/trips", headers=auth(user))


def _trips(client, user, list_id):
    return client.get(f"/api/lists/{list_id}/trips", headers=auth(user))


def _activity_rows():
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        return conn.execute("SELECT action, subject FROM activity ORDER BY id").fetchall()
    finally:
        conn.close()


def test_finish_trip_moves_bought_items(client):
    anna, bob, week = _shared_list(client)
    milk = add_item(client, bob, week["id"], name="Milk", quantity=2, note="oat").json()
    bread = add_item(client, anna, week["id"], name="Bread", price=200).json()
    eggs = add_item(client, bob, week["id"], name="Eggs").json()
    buy_item(client, anna, milk["id"], True)
    buy_item(client, anna, bread["id"], True)

    r = _finish(client, anna, week["id"])
    assert r.status_code == 201
    trip = r.json()
    assert [i["name"] for i in trip["items"]] == ["Milk", "Bread"]
    # trip items keep quantity, note and author name
    milk_snap = trip["items"][0]
    assert milk_snap["quantity"] == 2
    assert milk_snap["note"] == "oat"
    assert milk_snap["author_name"] == "Bob"
    # total = Σ price×quantity (Milk unpriced counts 0, Bread 200×1)
    assert trip["total"] == 200

    # the list keeps only the unbought item
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert [i["name"] for i in items] == ["Eggs"]

    # bought items were hard-deleted: no rows left in the items table at all
    # (they must never appear under deleted items — FR-107, verified in US-17)
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        rows = conn.execute(
            "SELECT name FROM items WHERE list_id = ?", (week["id"],)
        ).fetchall()
    finally:
        conn.close()
    assert [r[0] for r in rows] == ["Eggs"]

    # exactly one trip_finished entry with the names joined ", "
    finishes = [row for row in _activity_rows() if row[0] == "trip_finished"]
    assert len(finishes) == 1
    assert finishes[0][1] == "Milk, Bread"


def test_finish_without_bought_items(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk")
    before = len(_activity_rows())

    r = _finish(client, anna, week["id"])
    assert r.status_code == 409
    assert _trips(client, anna, week["id"]).json() == []  # no trip
    assert len(_activity_rows()) == before  # nothing changed


def test_member_and_outsider(client):
    anna, bob, week = _shared_list(client)
    carl = register(client, "Carl").json()
    item = add_item(client, bob, week["id"], name="Milk").json()
    buy_item(client, anna, item["id"], True)

    # a member is refused finishing but may read trips
    assert _finish(client, bob, week["id"]).status_code == 403
    assert _trips(client, bob, week["id"]).status_code == 200
    # a non-joined user gets 403 for both
    assert _finish(client, carl, week["id"]).status_code == 403
    assert _trips(client, carl, week["id"]).status_code == 403
    # unknown list → 404
    assert _finish(client, anna, "nope").status_code == 404


def test_trips_newest_first_and_unavailable_reset(client):
    anna, bob, week = _shared_list(client)
    milk = add_item(client, bob, week["id"], name="Milk").json()
    buy_item(client, anna, milk["id"], True)
    assert _finish(client, anna, week["id"]).status_code == 201

    eggs = add_item(client, bob, week["id"], name="Eggs").json()
    # set unavailable directly in the DB (the endpoint arrives with US-15)
    conn = sqlite3.connect(app.db.DB_PATH)
    with conn:
        conn.execute("UPDATE items SET unavailable = 1 WHERE id = ?", (eggs["id"],))
    conn.close()

    bread = add_item(client, anna, week["id"], name="Bread").json()
    buy_item(client, anna, bread["id"], True)
    assert _finish(client, anna, week["id"]).status_code == 201

    trips = _trips(client, anna, week["id"]).json()
    assert len(trips) == 2
    assert trips[0]["id"] > trips[1]["id"]  # newest first

    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(anna)).json()
    assert [i["name"] for i in items] == ["Eggs"]
    assert items[0]["unavailable"] is False  # FR-096: reset when a trip is finished