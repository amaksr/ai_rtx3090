"""UI tests for US-06.5–US-06.6 (T032): merged line update and "Add all again"."""

from playwright.sync_api import expect

from conftest import sign_in, ui_add_item, ui_create_list, ui_open_list


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_adding_milk_updates_the_one_line(page):
    _open_week(page)
    ui_add_item(page, "Milk", quantity=1)
    page.evaluate("window.__marker = 42")
    ui_add_item(page, "milk", quantity=1)

    tobuy = page.get_by_role("list", name="To buy")
    # one line, updated in place to Milk (2) — no second row
    expect(tobuy.get_by_role("listitem")).to_have_count(1)
    expect(tobuy.get_by_role("listitem").filter(has_text="Milk (2)")).to_have_count(1)
    assert page.evaluate("window.__marker") == 42


def test_add_all_again(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    ui_add_item(page, "Eggs")
    tobuy = page.get_by_role("list", name="To buy")
    for name in ("Milk", "Eggs"):
        tobuy.get_by_role("listitem").filter(has_text=name).get_by_role(
            "checkbox"
        ).check()
    page.evaluate("window.__marker = 42")
    page.get_by_role("button", name="Finish shopping").click()

    # the trip is in "History" with an "Add all again" button
    history = page.get_by_role("list", name="History")
    expect(history.get_by_role("listitem")).to_have_count(1)
    history.get_by_role("button", name="Add all again").click()

    # the trip's items are back in "To buy" without a page reload
    expect(
        page.get_by_role("list", name="To buy").get_by_role("listitem")
    ).to_have_count(2)
    assert page.evaluate("window.__marker") == 42