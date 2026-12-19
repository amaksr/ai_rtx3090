"""US-17.1–US-17.5 API acceptance tests (T076)."""

from tests.helpers import add_item, auth, two_users_with_list


def _deleted(client, anna, lst):
    return client.get(f"/api/lists/{lst['id']}/deleted", headers=auth(anna)).json()


def test_deleted_list(client):
    anna, bob, lst = two_users_with_list(client)
    milk = add_item(client, anna, lst["id"], "Milk").json()
    bread = add_item(client, anna, lst["id"], "Bread").json()
    client.delete(f"/api/items/{milk['id']}", headers=auth(anna))
    client.delete(f"/api/items/{bread['id']}", headers=auth(anna))
    deleted = _deleted(client, anna, lst)
    assert [d["name"] for d in deleted] == ["Bread", "Milk"]  # last deleted first
    assert all(d["deleted_at"] for d in deleted)
    # absent from items and summary
    assert [i["name"] for i in client.get(
        f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()] == []
    summary = client.get(f"/api/lists/{lst['id']}/summary", headers=auth(anna)).json()
    assert summary["to_buy"] == 0 and summary["unpriced"] == 0
    # absent from trips: nothing bought anyway; every request except restore is 404
    assert client.patch(f"/api/items/{milk['id']}", json={"quantity": 2}, headers=auth(anna)).status_code == 404
    assert client.delete(f"/api/items/{milk['id']}", headers=auth(anna)).status_code == 404
    assert client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=auth(anna)).status_code == 404
    assert client.post(f"/api/items/{milk['id']}/comments", json={"text": "x"}, headers=auth(anna)).status_code == 404


def test_restore_keeps_everything(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk", quantity=3, unit="l",
                    category="Dairy", price=125, note="oat").json()
    client.post(f"/api/items/{item['id']}/comments", json={"text": "one"}, headers=auth(bob))
    client.delete(f"/api/items/{item['id']}", headers=auth(anna))
    r = client.post(f"/api/items/{item['id']}/restore", headers=auth(anna))
    assert r.status_code == 200
    restored = r.json()
    assert restored["id"] == item["id"]  # same id
    assert restored["quantity"] == 3 and restored["unit"] == "l"
    assert restored["category"] == "Dairy" and restored["price"] == 125
    assert restored["note"] == "oat"
    assert restored["comments"] == 1
    assert restored["bought"] is False and restored["unavailable"] is False
    assert _deleted(client, anna, lst) == []


def test_restore_merge(client):
    anna, bob, lst = two_users_with_list(client)
    old = add_item(client, anna, lst["id"], "Milk", quantity=2).json()
    client.post(f"/api/items/{old['id']}/comments", json={"text": "keep me"}, headers=auth(bob))
    client.delete(f"/api/items/{old['id']}", headers=auth(anna))
    # meanwhile the author added a new line with the same name
    new = add_item(client, anna, lst["id"], "milk", quantity=3).json()
    # restoring merges into that line
    r = client.post(f"/api/items/{old['id']}/restore", headers=auth(anna))
    assert r.status_code == 200
    assert r.json()["id"] == new["id"]  # the response is that item
    assert r.json()["quantity"] == 5   # 2 + 3
    items = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    assert len(items) == 1
    assert _deleted(client, anna, lst) == []  # the deleted row is destroyed for good


def test_restore_merge_cap_and_urgent(client):
    anna, bob, lst = two_users_with_list(client)
    old = add_item(client, anna, lst["id"], "Milk", quantity=98).json()
    client.delete(f"/api/items/{old['id']}", headers=auth(anna))
    new = add_item(client, anna, lst["id"], "Milk", quantity=5, urgent=True).json()
    r = client.post(f"/api/items/{old['id']}/restore", headers=auth(anna))
    assert r.json()["quantity"] == 99  # cap
    assert r.json()["urgent"] is True  # urgent-OR keeps it
    # restore-merge also ORs urgency (urgent deleted into not-urgent target)
    old2 = add_item(client, anna, lst["id"], "Bread", urgent=True).json()
    client.delete(f"/api/items/{old2['id']}", headers=auth(anna))
    target = add_item(client, anna, lst["id"], "Bread").json()  # not urgent (merged)
    assert target["urgent"] is False
    # re-add another urgent Bread to test the OR through restore
    client.delete(f"/api/items/{target['id']}", headers=auth(anna))
    urgent_bread = add_item(client, anna, lst["id"], "Bread", urgent=True).json()
    client.delete(f"/api/items/{urgent_bread['id']}", headers=auth(anna))
    plain = add_item(client, anna, lst["id"], "Bread").json()
    r = client.post(f"/api/items/{old2['id']}/restore", headers=auth(anna))
    assert r.json()["id"] == plain["id"]
    assert r.json()["urgent"] is True  # urgent-OR through restore-merge


def test_restore_permissions(client):
    anna, bob, lst = two_users_with_list(client)
    item = add_item(client, anna, lst["id"], "Milk").json()
    client.delete(f"/api/items/{item['id']}", headers=auth(anna))
    # non-author: 403
    assert client.post(f"/api/items/{item['id']}/restore", headers=auth(bob)).status_code == 403
    # not deleted: 404; unknown: 404
    other = add_item(client, bob, lst["id"], "Bread").json()
    assert client.post(f"/api/items/{other['id']}/restore", headers=auth(bob)).status_code == 404
    assert client.post("/api/items/999999/restore", headers=auth(anna)).status_code == 404
    # archived: 409
    client.patch(f"/api/lists/{lst['id']}", json={"archived": True}, headers=auth(anna))
    assert client.post(f"/api/items/{item['id']}/restore", headers=auth(anna)).status_code == 409