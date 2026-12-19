"""US-17.6 UI acceptance test (T077)."""

from tests.ui.helpers_ui import (add_item, create_list, item_li, open_list, register,
                                 to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US17 list"
    create_list(page, title)
    open_list(page, title)


def test_delete_and_restore(page):
    _setup(page)
    add_item(page, "Milk", quantity=2)
    add_item(page, "Bread")
    url_before = page.url
    item_li(page, to_buy(page), "Milk (2)").get_by_role("button", name="Delete").click()
    # it is in "Recently deleted" with quantity and author name
    deleted = page.get_by_role("list", name="Recently deleted")
    entry = deleted.get_by_role("listitem").filter(has_text="Milk (2)")
    expect(entry).to_be_visible()
    expect(entry).to_contain_text("Anna")
    # "Restore" moves it back to "To buy" without a reload
    entry.get_by_role("button", name="Restore").click()
    expect(item_li(page, to_buy(page), "Milk (2)")).to_be_visible()
    assert page.url == url_before


def test_last_deleted_first_and_others_have_no_restore(page, browser):
    _setup(page)
    # Bob joins and adds an item; both delete
    list_id_text = page.locator(".list-id").inner_text()
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    bob.get_by_label("List ID").fill(list_id_text)
    bob.get_by_role("button", name="Join list").click()
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text="US17 list").get_by_role(
        "button", name="Open").click()
    add_item(bob, "Eggs")
    bob.get_by_role("listitem").filter(has_text="Eggs").get_by_role(
        "button", name="Delete").click()
    add_item(page, "Bread")
    item_li(page, to_buy(page), "Bread").get_by_role("button", name="Delete").click()
    # everyone sees "Recently deleted", last deleted first: Bread (Anna) then Eggs (Bob)
    deleted = page.get_by_role("list", name="Recently deleted")
    entries = deleted.get_by_role("listitem")
    expect(entries.nth(0)).to_contain_text("Bread")
    expect(entries.nth(1)).to_contain_text("Eggs")
    # own items have "Restore"; other people's items have none
    expect(entries.nth(0).get_by_role("button", name="Restore")).to_be_visible()
    expect(entries.nth(1).get_by_role("button", name="Restore")).to_have_count(0)
    ctx2.close()


def test_restore_hidden_when_archived(page):
    _setup(page)
    add_item(page, "Milk")
    item_li(page, to_buy(page), "Milk").get_by_role("button", name="Delete").click()
    page.get_by_role("button", name="Archive list").click()
    expect(page.get_by_role("button", name="Restore", exact=True)).to_have_count(0)