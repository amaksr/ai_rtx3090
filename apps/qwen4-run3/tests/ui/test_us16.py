"""US-16.5 UI acceptance test (T073)."""

from tests.ui.helpers_ui import (add_item, create_list, item_li, open_list, register,
                                 to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US16 list"
    create_list(page, title)
    open_list(page, title)
    add_item(page, "Milk")


def test_comments_panel(page):
    _setup(page)
    # every "To buy" item has a "Comments" button
    milk = item_li(page, to_buy(page), "Milk")
    milk.get_by_role("button", name="Comments").click()
    comments = page.get_by_role("list", name="Comments")
    expect(comments).to_be_visible()
    expect(page.get_by_label("Comment", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Send")).to_be_visible()
    # send a comment
    page.get_by_label("Comment", exact=True).fill("which one?")
    page.get_by_role("button", name="Send").click()
    expect(comments.get_by_role("listitem").filter(has_text="which one?")).to_be_visible()
    expect(page.get_by_label("Comment", exact=True)).to_have_value("")
    # the line shows the comment count
    expect(item_li(page, to_buy(page), "Milk")).to_contain_text("1 comment")
    # a second comment -> "2 comments"
    page.get_by_label("Comment", exact=True).fill("the cold one")
    page.get_by_role("button", name="Send").click()
    expect(item_li(page, to_buy(page), "Milk")).to_contain_text("2 comments")
    # only one item's comments open at a time: adding a second item and opening
    # its thread replaces the first
    add_item(page, "Bread")
    item_li(page, to_buy(page), "Bread").get_by_role("button", name="Comments").click()
    comments = page.get_by_role("list", name="Comments")
    expect(comments.get_by_role("listitem").filter(has_text="which one?")).to_have_count(0)


def test_archived_comments_readonly(page):
    _setup(page)
    page.get_by_role("button", name="Archive list").click()
    milk = item_li(page, to_buy(page), "Milk")
    # the button stays
    expect(milk.get_by_role("button", name="Comments")).to_be_visible()
    milk.get_by_role("button", name="Comments").click()
    expect(page.get_by_role("list", name="Comments")).to_be_visible()
    # but there is no field and no Send
    expect(page.get_by_label("Comment", exact=True)).to_have_count(0)
    expect(page.get_by_role("button", name="Send")).to_have_count(0)