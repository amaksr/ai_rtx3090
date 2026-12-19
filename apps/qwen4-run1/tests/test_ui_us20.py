"""UI test for US-20.7 (T088): the "Activity" list."""

from playwright.sync_api import expect

from conftest import (
    settle,
    sign_in,
    ui_add_item,
    ui_create_list,
    ui_open_list,
    ui_second_page,
)


def test_activity_updates_without_reload(page, browser, base_url):
    # Anna creates and opens the list; Bob joins and opens it too
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")
    list_id = page.locator("#list-id").inner_text().strip()

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role(
        "button", name="Open"
    ).click()
    settle(page2)

    activity = page2.get_by_role("list", name="Activity")
    # Bob's join is already in the log
    expect(activity.get_by_role("listitem").first).to_have_text("Bob: joined")

    # Bob adds Milk in the form: the first line is "Bob: added Milk"
    page2.evaluate("window.__marker = 42")
    ui_add_item(page2, "Milk")
    expect(activity.get_by_role("listitem").first).to_have_text("Bob: added Milk")
    assert page2.evaluate("window.__marker") == 42

    # after "Delete" it is "Bob: deleted Milk" — again without a reload
    page2.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    ).get_by_role("button", name="Delete").click()
    settle(page2)
    expect(activity.get_by_role("listitem").first).to_have_text("Bob: deleted Milk")
    assert page2.evaluate("window.__marker") == 42

    # the list also updates after actions from other stories: Anna (the
    # shopper) buys the Bread Bob added
    ui_add_item(page2, "Bread")
    page.reload()
    ui_open_list(page, "Week")
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Bread"
    ).get_by_role("checkbox").check()
    settle(page)
    activity = page.get_by_role("list", name="Activity")
    expect(activity.get_by_role("listitem").first).to_have_text("Anna: bought Bread")