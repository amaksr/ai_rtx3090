"""UI tests for US-03.5–US-03.7 (T020): ownership controls in "To buy"."""

from playwright.sync_api import expect

from conftest import sign_in, ui_add_item, ui_create_list, ui_open_list, ui_second_page


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_increase_and_decrease_own_item(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    tobuy = page.get_by_role("list", name="To buy")
    row = tobuy.get_by_role("listitem").filter(has_text="Milk")

    row.get_by_role("button", name="Increase quantity").click()
    expect(tobuy.get_by_role("listitem").filter(has_text="Milk (2)")).to_have_count(1)

    # the change survives a page reload (reopen the list after reloading)
    page.reload()
    ui_open_list(page, "Week")
    expect(
        page.get_by_role("list", name="To buy")
        .get_by_role("listitem")
        .filter(has_text="Milk (2)")
    ).to_have_count(1)

    page.get_by_role("button", name="Decrease quantity").click()
    expect(
        page.get_by_role("list", name="To buy")
        .get_by_role("listitem")
        .filter(has_text="Milk")
    ).to_have_count(1)
    expect(
        page.get_by_role("list", name="To buy")
        .get_by_role("listitem")
        .filter(has_text="Milk (")
    ).to_have_count(0)


def test_decrease_disabled_at_one(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    row = page.get_by_role("list", name="To buy").get_by_role("listitem")
    expect(row.get_by_role("button", name="Decrease quantity")).to_be_disabled()


def test_delete_own_item(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    page.evaluate("window.__marker = 42")
    page.get_by_role("button", name="Delete").click()
    expect(
        page.get_by_role("list", name="To buy").get_by_role("listitem")
    ).to_have_count(0)
    # no full reload happened
    assert page.evaluate("window.__marker") == 42
    # still gone after a reload
    page.reload()
    ui_open_list(page, "Week")
    expect(
        page.get_by_role("list", name="To buy").get_by_role("listitem")
    ).to_have_count(0)


def test_others_items_have_no_buttons(page, browser, base_url):
    # Anna creates the list; Bob joins and adds an item; Anna sees it without buttons
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()
    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role("button", name="Open").click()
    ui_add_item(page2, "Milk")

    # Bob's own view has the buttons
    row2 = page2.get_by_role("list", name="To buy").get_by_role("listitem")
    expect(row2.get_by_role("button", name="Increase quantity")).to_have_count(1)

    # Anna re-opens the list and sees Bob's item with none of the three buttons
    page.reload()
    ui_open_list(page, "Week")
    row = page.get_by_role("list", name="To buy").get_by_role("listitem")
    expect(row).to_have_count(1)
    expect(row.get_by_role("button", name="Increase quantity")).to_have_count(0)
    expect(row.get_by_role("button", name="Decrease quantity")).to_have_count(0)
    expect(row.get_by_role("button", name="Delete")).to_have_count(0)