"""UI tests for US-02.6–US-02.7 (T016): "To buy" list and the add form."""

import re

from playwright.sync_api import expect

from conftest import sign_in, ui_add_item, ui_create_list, ui_open_list


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_to_buy_shows_name_quantity_note_author(page):
    _open_week(page)
    ui_add_item(page, "Milk", quantity=3, note="oat")

    tobuy = page.get_by_role("list", name="To buy")
    # fixed heading "To buy", not the list title
    expect(page.get_by_role("heading", name="To buy")).to_have_count(1)
    expect(page.get_by_role("heading", name="Week")).to_have_count(1)
    # row like "Milk (3)" including note and author name
    row = tobuy.get_by_role("listitem").filter(has_text="Milk (3)")
    expect(row).to_have_count(1)
    expect(row.filter(has_text="oat")).to_have_count(1)
    expect(row.filter(has_text="Anna")).to_have_count(1)


def test_quantity_one_shows_without_parenthesis(page):
    _open_week(page)
    ui_add_item(page, "Bread")
    tobuy = page.get_by_role("list", name="To buy")
    expect(tobuy.get_by_role("listitem").filter(has_text=re.compile(r"^Bread$|Bread"))).to_have_count(1)
    expect(tobuy.get_by_role("listitem").filter(has_text=re.compile(r"Bread \(1\)"))).to_have_count(0)


def test_add_form_resets_and_updates_without_reload(page):
    _open_week(page)
    page.evaluate("window.__marker = 42")
    ui_add_item(page, "Milk", quantity=3, note="oat")

    # the item appears with the user's name
    tobuy = page.get_by_role("list", name="To buy")
    expect(tobuy.get_by_role("listitem").filter(has_text="Milk (3)")).to_have_count(1)
    expect(tobuy.get_by_role("listitem").filter(has_text="Anna")).to_have_count(1)
    # fields reset
    expect(page.get_by_label("Item name")).to_have_value("")
    expect(page.get_by_label("Note")).to_have_value("")
    expect(page.get_by_label("Quantity")).to_have_value("1")
    # no full reload happened
    assert page.evaluate("window.__marker") == 42