"""UI tests for US-13.5–US-13.6 (T060): making helpers and shopping as one."""

from playwright.sync_api import expect

from conftest import (
    sign_in,
    ui_add_item,
    ui_create_list,
    ui_open_list,
    ui_second_page,
)


def _week_with_bob(page, browser, base_url):
    """Anna opens "Week", Bob joins it; returns (page, page2, list_id)."""
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")
    list_id = page.locator("#list-id").inner_text().strip()

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page.reload()
    ui_open_list(page, "Week")
    return page, page2, list_id


def test_make_helper_round_trip(page, browser, base_url):
    page, _page2, _list_id = _week_with_bob(page, browser, base_url)
    members = page.get_by_role("list", name="Members")
    expect(members.get_by_role("listitem").filter(has_text="Anna (shopper)")).to_have_count(1)
    expect(members.get_by_role("listitem").filter(has_text="Bob")).to_have_count(1)

    page.evaluate("window.__marker = 42")
    bob_row = members.get_by_role("listitem").filter(has_text="Bob")
    bob_row.get_by_role("button", name="Make helper").click()

    # "Bob (helper)" and the button becomes "Make member", without a reload
    expect(members.get_by_role("listitem").filter(has_text="Bob (helper)")).to_have_count(1)
    bob_row = members.get_by_role("listitem").filter(has_text="Bob (helper)")
    expect(bob_row.get_by_role("button", name="Make member")).to_have_count(1)
    assert page.evaluate("window.__marker") == 42

    bob_row.get_by_role("button", name="Make member").click()
    expect(members.get_by_role("listitem").filter(has_text="Bob (helper)")).to_have_count(0)
    expect(
        members.get_by_role("listitem")
        .filter(has_text="Bob")
        .get_by_role("button", name="Make helper")
    ).to_have_count(1)


def test_helper_shops_like_the_shopper(page, browser, base_url):
    page, page2, _list_id = _week_with_bob(page, browser, base_url)
    ui_add_item(page, "Milk")

    # Anna makes Bob a helper
    page.get_by_role("list", name="Members").get_by_role("listitem").filter(
        has_text="Bob"
    ).get_by_role("button", name="Make helper").click()

    # Bob opens the list
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role(
        "button", name="Open"
    ).click()

    # he sees checkboxes and "Finish shopping" ...
    tobuy = page2.get_by_role("list", name="To buy")
    expect(
        tobuy.get_by_role("listitem").filter(has_text="Milk").get_by_role("checkbox")
    ).to_have_count(1)
    expect(page2.get_by_role("button", name="Finish shopping")).to_have_count(1)
    # ... and "Leave list"
    expect(page2.get_by_role("button", name="Leave list")).to_have_count(1)
    # ... but no shopper controls: no "Budget", no rename, no archive, no roles
    expect(page2.get_by_label("Budget", exact=True)).to_have_count(0)
    expect(page2.get_by_label("New title")).to_have_count(0)
    expect(page2.get_by_role("button", name="Rename")).to_have_count(0)
    expect(page2.get_by_role("button", name="Archive list")).to_have_count(0)
    expect(page2.get_by_role("button", name="Make shopper")).to_have_count(0)
    expect(page2.get_by_role("button", name="Make helper")).to_have_count(0)
    expect(page2.get_by_role("button", name="Remove")).to_have_count(0)

    # checking an item moves it to "Bought"
    tobuy.get_by_role("listitem").filter(has_text="Milk").get_by_role("checkbox").check()
    expect(page2.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(1)

    # finishing the trip puts it in "History"
    page2.get_by_role("button", name="Finish shopping").click()
    expect(page2.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(0)
    expect(page2.get_by_role("list", name="History").get_by_role("listitem")).to_have_count(1)