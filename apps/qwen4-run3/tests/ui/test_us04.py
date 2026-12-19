"""US-04.4–US-04.6 UI acceptance tests (T025)."""

from tests.ui.helpers_ui import (add_item, bought, create_list, item_li, open_list,
                                 register, to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US04 list"
    create_list(page, title)
    open_list(page, title)
    add_item(page, "Milk")
    return title


def test_shopper_checkbox_moves_item(page):
    title = _setup(page)
    # the shopper has a checkbox on the item
    checkbox = item_li(page, to_buy(page), "Milk").get_by_role("checkbox")
    expect(checkbox).to_be_visible()
    checkbox.check()
    # it moves from "To buy" to "Bought" without a reload
    expect(item_li(page, to_buy(page), "Milk")).to_have_count(0)
    expect(item_li(page, bought(page), "Milk")).to_be_visible()
    # this survives a reload
    page.reload()
    open_list(page, title)
    expect(item_li(page, bought(page), "Milk")).to_be_visible()
    # unchecking moves it back
    item_li(page, bought(page), "Milk").get_by_role("checkbox").uncheck()
    expect(item_li(page, to_buy(page), "Milk")).to_be_visible()


def test_member_sees_bought_without_checkboxes(page, browser):
    register(page, "Anna")
    title = "US04 shared"
    create_list(page, title)
    open_list(page, title)
    add_item(page, "Milk")
    list_id_text = page.locator(".list-id").inner_text()
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    bob.get_by_label("List ID").fill(list_id_text)
    bob.get_by_role("button", name="Join list").click()
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open").click()
    add_item(bob, "Eggs")
    # Anna refreshes to see Bob's item, then buys it
    page.reload()
    open_list(page, title)
    item_li(page, to_buy(page), "Eggs").get_by_role("checkbox").check()
    # Bob: no checkboxes anywhere, but the "Bought" list shows the item
    bob.reload()
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open").click()
    expect(bob.get_by_role("checkbox")).to_have_count(0)
    expect(bob.get_by_role("list", name="Bought", exact=True)).to_be_visible()
    expect(item_li(bob, bought(bob), "Eggs")).to_be_visible()
    ctx2.close()