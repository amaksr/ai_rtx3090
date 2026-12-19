"""API tests for US-04.1–US-04.3: the shopper marks items as bought (T023)."""

import sqlite3

from conftest import add_item, auth, buy_item, create_list, join_list, register


def _shared_list(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    return anna, bob, week


def _activity_count(db_path):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute("SELECT COUNT(*) FROM activity").fetchone()[0]
    finally:
        conn.close()


def test_new_item_not_bought(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    assert item["bought"] is False


def test_shopper_marks_and_reverts(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()

    r = buy_item(client, anna, item["id"], True)
    assert r.status_code == 200
    assert r.json()["bought"] is True
    # the flag shows in the item list
    items = client.get(f"/api/lists/{week['id']}/items", headers=auth(bob)).json()
    assert items[0]["bought"] is True

    r = buy_item(client, anna, item["id"], False)
    assert r.status_code == 200
    assert r.json()["bought"] is False


def test_member_is_forbidden(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    assert buy_item(client, bob, item["id"], True).status_code == 403


def test_invalid_and_unknown(client):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    r = client.put(
        f"/api/items/{item['id']}/bought",
        json={"bought": "maybe"},
        headers=auth(anna),
    )
    assert r.status_code == 422
    assert buy_item(client, anna, 999999, True).status_code == 404


def test_repeating_current_value_is_a_no_op(client, db_path):
    anna, bob, week = _shared_list(client)
    item = add_item(client, bob, week["id"], name="Milk").json()
    assert buy_item(client, anna, item["id"], True).status_code == 200
    before = _activity_count(db_path)

    r = buy_item(client, anna, item["id"], True)
    assert r.status_code == 200
    assert r.json()["bought"] is True
    assert _activity_count(db_path) == before  # no new activity entry (FR-131)