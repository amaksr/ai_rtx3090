"""UI tests for US-15.5–US-15.6 (T068): the "Not available" list."""

from playwright.sync_api import expect

from conftest import (
    settle,
    sign_in,
    ui_add_item,
    ui_create_list,
    ui_open_list,
    ui_second_page,
)


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_not_available_round_trip(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    tobuy = page.get_by_role("list", name="To buy")

    page.evaluate("window.__marker = 42")
    tobuy.get_by_role("listitem").filter(has_text="Milk").get_by_role(
        "button", name="Not available"
    ).click()
    settle(page)

    # Milk moved from "To buy" to "Not available", without a reload
    unavailable = page.get_by_role("list", name="Not available")
    expect(unavailable.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    expect(tobuy.get_by_role("listitem").filter(has_text="Milk")).to_have_count(0)
    assert page.evaluate("window.__marker") == 42

    # no checkbox and no other buttons on the row
    row = unavailable.get_by_role("listitem").filter(has_text="Milk")
    expect(row.get_by_role("checkbox")).to_have_count(0)
    expect(row.get_by_role("button", name="Increase quantity")).to_have_count(0)
    expect(row.get_by_role("button", name="Delete")).to_have_count(0)
    expect(row.get_by_role("button", name="Comments")).to_have_count(0)

    # "Back to list" moves it back
    row.get_by_role("button", name="Back to list").click()
    settle(page)
    expect(tobuy.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    expect(unavailable.get_by_role("listitem")).to_have_count(0)


def test_member_sees_not_available_without_buttons(page, browser, base_url):
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()
    ui_add_item(page, "Milk")
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    ).get_by_role("button", name="Not available").click()
    settle(page)

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role(
        "button", name="Open"
    ).click()
    settle(page2)

    unavailable = page2.get_by_role("list", name="Not available")
    expect(unavailable.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    # members see no "Back to list" and no checkboxes
    expect(unavailable.get_by_role("button", name="Back to list")).to_have_count(0)
    expect(unavailable.get_by_role("checkbox")).to_have_count(0)


def test_finish_resets_unavailable_without_reload(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    ui_add_item(page, "Bread")
    tobuy = page.get_by_role("list", name="To buy")
    tobuy.get_by_role("listitem").filter(has_text="Milk").get_by_role(
        "button", name="Not available"
    ).click()
    settle(page)
    # Bread gets bought and the trip finished
    tobuy.get_by_role("listitem").filter(has_text="Bread").get_by_role(
        "checkbox"
    ).check()
    settle(page)
    page.evaluate("window.__marker = 42")
    page.get_by_role("button", name="Finish shopping").click()
    settle(page)

    # Milk is back in "To buy", without a page reload
    expect(
        page.get_by_role("list", name="To buy")
        .get_by_role("listitem")
        .filter(has_text="Milk")
    ).to_have_count(1)
    expect(page.get_by_role("list", name="Not available").get_by_role("listitem")).to_have_count(0)
    assert page.evaluate("window.__marker") == 42