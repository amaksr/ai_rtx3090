"""US-13.5–US-13.6 UI acceptance tests (T061)."""

from tests.ui.helpers_ui import (add_item, create_list, item_li, open_list, register,
                                 to_buy)
from playwright.sync_api import expect


def _setup(page, browser):
    register(page, "Anna")
    title = "US13 helpers"
    create_list(page, title)
    open_list(page, title)
    list_id_text = page.locator(".list-id").inner_text()
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    bob.get_by_label("List ID").fill(list_id_text)
    bob.get_by_role("button", name="Join list").click()
    return ctx2, bob


def test_make_helper_and_back(page, browser):
    ctx2, bob = _setup(page, browser)
    add_item(page, "Milk")
    members = page.get_by_role("list", name="Members")
    bob_li = members.get_by_role("listitem").filter(has_text="Bob")
    # "Make helper" toggles the "(helper)" suffix and the button becomes "Make member"
    bob_li.get_by_role("button", name="Make helper").click()
    expect(page.get_by_role("list", name="Members").get_by_role(
        "listitem").filter(has_text="Bob (helper)")).to_be_visible()
    members = page.get_by_role("list", name="Members")
    bob_li = members.get_by_role("listitem").filter(has_text="Bob (helper)")
    expect(bob_li.get_by_role("button", name="Make member")).to_be_visible()
    bob_li.get_by_role("button", name="Make member").click()
    expect(page.get_by_role("list", name="Members").get_by_role(
        "listitem").filter(has_text="Bob (helper)")).to_have_count(0)
    ctx2.close()


def test_helper_view(page, browser):
    ctx2, bob = _setup(page, browser)
    # Anna refreshes to see the new member, then makes Bob a helper
    page.reload()
    open_list(page, "US13 helpers")
    page.get_by_role("list", name="Members").get_by_role(
        "listitem").filter(has_text="Bob").get_by_role(
        "button", name="Make helper").click()
    # Bob opens the list
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text="US13 helpers").get_by_role(
        "button", name="Open").click()
    add_item(bob, "Eggs")
    # helper sees checkboxes and "Finish shopping", but no "Budget" field,
    # and "Leave list" like members
    expect(item_li(bob, to_buy(bob), "Eggs").get_by_role("checkbox")).to_be_visible()
    expect(bob.get_by_role("button", name="Finish shopping")).to_be_visible()
    expect(bob.get_by_label("Budget")).to_have_count(0)
    expect(bob.get_by_role("button", name="Leave list")).to_be_visible()
    ctx2.close()