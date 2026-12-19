"""US-20.7 UI acceptance test (T089)."""

from tests.ui.helpers_ui import add_item, create_list, item_li, open_list, register, to_buy
from playwright.sync_api import expect


def test_activity_texts(page):
    register(page, "Anna")
    title = "US20 list"
    create_list(page, title)
    open_list(page, title)
    add_item(page, "Milk")
    activity = page.get_by_role("list", name="Activity")
    # the first line is "Anna: added Milk"
    expect(activity.get_by_role("listitem").first).to_have_text("Anna: added Milk")
    url_before = page.url
    # after "Delete" the first line becomes "Anna: deleted Milk" without a reload
    item_li(page, to_buy(page), "Milk").get_by_role("button", name="Delete").click()
    expect(activity.get_by_role("listitem").first).to_have_text("Anna: deleted Milk")
    assert page.url == url_before