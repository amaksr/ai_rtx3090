"""US-01.6–US-01.7 UI acceptance tests (T013)."""

from tests.ui.helpers_ui import create_list, join_list, list_id_of, open_list, register
from playwright.sync_api import expect


def test_register_create_open_and_reload(page):
    name = "Anna"
    register(page, name)
    # the token is saved under shopping_token
    assert page.evaluate("localStorage.getItem('shopping_token')")
    title = "Weekend groceries"
    create_list(page, title)
    # it appears in "My lists" with its title and an "Open" button
    my_lists = page.get_by_role("list", name="My lists")
    expect(my_lists.get_by_role("listitem").filter(has_text=title)).to_be_visible()
    # "Open" shows the title as heading and the ID as text
    list_id = list_id_of(page, title)
    assert len(list_id) >= 8
    expect(page.get_by_role("heading", name=title)).to_be_visible()
    # a reload stays signed in and the list is still there
    page.reload()
    expect(page.get_by_role("heading", name=name)).to_be_visible()
    expect(page.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title)).to_be_visible()


def test_join_list(page, browser):
    anna_title = "Shared list"
    register(page, "Anna")
    create_list(page, anna_title)
    list_id = list_id_of(page, anna_title)
    # a second browser profile joins with the ID
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    join_list(bob, list_id)
    expect(bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=anna_title)).to_be_visible()
    ctx2.close()