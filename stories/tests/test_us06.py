import pytest
from playwright.sync_api import expect

from helpers import (add_item, add_via_form, button, finish_trip, history, items, open_as, row,
                     set_bought, to_buy)


def _post_item(user, list_id, name, quantity):
    return user.client.post(f"/api/lists/{list_id}/items",
                            json={"name": name, "quantity": quantity})


@pytest.mark.ac("US-06.1")
def test_merge_same_author(family):
    milk = add_item(family.bob, family.list_id, "Milk", quantity=2)
    r = _post_item(family.bob, family.list_id, "  milk ", 3)
    assert r.status_code == 200
    assert r.json()["id"] == milk["id"]
    assert r.json()["quantity"] == 5
    assert [i["name"] for i in items(family.anna, family.list_id)] == ["Milk"]


@pytest.mark.ac("US-06.2")
def test_merge_caps_at_99(family):
    add_item(family.bob, family.list_id, "Milk", quantity=98)
    r = _post_item(family.bob, family.list_id, "Milk", 5)
    assert r.status_code == 200
    assert r.json()["quantity"] == 99


@pytest.mark.ac("US-06.3")
def test_no_merge_with_bought_or_other_author(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    set_bought(family.anna, milk["id"])
    again = add_item(family.bob, family.list_id, "Milk")
    assert again["id"] != milk["id"]
    annas = add_item(family.anna, family.list_id, "Milk")
    assert annas["id"] not in (milk["id"], again["id"])
    assert len([i for i in items(family.anna, family.list_id) if i["name"] == "Milk"]) == 3


def _trip_with_milk_and_eggs(family):
    for name, quantity in (("Milk", 2), ("Eggs", 1)):
        item = add_item(family.anna, family.list_id, name, quantity=quantity)
        set_bought(family.anna, item["id"])
    return finish_trip(family.anna, family.list_id)


@pytest.mark.ac("US-06.4")
def test_readd_trip(family, new_user):
    trip = _trip_with_milk_and_eggs(family)
    add_item(family.bob, family.list_id, "Milk")

    r = family.bob.client.post(f"/api/trips/{trip['id']}/readd")
    assert r.status_code == 200
    assert sorted(i["name"] for i in r.json()) == ["Eggs", "Milk"]
    bobs = {i["name"]: i["quantity"] for i in items(family.bob, family.list_id)
            if i["author_id"] == family.bob.id and not i["bought"]}
    assert bobs == {"Milk": 3, "Eggs": 1}

    assert family.bob.client.post("/api/trips/99999/readd").status_code == 404
    eve = new_user("Eve")
    assert eve.client.post(f"/api/trips/{trip['id']}/readd").status_code == 403


@pytest.mark.ac("US-06.5")
def test_merge_in_ui(page, server, family):
    add_item(family.bob, family.list_id, "Milk")
    open_as(page, server, family.bob)
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    add_via_form(page, "milk")
    expect(row(to_buy(page), "Milk (2)")).to_have_count(1)
    expect(to_buy(page).get_by_role("listitem")).to_have_count(1)


@pytest.mark.ac("US-06.6")
def test_readd_in_ui(page, server, family):
    _trip_with_milk_and_eggs(family)
    open_as(page, server, family.bob)
    expect(to_buy(page).get_by_role("listitem")).to_have_count(0)
    button(history(page).get_by_role("listitem").first, "Add all again").click()
    expect(row(to_buy(page), "Milk (2)")).to_have_count(1)
    expect(row(to_buy(page), "Eggs")).to_have_count(1)
