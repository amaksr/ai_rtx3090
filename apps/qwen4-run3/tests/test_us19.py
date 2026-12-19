"""US-19.1–US-19.3 API acceptance tests (T084)."""

from tests.helpers import add_item, auth, create_list, two_users_with_list


def test_urgent_field_rules(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    assert item["urgent"] is False
    r = add_item(client, anna, lst["id"], "Bread", urgent=True)
    assert r.json()["urgent"] is True
    r = client.patch(f"/api/items/{item['id']}", json={"urgent": True}, headers=auth(anna))
    assert r.json()["urgent"] is True
    # "maybe" and null are 422; someone else gets 403
    assert client.patch(
        f"/api/items/{item['id']}", json={"urgent": "maybe"}, headers=auth(anna)
    ).status_code == 422
    assert client.patch(
        f"/api/items/{item['id']}", json={"urgent": None}, headers=auth(anna)
    ).status_code == 422
    assert add_item(client, anna, lst["id"], "X", urgent="maybe").status_code == 422
    other = add_item(client, anna, lst["id"], "Eggs").json()
    assert client.patch(
        f"/api/items/{other['id']}", json={"urgent": True}, headers=auth(bob)
    ).status_code == 403


def test_merge_ors_urgency(client):
    anna, bob, lst = two_users_with_list(client)
    plain = add_item(client, anna, lst["id"], "Milk").json()
    # new urgent into not-urgent -> becomes urgent
    r = add_item(client, anna, lst["id"], "Milk", urgent=True)
    assert r.json()["urgent"] is True
    # not-urgent into urgent -> stays urgent
    r = add_item(client, anna, lst["id"], "Milk")
    assert r.json()["urgent"] is True


def test_restore_merge_ors_urgency(client):
    anna, bob, lst = two_users_with_list(client)
    old = add_item(client, anna, lst["id"], "Bread", urgent=True).json()
    client.delete(f"/api/items/{old['id']}", headers=auth(anna))
    target = add_item(client, anna, lst["id"], "Bread").json()
    assert target["urgent"] is False
    r = client.post(f"/api/items/{old['id']}/restore", headers=auth(anna))
    assert r.json()["urgent"] is True  # urgent-OR on restore-merge too


def test_trip_and_template_items_not_urgent_but_keep_target(client):
    anna, bob, lst = two_users_with_list(client)
    # a trip item merged into an urgent item keeps it urgent
    milk = add_item(client, anna, lst["id"], "Milk").json()
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=auth(anna))
    trip = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    urgent_target = add_item(client, anna, lst["id"], "Milk", urgent=True).json()
    client.post(f"/api/trips/{trip['id']}/readd", headers=auth(anna))
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    merged = next(i for i in items if i["id"] == urgent_target["id"])
    assert merged["urgent"] is True  # the re-add made the urgent target stay urgent
    # a re-add that creates a new item is never urgent on its own
    client.post(f"/api/trips/{trip['id']}/readd", headers=auth(bob))
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    bob_milk = next(i for i in items if i["author_name"] == "Bob")
    assert bob_milk["urgent"] is False
    # template items are never urgent on their own
    toast_list = create_list(client, anna, "Toast")
    add_item(client, anna, toast_list["id"], "Toast").json()
    tpl = client.post(
        f"/api/lists/{toast_list['id']}/templates", json={"name": "T"}, headers=auth(anna)
    ).json()
    fresh_list = create_list(client, anna, "Fresh")
    items = client.post(
        f"/api/lists/{fresh_list['id']}/templates/{tpl['id']}/use", headers=auth(anna)
    ).json()
    assert all(i["urgent"] is False for i in items)


def test_summary_urgent_count(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Milk", urgent=True).json()          # urgent to-buy
    bought = add_item(client, anna, lst["id"], "Bread", urgent=True).json()  # urgent but bought
    un = add_item(client, anna, lst["id"], "Eggs", urgent=True).json()      # urgent but unavailable
    plain = add_item(client, anna, lst["id"], "Butter").json()
    client.put(f"/api/items/{bought['id']}/bought", json={"bought": True}, headers=auth(anna))
    client.put(f"/api/items/{un['id']}/unavailable", json={"unavailable": True}, headers=auth(anna))
    summary = client.get(f"/api/lists/{lst['id']}/summary", headers=auth(anna)).json()
    assert summary["urgent"] == 1