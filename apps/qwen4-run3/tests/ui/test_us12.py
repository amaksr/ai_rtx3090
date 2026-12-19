"""US-12.4–US-12.5 UI acceptance tests (T057)."""

from tests.ui.helpers_ui import (add_item, create_list, go_home, item_li, open_list,
                                 register, to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US12 list"
    create_list(page, title)
    open_list(page, title)
    add_item(page, "Milk")


def test_archive_and_restore_move(page):
    title = "US12 list"
    _setup(page)
    # "Archive list" moves the list to "Archived lists" without a reload
    page.get_by_role("button", name="Archive list").click()
    go_home(page)
    expect(page.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title)).to_have_count(0)
    expect(page.get_by_role("list", name="Archived lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open")).to_be_visible()
    # "Restore list" moves it back
    open_list(page, title)
    page.get_by_role("button", name="Restore list").click()
    go_home(page)
    expect(page.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title)).to_be_visible()


def test_archived_open_list(page):
    title = "US12 archived"
    _setup(page)
    page.get_by_role("button", name="Archive list").click()
    # the open list shows the archived notice and hides every write control
    expect(page.get_by_text("This list is archived.")).to_be_visible()
    expect(page.get_by_label("Item name")).to_have_count(0)
    expect(page.get_by_role("checkbox")).to_have_count(0)
    expect(page.get_by_role("button", name="Increase quantity")).to_have_count(0)
    expect(page.get_by_role("button", name="Delete")).to_have_count(0)
    expect(page.get_by_role("button", name="Add all again")).to_have_count(0)
    expect(page.get_by_role("button", name="Add to list")).to_have_count(0)
    expect(page.get_by_role("button", name="Finish shopping")).to_have_count(0)
    # the item is still readable in "To buy"
    expect(item_li(page, to_buy(page), "Milk")).to_be_visible()