"""US-18.5–US-18.6 UI acceptance tests (T081)."""

from tests.ui.helpers_ui import (add_item, create_list, go_home, item_li, open_list,
                                 register, to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US18 list"
    create_list(page, title)
    open_list(page, title)


def test_save_use_delete_template(page):
    _setup(page)
    add_item(page, "Milk", quantity=2)
    add_item(page, "Bread")
    page.get_by_label("Template name").fill("Weekly")
    page.get_by_role("button", name="Save as template").click()
    templates = page.get_by_role("list", name="Templates")
    expect(templates.get_by_role("listitem").filter(has_text="Weekly: 2 items")).to_be_visible()
    # "Use" fills "To buy" without a reload (in another list)
    other = "US18 other"
    page.get_by_role("button", name="Back", exact=True).click()
    create_list(page, other)
    open_list(page, other)
    url_before = page.url
    page.get_by_role("list", name="Templates").get_by_role(
        "listitem").filter(has_text="Weekly: 2 items").get_by_role(
        "button", name="Use").click()
    expect(item_li(page, to_buy(page), "Milk (2)")).to_be_visible()
    expect(item_li(page, to_buy(page), "Bread")).to_be_visible()
    assert page.url == url_before
    # singular label
    go_home(page)
    create_list(page, "US18 single")
    open_list(page, "US18 single")
    add_item(page, "Eggs")
    page.get_by_label("Template name").fill("Egg run")
    page.get_by_role("button", name="Save as template").click()
    expect(page.get_by_role("list", name="Templates").get_by_role(
        "listitem").filter(has_text="Egg run: 1 item")).to_be_visible()
    # "Delete template" removes it
    page.get_by_role("list", name="Templates").get_by_role(
        "listitem").filter(has_text="Egg run: 1 item").get_by_role(
        "button", name="Delete template").click()
    expect(page.get_by_role("list", name="Templates").get_by_role(
        "listitem").filter(has_text="Egg run")).to_have_count(0)


def test_use_hidden_when_archived(page):
    _setup(page)
    add_item(page, "Milk")
    page.get_by_label("Template name").fill("Weekly")
    page.get_by_role("button", name="Save as template").click()
    page.get_by_role("button", name="Archive list").click()
    templates = page.get_by_role("list", name="Templates")
    expect(templates.get_by_role("listitem").filter(has_text="Weekly: 1 item")).to_be_visible()
    expect(templates.get_by_role("button", name="Use")).to_have_count(0)
    # "Save as template" stays visible when archived
    expect(page.get_by_role("button", name="Save as template")).to_be_visible()