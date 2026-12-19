"""US-05.1–US-05.4 API acceptance tests (T028)."""

from tests.helpers import add_item, auth, create_list, join_list, register, two_users_with_list


def _mix(client, anna, lst):
    a = add_item(client, anna, lst["id"], "Milk", quantity=2).json()
    b = add_item(client, anna, lst["id"], "Eggs", note="free range").json()
    add_item(client, anna, lst["id"], "Bread").json()
    client.put(f"/api/items/{a['id']}/bought", json={"bought": True}, headers=auth(anna))
    client.put(f"/api/items/{b['id']}/bought", json={"bought": True}, headers=auth(anna))
    return a, b


def test_finish_trip(client):
    anna, bob, lst = two_users_with_list(client)
    a, b = _mix(client, anna, lst)
    r = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna))
    assert r.status_code == 201
    trip = r.json()
    assert {i["name"] for i in trip["items"]} == {"Milk", "Eggs"}
    milk = next(i for i in trip["items"] if i["name"] == "Milk")
    assert milk["quantity"] == 2
    eggs = next(i for i in trip["items"] if i["name"] == "Eggs")
    assert eggs["note"] == "free range"
    assert all(i["author_name"] == "Anna" for i in trip["items"])
    # the list keeps only the unbought item
    names = [i["name"] for i in client.get(
        f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()]
    assert names == ["Bread"]


def test_nothing_bought_is_409(client):
    anna, bob, lst = two_users_with_list(client)
    add_item(client, anna, lst["id"], "Milk")
    assert client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).status_code == 409
    assert client.get(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json() == []


def test_member_may_read_but_not_finish(client):
    anna, bob, lst = two_users_with_list(client)
    carl = register(client, "Carl")  # stays a non-member
    _mix(client, anna, lst)
    assert client.post(f"/api/lists/{lst['id']}/trips", headers=auth(bob)).status_code == 403
    assert client.get(f"/api/lists/{lst['id']}/trips", headers=auth(bob)).status_code == 200
    # non-member: 403 for both
    assert client.post(f"/api/lists/{lst['id']}/trips", headers=auth(carl)).status_code == 403
    assert client.get(f"/api/lists/{lst['id']}/trips", headers=auth(carl)).status_code == 403


def test_trips_newest_first(client):
    anna, bob, lst = two_users_with_list(client)
    _mix(client, anna, lst)
    first = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    # a second trip
    add_item(client, bob, lst["id"], "Butter").json()
    butter = client.get(f"/api/lists/{lst['id']}/items", headers=auth(anna)).json()
    butter = next(i for i in butter if i["name"] == "Butter")
    client.put(f"/api/items/{butter['id']}/bought", json={"bought": True}, headers=auth(anna))
    second = client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()
    trips = client.get(f"/api/lists/{lst['id']}/trips", headers=auth(bob)).json()
    assert [t["id"] for t in trips] == [second["id"], first["id"]]
    assert trips[0]["items"][0]["name"] == "Butter"