"""UI tests for US-08.5–US-08.6 (T040): money display, total, budget (T040)."""

from playwright.sync_api import expect

from conftest import sign_in, ui_add_item, ui_create_list, ui_open_list, ui_second_page


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_price_and_total(page):
    _open_week(page)
    ui_add_item(page, "Milk", quantity=2, price="1.25")
    tobuy = page.get_by_role("list", name="To buy")
    expect(tobuy.get_by_role("listitem").filter(has_text="@ 1.25")).to_have_count(1)
    expect(page.get_by_text("Total: 2.50")).to_have_count(1)


def test_budget_and_over_budget(page):
    _open_week(page)
    ui_add_item(page, "Milk", quantity=2, price="1.25")
    page.get_by_label("Budget").fill("2.00")
    page.get_by_role("button", name="Save budget").click()

    expect(page.get_by_text("Over budget")).to_have_count(1)

    # it survives a page reload
    page.reload()
    ui_open_list(page, "Week")
    expect(page.get_by_text("Over budget")).to_have_count(1)


def test_member_sees_no_budget_field(page, browser, base_url):
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()
    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role("button", name="Open").click()
    expect(page2.get_by_label("Budget")).to_have_count(0)
    expect(page2.get_by_role("button", name="Save budget")).to_have_count(0)