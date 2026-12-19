"""US-10.4–US-10.5 UI acceptance tests (T049)."""

from tests.ui.helpers_ui import (add_item, create_list, item_li, open_list, register,
                                 to_buy)
from playwright.sync_api import expect


def _setup(page, browser):
    register(page, "Anna")
    title = "US10 handover"
    create_list(page, title)
    open_list(page, title)
    list_id_text = page.locator(".list-id").inner_text()
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    bob.get_by_label("List ID").fill(list_id_text)
    bob.get_by_role("button", name="Join list").click()
    return ctx2, bob


def test_handover_ui(page, browser):
    ctx2, bob = _setup(page, browser)
    add_item(page, "Milk")
    # "Members" shows "Anna (shopper)" first, Bob without the suffix
    members = page.get_by_role("list", name="Members")
    expect(members.get_by_role("listitem").filter(has_text="Anna (shopper)")).to_be_visible()
    bob_li = members.get_by_role("listitem").filter(has_text="Bob")
    expect(bob_li).to_contain_text("Bob")
    # every other member has "Make shopper"
    expect(bob_li.get_by_role("button", name="Make shopper")).to_be_visible()
    # Anna has the shopper controls
    expect(item_li(page, to_buy(page), "Milk").get_by_role("checkbox")).to_be_visible()
    expect(page.get_by_role("button", name="Finish shopping")).to_be_visible()
    # after the handover, Anna's page shows the member view
    bob_li.get_by_role("button", name="Make shopper").click()
    expect(page.get_by_role("checkbox")).to_have_count(0)
    expect(page.get_by_role("button", name="Finish shopping")).to_have_count(0)
    expect(page.get_by_role("button", name="Leave list")).to_be_visible()
    # the new shopper opening the list sees "Finish shopping"
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text="US10 handover").get_by_role(
        "button", name="Open").click()
    expect(bob.get_by_role("button", name="Finish shopping")).to_be_visible()
    ctx2.close()