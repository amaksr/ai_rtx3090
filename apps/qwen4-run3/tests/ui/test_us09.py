"""US-09.5–US-09.7 UI acceptance tests (T045)."""

from tests.ui.helpers_ui import (add_item, create_list, go_home, item_li, open_list,
                                 register, to_buy)
from playwright.sync_api import expect


def _setup(page, title="US09 list"):
    register(page, "Anna")
    create_list(page, title)
    open_list(page, title)


def _bob_joins(page, browser, title):
    list_id_text = page.locator(".list-id").inner_text()
    ctx2 = browser.new_context()
    bob = ctx2.new_page()
    register(bob, "Bob")
    bob.get_by_label("List ID").fill(list_id_text)
    bob.get_by_role("button", name="Join list").click()
    bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title).get_by_role("button", name="Open").click()
    return ctx2, bob


def test_members_list_and_remove(page, browser):
    title = "US09 shared"
    _setup(page, title)
    ctx2, bob = _bob_joins(page, browser, title)
    # Anna refreshes to see the new member
    page.reload()
    open_list(page, title)
    # "Members" shows both names
    members = page.get_by_role("list", name="Members")
    expect(members.get_by_role("listitem").filter(has_text="Anna")).to_be_visible()
    expect(members.get_by_role("listitem").filter(has_text="Bob")).to_be_visible()
    # the shopper has "Remove" next to Bob but not next to herself
    bob_li = members.get_by_role("listitem").filter(has_text="Bob")
    anna_li = members.get_by_role("listitem").filter(has_text="Anna")
    expect(bob_li.get_by_role("button", name="Remove")).to_be_visible()
    expect(anna_li.get_by_role("button", name="Remove")).to_have_count(0)
    # clicking "Remove" next to Bob makes him disappear from "Members"
    bob_li.get_by_role("button", name="Remove").click()
    expect(members.get_by_role("listitem").filter(has_text="Bob")).to_have_count(0)
    ctx2.close()


def test_leave_list(page, browser):
    title = "US09 leave"
    _setup(page, title)
    ctx2, bob = _bob_joins(page, browser, title)
    # Bob (member) sees "Leave list"; the shopper does not
    expect(page.get_by_role("button", name="Leave list")).to_have_count(0)
    expect(bob.get_by_role("button", name="Leave list")).to_be_visible()
    bob.get_by_role("button", name="Leave list").click()
    # the list closes and is gone from Bob's "My lists", also after a reload
    expect(bob.get_by_role("heading", name="Bob")).to_be_visible()
    expect(bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title)).to_have_count(0)
    bob.reload()
    expect(bob.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text=title)).to_have_count(0)
    ctx2.close()


def test_rename(page, browser):
    title = "US09 rename"
    _setup(page, title)
    ctx2, _bob = _bob_joins(page, browser, title)
    ctx2.close()
    page.get_by_label("New title").fill("Weekend")
    page.get_by_role("button", name="Rename").click()
    # the heading shows the new title
    expect(page.get_by_role("heading", name="Weekend")).to_be_visible()
    # and so does "My lists"
    go_home(page)
    expect(page.get_by_role("list", name="My lists").get_by_role(
        "listitem").filter(has_text="Weekend")).to_be_visible()