"""API tests for US-20.1–US-20.6: the activity log (T087)."""

from conftest import (
    add_item,
    auth,
    buy_item,
    create_list,
    get_activity,
    join_list,
    register,
)


def _entries(client, user, list_id):
    r = get_activity(client, user, list_id)
    assert r.status_code == 200
    return r.json()


def _triples(entries):
    """(user_name, action, subject) in response order (newest first)."""
    return [(e["user_name"], e["action"], e["subject"]) for e in entries]


def test_activity_order(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])

    # Bob adds Milk, adds it again (merged, still an item_added), deletes and
    # restores it
    item = add_item(client, bob, week["id"], name="Milk").json()
    add_item(client, bob, week["id"], name="Milk")
    client.delete(f"/api/items/{item['id']}", headers=auth(bob))
    client.post(f"/api/items/{item['id']}/restore", headers=auth(bob))

    # newest first: restored, deleted, added, added — each with Bob and Milk
    # (below them, Bob's join)
    assert _triples(_entries(client, bob, week["id"])) == [
        ("Bob", "item_restored", "Milk"),
        ("Bob", "item_deleted", "Milk"),
        ("Bob", "item_added", "Milk"),
        ("Bob", "item_added", "Milk"),
        ("Bob", "member_joined", None),
    ]
    # entry shape (FR-128)
    first = _entries(client, bob, week["id"])[0]
    assert set(first) == {"id", "at", "user_name", "action", "subject"}


def test_flag_entries_and_noop(client):
    anna = register(client, "Anna").json()
    week = create_list(client, anna, "Week").json()
    item = add_item(client, anna, week["id"], name="Milk").json()

    def put(path, body):
        return client.put(f"/api/items/{item['id']}/{path}", json=body, headers=auth(anna))

    # bought, unavailable, available again, bought, not bought — one entry each
    put("bought", {"bought": True})
    put("unavailable", {"unavailable": True})
    put("unavailable", {"unavailable": False})
    put("bought", {"bought": True})
    put("bought", {"bought": False})
    acts = _triples(_entries(client, anna, week["id"]))
    # newest first; the two item_added from setup are below
    assert acts[:5] == [
        ("Anna", "item_unbought", "Milk"),
        ("Anna", "item_bought", "Milk"),
        ("Anna", "item_available", "Milk"),
        ("Anna", "item_unavailable", "Milk"),
        ("Anna", "item_bought", "Milk"),
    ]

    # repeating the last request adds nothing (FR-131)
    before = len(_entries(client, anna, week["id"]))
    put("bought", {"bought": False})
    assert len(_entries(client, anna, week["id"])) == before


def test_membership_and_handover_events(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    carl = register(client, "Carl").json()
    week = create_list(client, anna, "Week").json()

    join_list(client, bob, week["id"])
    join_list(client, carl, week["id"])
    join_list(client, carl, week["id"])  # twice: the second adds nothing
    # Carl leaves
    client.post(f"/api/lists/{week['id']}/leave", headers=auth(carl))
    # Anna removes Bob
    client.delete(f"/api/lists/{week['id']}/members/{bob['id']}", headers=auth(anna))
    # Bob rejoins and gets the list handed over
    join_list(client, bob, week["id"])
    client.put(
        f"/api/lists/{week['id']}/owner",
        json={"user_id": bob["id"]},
        headers=auth(anna),
    )

    acts = _triples(_entries(client, anna, week["id"]))
    # member_joined once per joining (Carl's duplicate join adds nothing)
    assert acts.count(("Carl", "member_joined", None)) == 1
    assert acts.count(("Bob", "member_joined", None)) == 2
    assert ("Carl", "member_left", None) in acts
    assert ("Anna", "member_removed", "Bob") in acts
    assert ("Anna", "shopper_changed", "Bob") in acts


def test_trip_template_rename_archive_events(client):
    anna = register(client, "Anna").json()
    week = create_list(client, anna, "Week").json()
    milk = add_item(client, anna, week["id"], name="Milk").json()
    buy_item(client, anna, milk["id"], True)

    # finishing a trip: one entry, subject = item names joined ", "
    trip = client.post(f"/api/lists/{week['id']}/trips", headers=auth(anna)).json()
    client.post(f"/api/trips/{trip['id']}/readd", headers=auth(anna))
    tid = client.post(
        f"/api/lists/{week['id']}/templates", json={"name": "Weekly"}, headers=auth(anna)
    ).json()["id"]
    client.post(
        f"/api/lists/{week['id']}/templates/{tid}/use", headers=auth(anna)
    )
    client.patch(
        f"/api/lists/{week['id']}", json={"title": "Weekend"}, headers=auth(anna)
    )
    client.patch(
        f"/api/lists/{week['id']}", json={"archived": True}, headers=auth(anna)
    )
    client.patch(
        f"/api/lists/{week['id']}", json={"archived": False}, headers=auth(anna)
    )

    acts = _triples(_entries(client, anna, week["id"]))
    assert ("Anna", "list_restored", None) in acts
    assert ("Anna", "list_archived", None) in acts
    assert ("Anna", "list_renamed", "Weekend") in acts
    assert ("Anna", "template_used", "Weekly") in acts
    assert ("Anna", "trip_readded", "Milk") in acts
    assert ("Anna", "trip_finished", "Milk") in acts


def test_refused_and_access(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    outsider = register(client, "Otl").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])

    # refused requests add nothing: outsider write → 403, invalid → 422
    before = len(_entries(client, anna, week["id"]))
    assert (
        client.post(
            f"/api/lists/{week['id']}/items",
            json={"name": "X"},
            headers=auth(outsider),
        ).status_code
        == 403
    )
    assert add_item(client, anna, week["id"], name="").status_code == 422
    assert len(_entries(client, anna, week["id"])) == before

    # the archived guard → 409 adds nothing (archiving itself logs its own
    # entry, which is a successful change)
    assert client.patch(
        f"/api/lists/{week['id']}", json={"archived": True}, headers=auth(anna)
    ).status_code == 200
    after_archive = len(_entries(client, anna, week["id"]))
    assert add_item(client, anna, week["id"], name="Y").status_code == 409
    assert len(_entries(client, anna, week["id"])) == after_archive

    # a non-joined user gets 403 from the endpoint
    assert get_activity(client, outsider, week["id"]).status_code == 403
    # an archived list is readable
    assert get_activity(client, bob, week["id"]).status_code == 200


def test_limit_50(client):
    anna = register(client, "Anna").json()
    week = create_list(client, anna, "Week").json()
    for n in range(55):
        add_item(client, anna, week["id"], name=f"Item{n:02d}")

    entries = _entries(client, anna, week["id"])
    # exactly 50 remain, last added first (FR-128, US-20.6)
    assert len(entries) == 50
    assert [e["subject"] for e in entries[:3]] == ["Item54", "Item53", "Item52"]