import pytest
from playwright.sync_api import expect

from helpers import (add_item, assert_not_reloaded, button, create_list, eventually, item_named,
                     mark_page, often_bought, open_as, row, set_bought, shop, to_buy, trips_count)


def frequent(user, list_id):
    r = user.client.get(f"/api/lists/{list_id}/frequent")
    assert r.status_code == 200, r.text
    return r.json()


def entries(user, list_id):
    return [(e["name"], e["trips"], e["quantity"]) for e in frequent(user, list_id)]


@pytest.mark.ac("US-11.1")
def test_frequent(family):
    shop(family, "Milk", "Bread")
    shop(family, ("Milk", 2), ("Bread", 2))
    shop(family, "milk", ("Eggs", 5))
    expected = [("milk", 3, 4), ("Bread", 2, 3), ("Eggs", 1, 5)]
    assert entries(family.anna, family.list_id) == expected
    assert entries(family.bob, family.list_id) == expected


@pytest.mark.ac("US-11.2")
def test_frequent_order_and_limit(family):
    shop(family, ("Figs", 1), ("dates", 1), ("Apples", 2), ("Eggs", 1), ("Carrots", 5), ("bananas", 2))
    assert entries(family.anna, family.list_id) == [
        ("Carrots", 1, 5), ("Apples", 1, 2), ("bananas", 1, 2), ("dates", 1, 1), ("Eggs", 1, 1)]


@pytest.mark.ac("US-11.3")
def test_frequent_empty_and_access(family, new_user):
    assert frequent(family.anna, family.list_id) == []
    other = create_list(family.anna, "Other")
    shop(family, "Milk")
    assert frequent(family.anna, other["id"]) == []
    carl = new_user("Carl")
    assert carl.client.get(f"/api/lists/{family.list_id}/frequent").status_code == 403


@pytest.mark.ac("US-11.4")
def test_often_bought_in_ui(page, server, family):
    shop(family, "Milk", "Bread")
    shop(family, "Milk")
    open_as(page, server, family.anna)
    lines = often_bought(page).get_by_role("listitem")
    expect(lines).to_have_count(2)
    expect(lines.nth(0)).to_contain_text(f"Milk: {trips_count(2)}")
    expect(lines.nth(1)).to_contain_text(f"Bread: {trips_count(1)}")


@pytest.mark.ac("US-11.5")
def test_add_to_list(page, server, family):
    shop(family, "Milk")
    open_as(page, server, family.anna)
    expect(row(to_buy(page), "Milk")).to_have_count(0)
    add = button(row(often_bought(page), "Milk"), "Add to list")
    add.click()
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    add.click()
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Milk")).to_contain_text("Milk (2)")

    def saved():
        milk = item_named(family.anna, family.list_id, "Milk")
        assert (milk["quantity"], milk["author_name"]) == (2, "Anna")
    eventually(saved)


@pytest.mark.ac("US-11.6")
def test_often_bought_updates(page, server, family):
    eggs = add_item(family.bob, family.list_id, "Eggs")
    set_bought(family.anna, eggs["id"])
    open_as(page, server, family.anna)
    expect(row(often_bought(page), "Eggs")).to_have_count(0)
    mark_page(page)
    button(page, "Finish shopping").click()
    expect(row(often_bought(page), "Eggs")).to_have_count(1)
    assert_not_reloaded(page)
