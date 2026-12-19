"""US-07.4–US-07.5 UI acceptance tests (T037)."""

from tests.ui.helpers_ui import add_item, create_list, item_li, open_list, register, to_buy
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US07 list"
    create_list(page, title)
    open_list(page, title)


def test_category_select_defaults_and_reset(page):
    _setup(page)
    select = page.get_by_label("Category", exact=True)
    options = select.locator("option").all_inner_texts()
    assert options == ["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"]
    expect(select).to_have_value("Other")
    add_item(page, "Milk", category="Dairy")
    expect(item_li(page, to_buy(page), "Milk")).to_contain_text("Dairy")
    expect(select).to_have_value("Other")  # back to "Other" after "Add"


def test_category_on_every_line(page):
    _setup(page)
    add_item(page, "Bread", category="Bakery")
    expect(item_li(page, to_buy(page), "Bread")).to_contain_text("Bakery")


def test_show_category_filter(page):
    _setup(page)
    add_item(page, "Milk", category="Dairy")
    add_item(page, "Bread", category="Bakery")
    filter_select = page.get_by_label("Show category")
    options = filter_select.locator("option").all_inner_texts()
    assert options[0] == "All categories"
    assert options[1:] == ["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"]
    filter_select.select_option("Bakery")
    expect(item_li(page, to_buy(page), "Bread")).to_be_visible()
    expect(item_li(page, to_buy(page), "Milk")).to_have_count(0)
    filter_select.select_option("All categories")
    expect(item_li(page, to_buy(page), "Milk")).to_be_visible()
    expect(item_li(page, to_buy(page), "Bread")).to_be_visible()