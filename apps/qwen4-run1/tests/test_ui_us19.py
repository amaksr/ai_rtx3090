"""UI tests for US-19.4–US-19.5 (T084): urgent items in the page."""

import re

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


def _order(page):
    """The item names in "To buy", top to bottom."""
    rows = page.get_by_role("list", name="To buy").get_by_role(
        "listitem"
    ).all_inner_texts()
    names = []
    for t in rows:
        m = re.match(r"\s*(Milk|Bread|Eggs|Tea)", t)
        assert m, "unexpected row: " + t
        names.append(m.group(1))
    return names


def test_urgent_order(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    ui_add_item(page, "Bread")
    ui_add_item(page, "Eggs")
    assert _order(page) == ["Milk", "Bread", "Eggs"]

    tobuy = page.get_by_role("list", name="To buy")
    page.evaluate("window.__marker = 42")
    tobuy.get_by_role("listitem").filter(has_text="Eggs").get_by_role(
        "button", name="Mark as urgent"
    ).click()
    settle(page)

    # urgent first, "Urgent" shown on it, no reload
    assert _order(page) == ["Eggs", "Milk", "Bread"]
    expect(
        tobuy.get_by_role("listitem")
        .filter(has_text="Eggs")
        .get_by_text("Urgent", exact=True)
    ).to_have_count(1)
    assert page.evaluate("window.__marker") == 42

    # "Not urgent" brings back the order
    tobuy.get_by_role("listitem").filter(has_text="Eggs").get_by_role(
        "button", name="Not urgent"
    ).click()
    settle(page)
    assert _order(page) == ["Milk", "Bread", "Eggs"]
    expect(tobuy.get_by_text("Urgent", exact=True)).to_have_count(0)


def test_urgent_order_within_category(page):
    _open_week(page)
    ui_add_item(page, "Milk", category="Dairy")
    ui_add_item(page, "Bread", category="Bakery")
    ui_add_item(page, "Eggs", category="Dairy")
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Eggs"
    ).get_by_role("button", name="Mark as urgent").click()
    settle(page)

    # the urgent-first order also holds when one category is shown
    page.get_by_label("Show category").select_option("Dairy")
    settle(page)
    assert _order(page) == ["Eggs", "Milk"]


def test_other_person_urgent_item(page, browser, base_url):
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()
    ui_add_item(page, "Milk")

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role(
        "button", name="Open"
    ).click()
    settle(page2)
    ui_add_item(page2, "Eggs")
    page2.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Eggs"
    ).get_by_role("button", name="Mark as urgent").click()
    settle(page2)

    # Anna re-opens the list: Bob's urgent Eggs is first and shows "Urgent" ...
    page.reload()
    ui_open_list(page, "Week")
    assert _order(page) == ["Eggs", "Milk"]
    tobuy = page.get_by_role("list", name="To buy")
    expect(
        tobuy.get_by_role("listitem")
        .filter(has_text="Eggs")
        .get_by_text("Urgent", exact=True)
    ).to_have_count(1)
    # ... but has neither button (they are only on the user's own items)
    eggs_row = tobuy.get_by_role("listitem").filter(has_text="Eggs")
    expect(eggs_row.get_by_role("button", name="Mark as urgent")).to_have_count(0)
    expect(eggs_row.get_by_role("button", name="Not urgent")).to_have_count(0)
    # Anna's own item still has its button
    expect(
        tobuy.get_by_role("listitem")
        .filter(has_text="Milk")
        .get_by_role("button", name="Mark as urgent")
    ).to_have_count(1)