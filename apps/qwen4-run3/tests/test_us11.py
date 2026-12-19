"""US-11.1–US-11.3 API acceptance tests (T052)."""

from tests.helpers import add_item, auth, two_users_with_list


def _finish_trip_with(client, anna, lst, entries):
    """Add (name, quantity) items, mark them bought and finish a trip."""
    for name, qty in entries:
        item = add_item(client, anna, lst["id"], name, quantity=qty).json()
        client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=auth(anna))
    return client.post(f"/api/lists/{lst['id']}/trips", headers=auth(anna)).json()


def test_grouping_ranking_and_spelling(client):
    anna, bob, lst = two_users_with_list(client)
    _finish_trip_with(client, anna, lst, [("Milk", 1), ("Bread", 2)])
    _finish_trip_with(client, anna, lst, [("Milk", 1), ("Bread", 1)])
    _finish_trip_with(client, anna, lst, [("milk", 1), ("Eggs", 1)])  # newest spelling "milk"
    r = client.get(f"/api/lists/{lst['id']}/frequent", headers=auth(bob))
    assert r.status_code == 200
    entries = r.json()
    assert [(e["name"], e["trips"], e["quantity"]) for e in entries] == [
        ("milk", 3, 3), ("Bread", 2, 3), ("Eggs", 1, 1)
    ]


def test_sort_ties_and_cap(client):
    anna, bob, lst = two_users_with_list(client)
    # 6 different items in one trip each; two share trips=1 but differ in quantity
    _finish_trip_with(client, anna, lst, [("Aa", 1), ("bb", 5), ("Cc", 2)])
    _finish_trip_with(client, anna, lst, [("Dd", 1)])
    _finish_trip_with(client, anna, lst, [("Ee", 1)])
    _finish_trip_with(client, anna, lst, [("Ff", 1)])
    _finish_trip_with(client, anna, lst, [("Gg", 1)])
    entries = client.get(f"/api/lists/{lst['id']}/frequent", headers=auth(bob)).json()
    assert len(entries) == 5  # capped at 5
    # all have trips=1; quantity desc first, then name (case-insensitive) asc
    assert [e["name"] for e in entries] == ["bb", "Cc", "Aa", "Dd", "Ee"]


def test_no_trips_and_non_member(client):
    anna, bob, lst = two_users_with_list(client)
    assert client.get(f"/api/lists/{lst['id']}/frequent", headers=auth(bob)).json() == []
    from tests.helpers import register

    carl = register(client, "Carl")
    assert client.get(f"/api/lists/{lst['id']}/frequent", headers=auth(carl)).status_code == 403