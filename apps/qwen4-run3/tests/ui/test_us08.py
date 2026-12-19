"""US-08.5–US-08.6 UI acceptance tests (T041)."""

from tests.ui.helpers_ui import (add_item, create_list, item_li, open_list, register,
                                 to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US08 list"
    create_list(page, title)
    open_list(page, title)
    return title


def test_price_field_and_line(page):
    _setup(page)
    expect(page.get_by_label("Price")).to_have_value("")  # empty by default
    add_item(page, "Milk", quantity=2, price="1.25")
    line = item_li(page, to_buy(page), "Milk (2)")
    expect(line).to_contain_text("@ 1.25")
    # the page shows Total: 2.50 (two decimals, dot)
    expect(page.get_by_text("Total: 2.50")).to_be_visible()
    # the Price field is cleared after "Add"
    expect(page.get_by_label("Price")).to_have_value("")


def test_budget_and_over_budget(page):
    title = _setup(page)
    add_item(page, "Milk", quantity=2, price="1.25")
    # the shopper sees Budget + Save budget
    expect(page.get_by_label("Budget")).to_be_visible()
    page.get_by_label("Budget").fill("2.00")
    page.get_by_role("button", name="Save budget").click()
    expect(page.get_by_text("Over budget")).to_be_visible()
    # also after a reload
    page.reload()
    open_list(page, title)
    expect(page.get_by_text("Over budget")).to_be_visible()
    # an empty field clears the budget
    page.get_by_label("Budget").fill("")
    page.get_by_role("button", name="Save budget").click()
    expect(page.get_by_text("Over budget")).to_have_count(0)


def test_member_sees_no_budget_controls(page, browser):
    register(page, "Anna")
    title = "US08 shared"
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
    expect(bob.get_by_label("Budget")).to_have_count(0)
    expect(bob.get_by_role("button", name="Save budget")).to_have_count(0)
    ctx2.close()