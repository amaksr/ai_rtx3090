import pytest
from playwright.sync_api import expect

from helpers import (add_item, assert_not_reloaded, button, finish_trip, item_named, items, mark_page,
                     not_available, open_as, row, set_bought, set_role, set_unavailable, summary, to_buy)


@pytest.mark.ac("US-15.1")
def test_unavailable(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    assert milk["unavailable"] is False
    url = f"/api/items/{milk['id']}/unavailable"
    assert family.bob.client.put(url, json={"unavailable": True}).status_code == 403
    assert set_unavailable(family.anna, milk["id"])["unavailable"] is True
    assert item_named(family.bob, family.list_id, "Milk")["unavailable"] is True
    set_role(family.anna, family.list_id, family.bob.id, "helper")
    assert set_unavailable(family.bob, milk["id"], False)["unavailable"] is False
    assert family.anna.client.put(url, json={"unavailable": "maybe"}).status_code == 422
    r = family.anna.client.put("/api/items/999999/unavailable", json={"unavailable": True})
    assert r.status_code == 404


@pytest.mark.ac("US-15.2")
def test_bought_or_unavailable(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    set_bought(family.anna, milk["id"])
    item = set_unavailable(family.anna, milk["id"])
    assert (item["bought"], item["unavailable"]) == (False, True)
    item = set_bought(family.anna, milk["id"])
    assert (item["bought"], item["unavailable"]) == (True, False)


@pytest.mark.ac("US-15.3")
def test_summary_without_unavailable(family):
    add_item(family.bob, family.list_id, "Milk", quantity=2, price=125)
    bread = add_item(family.bob, family.list_id, "Bread", price=200)
    eggs = add_item(family.bob, family.list_id, "Eggs")
    set_unavailable(family.anna, bread["id"])
    set_unavailable(family.anna, eggs["id"])
    s = summary(family.bob, family.list_id)
    assert (s["to_buy"], s["bought"], s["unpriced"]) == (250, 0, 0)


@pytest.mark.ac("US-15.4")
def test_unavailable_merge_and_trip(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    set_unavailable(family.anna, milk["id"])
    again = add_item(family.bob, family.list_id, "Milk")  # add_item expects 201
    assert again["id"] != milk["id"]
    bread = add_item(family.bob, family.list_id, "Bread")
    set_bought(family.anna, bread["id"])
    trip = finish_trip(family.anna, family.list_id)
    assert [i["name"] for i in trip["items"]] == ["Bread"]
    left = {i["id"]: i["unavailable"] for i in items(family.bob, family.list_id)}
    assert left == {milk["id"]: False, again["id"]: False}


@pytest.mark.ac("US-15.5")
def test_not_available_in_ui(page, server, family):
    add_item(family.bob, family.list_id, "Milk")
    open_as(page, server, family.anna)
    button(row(to_buy(page), "Milk"), "Not available").click()
    expect(row(not_available(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Milk")).to_have_count(0)
    button(row(not_available(page), "Milk"), "Back to list").click()
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(row(not_available(page), "Milk")).to_have_count(0)


@pytest.mark.ac("US-15.6")
def test_unavailable_after_trip_in_ui(page, server, browser, family):
    milk = add_item(family.bob, family.list_id, "Milk")
    bread = add_item(family.bob, family.list_id, "Bread")
    set_unavailable(family.anna, milk["id"])
    set_bought(family.anna, bread["id"])

    context = browser.new_context()
    try:
        bob_page = context.new_page()
        open_as(bob_page, server, family.bob)
        line = row(not_available(bob_page), "Milk")
        expect(line).to_have_count(1)
        expect(button(line, "Back to list")).to_have_count(0)
    finally:
        context.close()

    open_as(page, server, family.anna)
    expect(row(not_available(page), "Milk")).to_have_count(1)
    mark_page(page)
    button(page, "Finish shopping").click()
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(row(not_available(page), "Milk")).to_have_count(0)
    assert_not_reloaded(page)
