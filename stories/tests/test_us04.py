import pytest
from playwright.sync_api import expect

from helpers import (add_item, bought_list, eventually, item_named, open_as, reload_list, row,
                     set_bought, to_buy)


@pytest.mark.ac("US-04.1")
def test_new_item_not_bought(family):
    assert add_item(family.bob, family.list_id, "Milk")["bought"] is False


@pytest.mark.ac("US-04.2")
def test_shopper_marks_bought(family):
    item = add_item(family.bob, family.list_id, "Milk")
    assert set_bought(family.anna, item["id"], True)["bought"] is True
    assert item_named(family.bob, family.list_id, "Milk")["bought"] is True
    assert set_bought(family.anna, item["id"], False)["bought"] is False
    assert item_named(family.bob, family.list_id, "Milk")["bought"] is False


@pytest.mark.ac("US-04.3")
def test_bought_access_and_validation(family):
    item = add_item(family.bob, family.list_id, "Milk")
    url = f"/api/items/{item['id']}/bought"
    assert family.bob.client.put(url, json={"bought": True}).status_code == 403
    assert family.anna.client.put(url, json={"bought": "maybe"}).status_code == 422
    r = family.anna.client.put("/api/items/99999/bought", json={"bought": True})
    assert r.status_code == 404
    assert item_named(family.bob, family.list_id, "Milk")["bought"] is False


@pytest.mark.ac("US-04.4")
def test_shopper_checks_item_in_ui(page, server, family):
    add_item(family.bob, family.list_id, "Milk")
    add_item(family.bob, family.list_id, "Bread")
    open_as(page, server, family.anna)
    row(to_buy(page), "Milk").get_by_role("checkbox").click()
    expect(row(bought_list(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Milk")).to_have_count(0)
    expect(row(to_buy(page), "Bread")).to_have_count(1)

    def saved():
        assert item_named(family.anna, family.list_id, "Milk")["bought"] is True
    eventually(saved)
    reload_list(page)
    expect(row(bought_list(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Milk")).to_have_count(0)


@pytest.mark.ac("US-04.5")
def test_shopper_unchecks_item_in_ui(page, server, family):
    milk = add_item(family.bob, family.list_id, "Milk")
    set_bought(family.anna, milk["id"])
    open_as(page, server, family.anna)
    row(bought_list(page), "Milk").get_by_role("checkbox").click()
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(row(bought_list(page), "Milk")).to_have_count(0)

    def saved():
        assert item_named(family.anna, family.list_id, "Milk")["bought"] is False
    eventually(saved)


@pytest.mark.ac("US-04.6")
def test_member_view_of_bought(page, server, family):
    milk = add_item(family.bob, family.list_id, "Milk")
    add_item(family.bob, family.list_id, "Bread")
    set_bought(family.anna, milk["id"])
    open_as(page, server, family.bob)
    expect(row(bought_list(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Bread")).to_have_count(1)
    expect(page.get_by_role("checkbox")).to_have_count(0)
