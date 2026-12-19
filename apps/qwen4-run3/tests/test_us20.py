"""US-20.1–US-20.6 API acceptance tests (T088)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def activity(client, anna, lst):
    r = client.get(f"/api/lists/{lst['id']}/activity", headers=auth(anna))
    assert r.status_code == 200
    return r.json()


def pairs(entries):
    return [(e["action"], e["subject"]) for e in entries]


def test_entry_fields_and_order(client):
    anna, bob, lst = two_users_with_list(client)
    entries = activity(client, anna, lst)
    assert entries and set(entries[0]) == {"id", "at", "user_name", "action", "subject"}
    assert isinstance(entries[0]["at"], str)


def test_add_delete_restore_sequence(client):
    """US-20.1: Bob adds Milk, adds it again (merge), deletes it and restores it."""
    anna, bob, lst = two_users_with_list(client)
    first = add_item(client, bob, lst["id"], "Milk").json()
    add_item(client, bob, lst["id"], "Milk", quantity=2)  # merge
    client.delete(f"/api/items/{first['id']}", headers=auth(bob))
    client.post(f"/api/items/{first['id']}/restore", headers=auth(bob))
    entries = activity(client, anna, lst)
    assert pairs(entries[:4]) == [
        ("item_restored", "Milk"),
        ("item_deleted", "Milk"),
        ("item_added", "Milk"),
        ("item_added", "Milk"),
    ]
    assert all(e["user_name"] == "Bob" for e in entries[:4])


def test_flag_entries_only_on_flips(client):
    """US-20.2: each flip logs once; repeating the last request logs nothing."""
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=auth(anna))
    client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": False}, headers=auth(anna))
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    client.put(f"/api/items/{item['id']}/bought", json={"bought": False}, headers=auth(anna))
    entries = activity(client, anna, lst)
    # newest first: item_unbought, item_bought, item_available, item_unavailable, item_bought
    assert pairs(entries[:5]) == [
        ("item_unbought", "Milk"),
        ("item_bought", "Milk"),
        ("item_available", "Milk"),
        ("item_unavailable", "Milk"),
        ("item_bought", "Milk"),
    ]
    count_before = len(entries)
    # repeating the last request (bought false on a not-bought item) adds nothing
    client.put(f"/api/items/{item['id']}/bought", json={"bought": False}, headers=auth(anna))
    assert len(activity(client, anna, lst)) == count_before


def test_membership_entries(client):
    """US-20.3: joins, leave, remove and handover."""
    anna, bob, lst = two_users_with_list(client)
    carl = register(client, "Carl")
    join_list(client, carl, lst["id"])
    join_list(client, carl, lst["id"])  # twice: only one entry
    client.post(f"/api/lists/{lst['id']}/leave", headers=auth(carl))
    join_list(client, carl, lst["id"])
    client.delete(f"/api/lists/{lst['id']}/members/{carl['id']}", headers=auth(anna))
    join_list(client, carl, lst["id"])
    client.put(f"/api/lists/{lst['id']}/owner", json={"user_id": carl["id"]}, headers=auth(anna))
    entries = activity(client, anna, lst)
    assert pairs(entries[:6]) == [
        ("shopper_changed", "Carl"),
        ("member_joined", None),    # Carl rejoins after being removed
        ("member_removed", "Carl"),
        ("member_joined", None),    # Carl rejoins after leaving
        ("member_left", None),
        ("member_joined", None),    # Carl's first join (the second join was a no-op)
    ]
    # shopper_changed and member_removed were done by Anna; the joins and the leave by Carl
    assert entries[0]["user_name"] == "Anna"   # shopper_changed
    assert entries[2]["user_name"] == "Anna"   # member_removed
    assert entries[4]["user_name"] == "Carl"   # member_left
    # joining twice logged only once: Carl has exactly 3 real joins (Bob's join is also logged)
    carl_joins = [
        e for e in entries if e["action"] == "member_joined" and e["user_name"] == "Carl"
    ]
    assert len(carl_joins) == 3  # first join + rejoin after leave + rejoin after remove


def test_trip_template_list_entries(client):
    """US-20.4: trip finished/re-added, template used, renamed, archived, restored."""
    anna, bob, lst = two_users_with_list(client)
    milk = add_item(client, anna, lst["id"], "Milk").json()
    eggs = add_item(client, anna, lst["id"], "Eggs").json()
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=auth(anna))
    client.put(f"/api/items/{eggs['id']}/bought", json={"bought": True}, headers=auth(anna))
    trip = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    client.post(f"/api/trips/{trip['id']}/readd", headers=auth(anna))
    # items are back; save a template of them and use it in another list
    tpl = client.post(
        f"/api/lists/{lst['id']}/templates", json={"name": "Weekly"}, headers=auth(anna)
    ).json()
    other = create_list(client, anna, "Other")
    client.post(f"/api/lists/{other['id']}/templates/{tpl['id']}/use", headers=auth(anna))
    client.patch(f"/api/lists/{lst['id']}", json={"title": "New"}, headers=auth(anna))
    client.patch(f"/api/lists/{lst['id']}", json={"archived": True}, headers=auth(anna))
    client.patch(f"/api/lists/{lst['id']}", json={"archived": False}, headers=auth(anna))
    entries = activity(client, anna, lst)
    assert pairs(entries[:7]) == [
        ("list_restored", None),
        ("list_archived", None),
        ("list_renamed", "New"),
        ("trip_readded", "Milk, Eggs"),
        ("trip_finished", "Milk, Eggs"),
        ("item_bought", "Eggs"),
        ("item_bought", "Milk"),
    ]
    # template use logged only in the other list, with the template name, no item_added
    other_entries = activity(client, anna, other)
    assert pairs(other_entries[:1]) == [("template_used", "Weekly")]


def test_refused_requests_add_nothing(client):
    """US-20.5."""
    anna, bob, lst = two_users_with_list(client)
    carl = register(client, "Carl")
    item = add_item(client, anna, lst["id"], "Milk").json()
    before = len(activity(client, anna, lst))
    # 403s
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(bob))
    client.patch(f"/api/items/{item['id']}", json={"quantity": 2}, headers=auth(bob))
    client.post(f"/api/lists/{lst['id']}/items", json={"name": "X"}, headers=auth(carl))
    # 404
    client.delete("/api/items/999999", headers=auth(anna))
    # 409
    client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna))
    # 422
    client.post(f"/api/lists/{lst['id']}/items", json={"name": ""}, headers=auth(anna))
    assert len(activity(client, anna, lst)) == before
    # non-members get 403 from the activity itself; archived lists are readable
    assert client.get(
        f"/api/lists/{lst['id']}/activity", headers=auth(carl)
    ).status_code == 403
    client.patch(f"/api/lists/{lst['id']}", json={"archived": True}, headers=auth(anna))
    assert client.get(
        f"/api/lists/{lst['id']}/activity", headers=auth(anna)
    ).status_code == 200


def test_cap_at_50(client):
    """US-20.6: 55 added items -> 50 entries, newest first."""
    anna, bob, lst = two_users_with_list(client)
    for n in range(55):
        add_item(client, anna, lst["id"], f"Item{n:02d}")
    entries = activity(client, anna, lst)
    assert len(entries) == 50
    assert entries[0]["subject"] == "Item54"
    assert entries[1]["subject"] == "Item53"