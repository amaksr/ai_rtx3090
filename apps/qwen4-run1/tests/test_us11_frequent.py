"""API tests for US-11.1–US-11.3: often bought (T051)."""

from conftest import add_item, auth, buy_item, create_list, join_list, register


def _trip(client, anna, list_id, items):
    """Add items and finish a trip with them all bought."""
    for name, quantity in items:
        item = add_item(client, anna, list_id, name=name, quantity=quantity).json()
        buy_item(client, anna, item["id"], True)
    return client.post(f"/api/lists/{list_id}/trips", headers=auth(anna))


def test_frequent_counts_and_spelling(client):
    anna = register(client, "Anna").json()
    week = create_list(client, anna, "Week").json()

    _trip(client, anna, week["id"], [("Milk", 1)])
    _trip(client, anna, week["id"], [("Bread", 2)])
    _trip(client, anna, week["id"], [("milk", 3)])
    _trip(client, anna, week["id"], [("Eggs", 1)])
    _trip(client, anna, week["id"], [("Bread", 1)])
    _trip(client, anna, week["id"], [("Milk", 1)])  # newest trip spells it "Milk"

    r = client.get(f"/api/lists/{week['id']}/frequent", headers=auth(anna))
    assert r.status_code == 200
    entries = r.json()
    assert [e["name"] for e in entries] == ["Milk", "Bread", "Eggs"]
    milk = entries[0]
    assert milk["trips"] == 3
    assert milk["quantity"] == 1 + 3 + 1
    bread = entries[1]
    assert bread["trips"] == 2
    assert bread["quantity"] == 3
    assert entries[2]["trips"] == 1


def test_frequent_order_and_limit(client):
    anna = register(client, "Anna").json()
    week = create_list(client, anna, "Week").json()

    # six different items, one trip each — only 5 entries come back
    for name in ("Apple", "Banana", "Cherry", "Date", "Grape", "Kiwi"):
        _trip(client, anna, week["id"], [(name, 1)])
    entries = client.get(f"/api/lists/{week['id']}/frequent", headers=auth(anna)).json()
    assert len(entries) == 5
    # equal trips → larger quantity first; here all have quantity 1, so the
    # name decides alphabetically
    assert [e["name"] for e in entries] == ["Apple", "Banana", "Cherry", "Date", "Grape"]

    # equal trips, different quantities → larger quantity first
    _trip(client, anna, week["id"], [("Fig", 5)])
    entries = client.get(f"/api/lists/{week['id']}/frequent", headers=auth(anna)).json()
    assert entries[0]["name"] == "Fig"


def test_frequent_empty_and_outsider(client):
    anna = register(client, "Anna").json()
    bob = register(client, "Bob").json()
    week = create_list(client, anna, "Week").json()
    join_list(client, bob, week["id"])

    assert client.get(f"/api/lists/{week['id']}/frequent", headers=auth(anna)).json() == []
    carl = register(client, "Carl").json()
    assert (
        client.get(f"/api/lists/{week['id']}/frequent", headers=auth(carl)).status_code
        == 403
    )