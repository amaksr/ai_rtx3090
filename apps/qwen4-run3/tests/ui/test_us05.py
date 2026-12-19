"""US-05.5–US-05.6 UI acceptance tests (T029)."""

from tests.ui.helpers_ui import (add_item, bought, create_list, item_li, list_named,
                                 open_list, register, to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US05 list"
    create_list(page, title)
    open_list(page, title)
    return title


def test_finish_shopping_visibility_and_flow(page):
    title = _setup(page)
    finish = page.get_by_role("button", name="Finish shopping")
    # the shopper sees it, disabled while "Bought" is empty
    expect(finish).to_be_visible()
    expect(finish).to_be_disabled()
    add_item(page, "Milk")
    item_li(page, to_buy(page), "Milk").get_by_role("checkbox").check()
    expect(finish).to_be_enabled()
    url_before = page.url
    finish.click()
    # "Bought" empties and "History" shows the trip, without a reload
    expect(item_li(page, bought(page), "Milk")).to_have_count(0)
    history = list_named(page, "History")
    trip = history.get_by_role("listitem").first
    import re
    expect(trip).to_contain_text(re.compile(r"\d{4}-\d{2}-\d{2}"))
    expect(trip).to_contain_text("1 item")
    assert page.url == url_before
    # survives a reload
    page.reload()
    open_list(page, title)
    expect(list_named(page, "History").get_by_role("listitem").filter(
        has_text="1 item")).to_be_visible()


def test_member_does_not_see_finish_button(page, browser):
    register(page, "Anna")
    title = "US05 shared"
    create_list(page, title)
    open_list(page, title)
    list_id_text = page.locator(".list-id").inner_text()
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    bob.get_by_label("List ID").fill(list_id_text)
    bob.get_by_role("button", name="Join list").click()
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open").click()
    expect(bob.get_by_role("button", name="Finish shopping")).to_have_count(0)
    # but everyone sees "History"
    expect(bob.get_by_role("list", name="History")).to_be_visible()
    ctx2.close()