"""US-03.5–US-03.7 UI acceptance tests (T021)."""

from tests.ui.helpers_ui import add_item, create_list, item_li, open_list, register, to_buy
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US03 list"
    create_list(page, title)
    open_list(page, title)
    add_item(page, "Milk")
    add_item(page, "Bread", quantity=2)
    return title


def test_own_item_buttons(page):
    _setup(page)
    milk = item_li(page, to_buy(page), "Milk")
    expect(milk.get_by_role("button", name="Increase quantity")).to_be_visible()
    decrease = milk.get_by_role("button", name="Decrease quantity")
    expect(decrease).to_be_visible()
    expect(decrease).to_be_disabled()  # disabled at quantity 1
    expect(milk.get_by_role("button", name="Delete")).to_be_visible()


def test_increase_and_decrease(page):
    title = _setup(page)
    milk = item_li(page, to_buy(page), "Milk")
    milk.get_by_role("button", name="Increase quantity").click()
    expect(item_li(page, to_buy(page), "Milk (2)")).to_be_visible()
    # survives a reload
    page.reload()
    open_list(page, title)
    expect(item_li(page, to_buy(page), "Milk (2)")).to_be_visible()
    item_li(page, to_buy(page), "Milk (2)").get_by_role(
        "button", name="Decrease quantity").click()
    expect(item_li(page, to_buy(page), "Milk")).to_be_visible()
    expect(item_li(page, to_buy(page), "Milk (2)")).to_have_count(0)


def test_delete(page):
    title = _setup(page)
    item_li(page, to_buy(page), "Milk").get_by_role("button", name="Delete").click()
    expect(item_li(page, to_buy(page), "Milk")).to_have_count(0)
    page.reload()
    open_list(page, title)
    expect(item_li(page, to_buy(page), "Milk")).to_have_count(0)


def test_other_people_items_have_no_buttons(page, browser):
    # Bob adds an item to Anna's list; Anna sees no quantity/delete buttons on it
    register(page, "Anna")
    title = "US03 shared"
    create_list(page, title)
    open_list(page, title)
    list_id_text = page.locator(".list-id").inner_text()
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    # Bob joins via the home view
    bob.get_by_label("List ID").fill(list_id_text)
    bob.get_by_role("button", name="Join list").click()
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open").click()
    add_item(bob, "Eggs")
    # Anna's view of Bob's item
    page.reload()
    open_list(page, title)
    eggs = item_li(page, to_buy(page), "Eggs")
    expect(eggs).to_be_visible()
    expect(eggs.get_by_role("button", name="Increase quantity")).to_have_count(0)
    expect(eggs.get_by_role("button", name="Decrease quantity")).to_have_count(0)
    expect(eggs.get_by_role("button", name="Delete")).to_have_count(0)
    ctx2.close()