"""US-11.4–US-11.6 UI acceptance tests (T053)."""

from tests.ui.helpers_ui import (add_item, create_list, item_li, list_named, open_list,
                                 register, to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US11 list"
    create_list(page, title)
    open_list(page, title)


def _finish(page, entries):
    for name, qty in entries:
        add_item(page, name, quantity=qty)
    # buy everything just added
    for name in [n for n, _ in entries]:
        li = to_buy(page).get_by_role("listitem").filter(has_text=name).first
        li.get_by_role("checkbox").check()
    page.get_by_role("button", name="Finish shopping").click()
    # wait until the trip finished and the view re-rendered ("Bought" is empty again)
    expect(page.get_by_role("button", name="Finish shopping")).to_be_disabled()


def test_often_bought_and_add_to_list(page):
    _setup(page)
    # two trips with Milk, one with Bread
    _finish(page, [("Milk", 1)])
    _finish(page, [("Milk", 1)])
    _finish(page, [("Bread", 1)])
    frequent = list_named(page, "Often bought")
    items = frequent.get_by_role("listitem")
    expect(items.nth(0)).to_contain_text("Milk: 2 trips")
    expect(items.nth(1)).to_contain_text("Bread: 1 trip")
    # "Add to list" twice gives one "Milk (2)" line
    milk_entry = items.filter(has_text="Milk").first
    milk_entry.get_by_role("button", name="Add to list").click()
    milk_entry = list_named(page, "Often bought").get_by_role(
        "listitem").filter(has_text="Milk").first
    milk_entry.get_by_role("button", name="Add to list").click()
    expect(item_li(page, to_buy(page), "Milk (2)")).to_be_visible()


def test_often_bought_refreshes_after_trip(page):
    _setup(page)
    _finish(page, [("Milk", 1)])
    expect(list_named(page, "Often bought").get_by_role(
        "listitem").filter(has_text="Milk: 1 trip")).to_be_visible()
    # finish a trip with Eggs: "Often bought" updates without a reload
    url_before = page.url
    _finish(page, [("Eggs", 1)])
    expect(list_named(page, "Often bought").get_by_role(
        "listitem").filter(has_text="Eggs: 1 trip")).to_be_visible()
    assert page.url == url_before