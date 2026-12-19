"""UI tests for US-04.4–US-04.6 (T024): checkboxes and the "Bought" list."""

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


def test_shopper_checks_and_unchecks(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    ui_add_item(page, "Bread")
    tobuy = page.get_by_role("list", name="To buy")
    bought = page.get_by_role("list", name="Bought", exact=True)

    # a checkbox on every "To buy" item
    expect(tobuy.get_by_role("listitem").get_by_role("checkbox")).to_have_count(2)

    # checking Milk moves it to "Bought"
    milk_row = tobuy.get_by_role("listitem").filter(has_text="Milk")
    milk_row.get_by_role("checkbox").check()
    expect(bought.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    expect(tobuy.get_by_role("listitem").filter(has_text="Milk")).to_have_count(0)
    expect(tobuy.get_by_role("listitem")).to_have_count(1)  # only Bread left

    # the state survives a page reload
    page.reload()
    ui_open_list(page, "Week")
    expect(
        page.get_by_role("list", name="Bought", exact=True)
        .get_by_role("listitem")
        .filter(has_text="Milk")
    ).to_have_count(1)

    # unchecking moves it back to "To buy"
    page.get_by_role("list", name="Bought", exact=True).get_by_role("listitem").filter(
        has_text="Milk"
    ).get_by_role("checkbox").uncheck()
    expect(
        page.get_by_role("list", name="To buy")
        .get_by_role("listitem")
        .filter(has_text="Milk")
    ).to_have_count(1)
    expect(page.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(
        0
    )


def test_member_sees_bought_without_checkboxes(page, browser, base_url):
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role("button", name="Open").click()
    ui_add_item(page2, "Milk")

    # the shopper (Anna) re-opens the list and buys the item
    page.reload()
    ui_open_list(page, "Week")
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    ).get_by_role("checkbox").check()

    # Bob sees the bought item in "Bought" but no checkboxes anywhere
    page2.reload()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role("button", name="Open").click()
    bought = page2.get_by_role("list", name="Bought", exact=True)
    expect(bought.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    expect(bought.get_by_role("checkbox")).to_have_count(0)
    expect(page2.get_by_role("list", name="To buy").get_by_role("checkbox")).to_have_count(0)