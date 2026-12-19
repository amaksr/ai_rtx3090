"""UI tests for US-10.4–US-10.5 (T048): "Make shopper" and the member view."""

from playwright.sync_api import expect

from conftest import (
    sign_in,
    ui_create_list,
    ui_open_list,
    ui_second_page,
)


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def _bob_joins(page, browser, base_url):
    list_id = page.locator("#list-id").inner_text().strip()
    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    return page2


def test_make_shopper(page, browser, base_url):
    _open_week(page)
    page2 = _bob_joins(page, browser, base_url)

    # Anna re-opens the list; "Members" shows "Anna (shopper)" first, Bob plain
    page.reload()
    ui_open_list(page, "Week")
    members = page.get_by_role("list", name="Members")
    expect(members.get_by_role("listitem").filter(has_text="Anna (shopper)")).to_have_count(1)
    expect(members.get_by_role("listitem").filter(has_text="Bob")).to_have_count(1)
    expect(members.get_by_role("listitem").filter(has_text="Bob (shopper)")).to_have_count(0)

    # Anna adds an item so "Bought"/checkboxes are visible for her
    from conftest import ui_add_item

    ui_add_item(page, "Milk")
    expect(page.get_by_role("list", name="To buy").get_by_role("checkbox")).to_have_count(1)

    page.evaluate("window.__marker = 42")
    members.get_by_role("listitem").filter(has_text="Bob").get_by_role(
        "button", name="Make shopper"
    ).click()

    # her page shows no checkboxes and no "Finish shopping" but shows "Leave list"
    expect(page.get_by_role("list", name="To buy").get_by_role("checkbox")).to_have_count(0)
    expect(page.get_by_role("button", name="Finish shopping")).to_have_count(0)
    expect(page.get_by_role("button", name="Leave list")).to_have_count(1)
    assert page.evaluate("window.__marker") == 42

    # Bob, opening the list, sees "Finish shopping"
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role("button", name="Open").click()
    expect(page2.get_by_role("button", name="Finish shopping")).to_have_count(1)