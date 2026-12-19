"""US-06.5–US-06.6 UI acceptance tests (T033)."""

from tests.ui.helpers_ui import (add_item, bought, create_list, item_li, list_named,
                                 open_list, register, to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US06 list"
    create_list(page, title)
    open_list(page, title)


def test_add_merges_into_existing_line(page):
    _setup(page)
    add_item(page, "Milk", quantity=1)
    add_item(page, "milk", quantity=1)
    # one line remains, showing Milk (2)
    expect(item_li(page, to_buy(page), "Milk (2)")).to_be_visible()
    expect(to_buy(page).get_by_role("listitem")).to_have_count(1)


def test_add_all_again(page):
    _setup(page)
    add_item(page, "Milk", quantity=2, note="oat")
    add_item(page, "Eggs")
    item_li(page, to_buy(page), "Milk (2)").get_by_role("checkbox").check()
    item_li(page, to_buy(page), "Eggs").get_by_role("checkbox").check()
    page.get_by_role("button", name="Finish shopping").click()
    url_before = page.url
    trip = list_named(page, "History").get_by_role("listitem").first
    trip.get_by_role("button", name="Add all again").click()
    # the trip's items are in "To buy" without a reload
    expect(item_li(page, to_buy(page), "Milk (2)")).to_be_visible()
    expect(item_li(page, to_buy(page), "Eggs")).to_be_visible()
    assert page.url == url_before