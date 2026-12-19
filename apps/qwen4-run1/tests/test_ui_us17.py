"""UI tests for US-17.6 (T076): "Recently deleted" and "Restore"."""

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


def _delete_milk(page):
    ui_add_item(page, "Milk")
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    ).get_by_role("button", name="Delete").click()
    settle(page)


def test_delete_restore_round_trip(page):
    _open_week(page)
    _delete_milk(page)

    recently = page.get_by_role("list", name="Recently deleted")
    expect(recently.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    expect(page.get_by_role("list", name="To buy").get_by_role("listitem")).to_have_count(0)

    page.evaluate("window.__marker = 42")
    recently.get_by_role("listitem").filter(has_text="Milk").get_by_role(
        "button", name="Restore"
    ).click()
    settle(page)

    # back in "To buy", out of "Recently deleted", without a reload
    expect(
        page.get_by_role("list", name="To buy")
        .get_by_role("listitem")
        .filter(has_text="Milk")
    ).to_have_count(1)
    expect(recently.get_by_role("listitem")).to_have_count(0)
    assert page.evaluate("window.__marker") == 42


def test_other_people_have_no_restore_button(page, browser, base_url):
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()
    _delete_milk(page)

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role(
        "button", name="Open"
    ).click()
    settle(page2)

    recently = page2.get_by_role("list", name="Recently deleted")
    # Bob sees Anna's deleted item ...
    expect(recently.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    # ... but no "Restore" button on it
    expect(recently.get_by_role("button", name="Restore", exact=True)).to_have_count(0)

    # Bob's own deleted item does have the button
    ui_add_item(page2, "Tea")
    page2.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Tea"
    ).get_by_role("button", name="Delete").click()
    settle(page2)
    expect(
        recently.get_by_role("listitem")
        .filter(has_text="Tea")
        .get_by_role("button", name="Restore", exact=True)
    ).to_have_count(1)


def test_archived_list_has_no_restore_buttons(page):
    _open_week(page)
    _delete_milk(page)
    page.get_by_role("button", name="Archive list").click()
    page.get_by_role("button", name="Back to My lists").click()
    ui_open_list(page, "Week")

    recently = page.get_by_role("list", name="Recently deleted")
    expect(recently.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    expect(recently.get_by_role("button", name="Restore", exact=True)).to_have_count(0)