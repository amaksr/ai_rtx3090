"""US-19.4–US-19.5 UI acceptance tests (T085)."""

from tests.ui.helpers_ui import add_item, create_list, item_li, open_list, register, to_buy
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US19 list"
    create_list(page, title)
    open_list(page, title)


def test_urgent_order_and_toggle(page):
    _setup(page)
    add_item(page, "Milk")
    add_item(page, "Bread")
    add_item(page, "Eggs")
    # mark Eggs urgent: order becomes Eggs, Milk, Bread and Eggs shows "Urgent"
    item_li(page, to_buy(page), "Eggs").get_by_role(
        "button", name="Mark as urgent").click()
    items = to_buy(page).get_by_role("listitem")
    expect(items.nth(0)).to_contain_text("Eggs")
    expect(items.nth(1)).to_contain_text("Milk")
    expect(items.nth(2)).to_contain_text("Bread")
    expect(items.nth(0)).to_contain_text("Urgent")
    # "Not urgent" brings back the order Milk, Bread, Eggs
    items.nth(0).get_by_role("button", name="Not urgent").click()
    items = to_buy(page).get_by_role("listitem")
    expect(items.nth(0)).to_contain_text("Milk")
    expect(items.nth(1)).to_contain_text("Bread")
    expect(items.nth(2)).to_contain_text("Eggs")


def test_urgent_under_category_filter(page):
    _setup(page)
    add_item(page, "Milk", category="Dairy")
    add_item(page, "Bread", category="Bakery")
    page.get_by_label("Show category").select_option("Dairy")
    add_item(page, "Butter", category="Dairy")
    item_li(page, to_buy(page), "Butter").get_by_role(
        "button", name="Mark as urgent").click()
    # urgent first under the filter, others keep creation order
    items = to_buy(page).get_by_role("listitem")
    expect(items.nth(0)).to_contain_text("Butter")
    expect(items.nth(1)).to_contain_text("Milk")


def test_other_people_urgent_item_no_buttons(page, browser):
    register(page, "Anna")
    title = "US19 shared"
    create_list(page, title)
    open_list(page, title)
    list_id_text = page.locator(".list-id").inner_text()
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    bob.get_by_label("List ID").fill(list_id_text)
    bob.get_by_role("button", name="Join list").click()
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open").click()
    add_item(bob, "Milk")
    item_li(bob, to_buy(bob), "Milk").get_by_role("button", name="Mark as urgent").click()
    # Anna sees Bob's urgent item first with "Urgent" but neither button
    page.reload()
    page.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open").click()
    milk = item_li(page, to_buy(page), "Milk")
    expect(milk).to_contain_text("Urgent")
    expect(milk.get_by_role("button", name="Mark as urgent")).to_have_count(0)
    expect(milk.get_by_role("button", name="Not urgent")).to_have_count(0)
    ctx2.close()