"""UI tests for US-05.5–US-05.6 (T028): "Finish shopping" and "History"."""

import re

from playwright.sync_api import expect

from conftest import (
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


def test_finish_shopping_button_state(page):
    _open_week(page)
    ui_add_item(page, "Milk")

    finish = page.get_by_role("button", name="Finish shopping")
    # visible for the shopper, disabled while "Bought" is empty
    expect(finish).to_have_count(1)
    expect(finish).to_be_disabled()

    # enabled after an item is checked
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    ).get_by_role("checkbox").check()
    expect(finish).to_be_enabled()


def test_member_does_not_see_finish(page, browser, base_url):
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()
    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role("button", name="Open").click()
    expect(page2.get_by_role("button", name="Finish shopping")).to_have_count(0)


def test_finish_moves_trip_to_history_without_reload(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    ui_add_item(page, "Bread")
    tobuy = page.get_by_role("list", name="To buy")
    for name in ("Milk", "Bread"):
        tobuy.get_by_role("listitem").filter(has_text=name).get_by_role(
            "checkbox"
        ).check()
    expect(page.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(2)

    page.evaluate("window.__marker = 42")
    page.get_by_role("button", name="Finish shopping").click()

    # "Bought" is empty and the trip is at the top of "History"
    expect(page.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(0)
    history = page.get_by_role("list", name="History")
    expect(history.get_by_role("listitem")).to_have_count(1)
    row = history.get_by_role("listitem").first
    # YYYY-MM-DD date and "2 items"
    expect(row).to_have_text(re.compile(r"\d{4}-\d{2}-\d{2}.*2 items"))

    # no full reload happened
    assert page.evaluate("window.__marker") == 42

    # the result survives a page reload
    page.reload()
    ui_open_list(page, "Week")
    expect(
        page.get_by_role("list", name="History")
        .get_by_role("listitem")
        .filter(has_text="2 items")
    ).to_have_count(1)
    expect(page.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(0)