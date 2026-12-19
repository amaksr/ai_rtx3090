"""US-02.6–US-02.7 UI acceptance tests (T017)."""

from tests.ui.helpers_ui import add_item, create_list, item_li, open_list, register, to_buy
from playwright.sync_api import expect


def _open_empty_list(page):
    register(page, "Anna")
    title = "US02 list"
    create_list(page, title)
    open_list(page, title)


def test_add_form_and_to_buy_page(page):
    _open_empty_list(page)
    # the add form fields and the "To buy" list exist
    expect(page.get_by_label("Item name")).to_be_visible()
    expect(page.get_by_label("Quantity")).to_have_value("1")
    expect(page.get_by_label("Note")).to_be_visible()
    expect(page.get_by_role("button", name="Add", exact=True)).to_be_visible()
    expect(page.get_by_role("list", name="To buy")).to_be_visible()


def test_add_item_shows_quantity_author_and_note(page):
    _open_empty_list(page)
    add_item(page, "Milk", quantity=3, note="oat")
    line = item_li(page, to_buy(page), "Milk (3)")
    expect(line).to_be_visible()
    expect(line).to_contain_text("Anna")  # author name
    expect(line).to_contain_text("oat")   # note
    # quantity 1 shows without (1)
    add_item(page, "Bread")
    expect(item_li(page, to_buy(page), "Bread")).to_be_visible()
    expect(item_li(page, to_buy(page), "Bread (1)")).to_have_count(0)


def test_after_add_no_reload_and_fields_reset(page):
    _open_empty_list(page)
    url_before = page.url
    add_item(page, "Milk", quantity=2, note="cold")
    expect(item_li(page, to_buy(page), "Milk (2)")).to_be_visible()
    # no full page reload happened
    assert page.url == url_before
    # the fields reset
    expect(page.get_by_label("Item name")).to_have_value("")
    expect(page.get_by_label("Note")).to_have_value("")
    expect(page.get_by_label("Quantity")).to_have_value("1")