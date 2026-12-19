"""API tests for US-06.1–US-06.4: merging duplicates and re-adding a trip (T031)."""

import sqlite3

import app.db
from conftest import add_item, auth, create_list, join_list, register


def _shared_list(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _activity_rows():
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        return conn.execute("SELECT action, subject FROM activity ORDER BY id").fetchall()
    finally:
        conn.close()


def test_same_author_merges(client):
    anna, bob, week = _shared_list(client)
    first = add_item(client, bob, week["id"], name="Milk", quantity=2).json()
    r = add_item(client, bob, week["id"], name="  milk ", quantity=3)
    assert r.status_code == 200  # merged, not a new item
    merged = r.json()
    assert merged["id"] == first["id"]
    assert merged["quantity"] == 5
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(bob)).json()
    assert [i["name"] for i in items] == ["Milk"]  # one Milk line
    # merging also logs item_added (FR-129)
    added = [row for row in _activity_rows() if row[0] == "item_added"]
    assert len(added) == 2


def test_merge_caps_at_99(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk", quantity=98)
    r = add_item(client, bob, week["id"], name="Milk", quantity=5)
    assert r.status_code == 200
    assert r.json()["quantity"] == 99


def test_never_merges_into_bought_or_other_author(client):
    anna, bob, week = _shared_list(client)
    from conftest import buy_item

    mine = add_item(client, bob, week["id"], name="Milk").json()
    buy_item(client, anna, mine["id"], True)
    r = add_item(client, bob, week["id"], name="Milk")
    assert r.status_code == 201  # bought item is never merged
    assert r.json()["id"] != mine["id"]

    hers = add_item(client, anna, week["id"], name="Bread").json()
    r = add_item(client, bob, week["id"], name="Bread")
    assert r.status_code == 201  # another author's item is never merged
    assert r.json()["id"] != hers["id"]


def test_merge_keeps_note_and_category(client):
    anna, bob, week = _shared_list(client)
    add_item(client, bob, week["id"], name="Milk", note="oat", category="Dairy")
    r = add_item(client, bob, week["id"], name="Milk", quantity=2, category="Other")
    assert r.status_code == 200
    assert r.json()["note"] == "oat"  # unchanged
    assert r.json()["category"] == "Dairy"  # the existing item keeps its category


def test_readd_trip(client):
    anna, bob, week = _shared_list(client)
    milk = add_item(client, anna, week["id"], name="Milk", quantity=2).json()
    eggs = add_item(client, anna, week["id"], name="Eggs", quantity=1).json()
    from conftest import buy_item

    buy_item(client, anna, milk["id"], True)
    buy_item(client, anna, eggs["id"], True)
    trip = client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).json()

    # Bob (member) has Milk ×1 in the list
    add_item(client, bob, week["id"], name="Milk", quantity=1)

    r = client.post(f"/api/trips/{trip['id']}/readd", headers=auth(bob))
    assert r.status_code == 200
    items = r.json()
    by_name = {}
    for i in items:
        by_name.setdefault(i["name"], 0)
        by_name[i["name"]] += i["quantity"]
    assert by_name == {"Milk": 3, "Eggs": 1}  # Milk ×1 + ×2 merged, Eggs ×1 new

    # one trip_readded entry with the names joined ", "
    readded = [row for row in _activity_rows() if row[0] == "trip_readded"]
    assert len(readded) == 1
    assert readded[0][1] == "Milk, Eggs"


def test_readd_unknown_and_outsider(client):
    anna, bob, week = _shared_list(client)
    carl = register(client, "Carl").json()
    milk = add_item(client, anna, week["id"], name="Milk").json()
    from conftest import buy_item

    buy_item(client, anna, milk["id"], True)
    trip = client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).json()

    assert client.post("/api/trips/999999/readd", headers=auth(anna)).status_code == 404
    assert client.post(f"/api/trips/{trip['id']}/readd", headers=auth(carl)).status_code == 403