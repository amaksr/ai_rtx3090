"""UI tests for US-14.5–US-14.6 (T064): units in the page."""

from playwright.sync_api import expect

from conftest import settle, sign_in, ui_add_item, ui_create_list, ui_open_list


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_add_flour_with_unit(page):
    _open_week(page)
    ui_add_item(page, "Flour", quantity=2, unit="kg")

    tobuy = page.get_by_role("list", name="To buy")
    expect(tobuy.get_by_role("listitem").filter(has_text="Flour (2 kg)")).to_have_count(1)
    # the add form is reset: "Unit" is back on "pcs"
    assert page.evaluate("() => document.getElementById('item-unit').value") == "pcs"


def test_increase_quantity_keeps_unit(page):
    _open_week(page)
    ui_add_item(page, "Flour", quantity=1, unit="kg")
    row = page.get_by_role("list", name="To buy").get_by_role("listitem")
    expect(row.filter(has_text="Flour (1 kg)")).to_have_count(1)

    row.filter(has_text="Flour (1 kg)").get_by_role(
        "button", name="Increase quantity"
    ).click()
    settle(page)
    expect(row.filter(has_text="Flour (2 kg)")).to_have_count(1)
    expect(row.filter(has_text="Flour (1 kg)")).to_have_count(0)


def test_often_bought_shows_unit(page):
    _open_week(page)
    # trip 1: Flour ×1 kg bought and finished
    ui_add_item(page, "Flour", quantity=1, unit="kg")
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Flour (1 kg)"
    ).get_by_role("checkbox").check()
    settle(page)
    page.get_by_role("button", name="Finish shopping").click()
    settle(page)

    # a fresh Flour ×2 kg stays in "To buy"
    ui_add_item(page, "Flour", quantity=2, unit="kg")

    frequent = page.get_by_role("list", name="Often bought")
    expect(frequent.get_by_role("listitem").filter(has_text="Flour, kg: 1 trip")).to_have_count(1)

    page.evaluate("window.__marker = 42")
    # "Add to list" adds into the same line: 2 kg + 1 kg merges to 3 kg
    frequent.get_by_role("listitem").filter(has_text="Flour, kg: 1 trip").get_by_role(
        "button", name="Add to list"
    ).click()
    settle(page)
    expect(
        page.get_by_role("list", name="To buy")
        .get_by_role("listitem")
        .filter(has_text="Flour (3 kg)")
    ).to_have_count(1)
    assert page.evaluate("window.__marker") == 42