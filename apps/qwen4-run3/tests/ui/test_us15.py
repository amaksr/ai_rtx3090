"""US-15.5–US-15.6 UI acceptance tests (T069)."""

from tests.ui.helpers_ui import (add_item, create_list, item_li, open_list, register,
                                 to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US15 list"
    create_list(page, title)
    open_list(page, title)
    add_item(page, "Milk")


def test_not_available_flow(page):
    _setup(page)
    # the "Not available" list is visible to everyone
    expect(page.get_by_role("list", name="Not available")).to_be_visible()
    # every "To buy" item has "Not available"; the shopper's item moves there
    milk = item_li(page, to_buy(page), "Milk")
    milk.get_by_role("button", name="Not available").click()
    expect(item_li(page, to_buy(page), "Milk")).to_have_count(0)
    na = item_li(page, page.get_by_role("list", name="Not available"), "Milk")
    expect(na).to_be_visible()
    # no checkbox there
    expect(na.get_by_role("checkbox")).to_have_count(0)
    # "Back to list" moves it back
    na.get_by_role("button", name="Back to list").click()
    expect(item_li(page, to_buy(page), "Milk")).to_be_visible()


def test_unavailable_item_returns_after_trip(page, browser):
    _setup(page)
    add_item(page, "Butter")
    item_li(page, to_buy(page), "Milk").get_by_role("button", name="Not available").click()
    item_li(page, to_buy(page), "Butter").get_by_role("checkbox").check()
    page.get_by_role("button", name="Finish shopping").click()
    # the previously unavailable item is back in "To buy" without a reload
    expect(item_li(page, to_buy(page), "Milk")).to_be_visible()


def test_member_sees_not_available_without_button(page, browser):
    register(page, "Anna")
    title = "US15 shared"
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
    # Anna marks Milk unavailable
    item_li(page, to_buy(page), "Milk").get_by_role("button", name="Not available").click()
    # Bob refreshes: he sees it in "Not available" without a "Back to list" button
    bob.reload()
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open").click()
    bob_na = item_li(bob, bob.get_by_role("list", name="Not available"), "Milk")
    expect(bob_na).to_be_visible()
    expect(bob_na.get_by_role("button", name="Back to list")).to_have_count(0)
    ctx2.close()