"""API tests for US-18.1–US-18.4: templates (T079)."""

import sqlite3

import app.db
from conftest import add_item, auth, buy_item, create_list, join_list, register


def _set_unavailable(client, user, item_id):
    return client.put(
        f"/api/items/{item_id}/unavailable",
        json={"unavailable": True},
        headers=auth(user),
    )


def _save_template(client, user, list_id, name):
    return client.post(
        f"/api/lists/{list_id}/templates", json={"name": name}, headers=auth(user)
    )


def _use_template(client, user, list_id, template_id):
    return client.post(
        f"/api/lists/{list_id}/templates/{template_id}/use", headers=auth(user)
    )


def _actions():
    conn = sqlite3.connect(app.db.DB_PATH)
    try:
        return conn.execute(
            "SELECT u.name, a.action, a.subject FROM activity a JOIN users u ON u.id = a.user_id ORDER BY a.id"
        ).fetchall()
    finally:
        conn.close()


def _week_with_stuff(client):
    """Anna's list "Week": Milk ×2 l @125 Dairy (Anna), bought Bread (Bob),
    unavailable Eggs (Bob). Returns everything."""
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])
    milk = add_item(
        client,
        anna,
        week["id"],
        name="Milk",
        quantity=2,
        unit="l",
        price=125,
        category="Dairy",
        note="oat",
    ).json()
    bread = add_item(client, bob, week["id"], name="Bread").json()
    buy_item(client, anna, bread["id"], True)
    eggs = add_item(client, bob, week["id"], name="Eggs").json()
    _set_unavailable(client, anna, eggs["id"])
    return anna, bob, week, milk


def test_save_template(client):
    anna, bob, week, milk = _week_with_stuff(client)

    # Bob saves "Weekly": only the Milk is still to buy, with all its fields
    r = _save_template(client, bob, week["id"], "  Weekly  ")
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Weekly"
    assert body["items"] == [
        {
            "name": "Milk",
            "quantity": 2,
            "unit": "l",
            "note": "oat",
            "category": "Dairy",
            "price": 125,
        }
    ]

    # empty name → 422
    assert _save_template(client, bob, week["id"], "").status_code == 422
    assert _save_template(client, bob, week["id"], "   ").status_code == 422

    # nothing to buy → 409 (a fresh list of Bob's)
    empty = create_list(client, bob, "Empty").json()
    assert _save_template(client, bob, empty["id"], "Nothing").status_code == 409

    # a non-joined user → 403
    outsider = register(client, "Otl").json()
    assert _save_template(client, outsider, week["id"], "Nope").status_code == 403

    # saving works in an archived list (FR-114)
    assert client.patch(
        f"/api/lists/{week['id']}", json={"archived": True}, headers=auth(anna)
    ).status_code == 200
    assert _save_template(client, bob, week["id"], "Archived save").status_code == 201

    # no activity entries for saving
    assert not [a for a in _actions() if "template" in a[1]]


def test_templates_are_private(client):
    anna, bob, week, _milk = _week_with_stuff(client)
    assert _save_template(client, bob, week["id"], "Weekly").status_code == 201

    # Bob's templates come to Bob ...
    mine = client.get("/api/templates", headers=auth(bob)).json()
    assert [t["name"] for t in mine] == ["Weekly"]
    # ... and none to Anna
    theirs = client.get("/api/templates", headers=auth(anna)).json()
    assert theirs == []


def test_use_template(client):
    anna, bob, week, _milk = _week_with_stuff(client)
    tid = _save_template(client, bob, week["id"], "Weekly").json()["id"]

    # another list Bob is in (empty): the template's items appear with all
    # their fields and Bob as author (US-18.3)
    bulk = create_list(client, anna, "Bulk").json()
    join_list(client, bob, bulk["id"])
    before = _actions()

    r = _use_template(client, bob, bulk["id"], tid)
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1
    milk = items[0]
    assert milk["name"] == "Milk"
    assert milk["quantity"] == 2
    assert milk["unit"] == "l"
    assert milk["note"] == "oat"
    assert milk["category"] == "Dairy"
    assert milk["price"] == 125
    assert milk["author_name"] == "Bob"

    # activity: one template_used with the template name, no item_added (FR-130)
    acts = _actions()
    assert ("Bob", "template_used", "Weekly") in acts
    new_acts = acts[len(before):]
    assert new_acts == [("Bob", "template_used", "Weekly")]

    # using it where Bob has Milk ×1 in the same unit merges to Milk ×3
    # (US-18.4); the merge rule keeps the target's other fields
    bin_list = create_list(client, anna, "Bin").json()
    join_list(client, bob, bin_list["id"])
    add_item(client, bob, bin_list["id"], name="Milk", quantity=1, unit="l")
    r = _use_template(client, bob, bin_list["id"], tid)
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1
    assert items[0]["quantity"] == 3

    # another user's template → 404 for Bob; unknown → 404
    anna_tid = _save_template(client, anna, week["id"], "Anna's").json()["id"]
    assert _use_template(client, bob, bulk["id"], anna_tid).status_code == 404
    assert _use_template(client, bob, bulk["id"], 99999).status_code == 404

    # archived list → 409 on use
    assert client.patch(
        f"/api/lists/{bulk['id']}", json={"archived": True}, headers=auth(anna)
    ).status_code == 200
    assert _use_template(client, bob, bulk["id"], tid).status_code == 409


def test_delete_template(client):
    anna, bob, week, _milk = _week_with_stuff(client)
    tid = _save_template(client, bob, week["id"], "Weekly").json()["id"]
    anna_tid = _save_template(client, anna, week["id"], "Anna's").json()["id"]

    # another user's template → 404 for Bob; unknown → 404
    assert client.delete(f"/api/templates/{anna_tid}", headers=auth(bob)).status_code == 404
    assert client.delete(f"/api/templates/99999", headers=auth(bob)).status_code == 404

    # the owner deletes it: 204 and it is gone
    assert client.delete(f"/api/templates/{tid}", headers=auth(bob)).status_code == 204
    assert client.get("/api/templates", headers=auth(bob)).json() == []