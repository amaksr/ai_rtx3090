"""UI tests for US-16.5 (T072): the comments panel."""

from playwright.sync_api import expect

from conftest import (
    settle,
    sign_in,
    ui_add_item,
    ui_create_list,
    ui_open_list,
    ui_second_page,
)


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def _bob_joins(page, browser, base_url):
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
    return page2


def test_comments_panel(page, browser, base_url):
    _open_week(page)
    ui_add_item(page, "Milk")
    page2 = _bob_joins(page, browser, base_url)

    # Bob opens Milk's comments and sends one
    milk_row = page2.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    )
    milk_row.get_by_role("button", name="Comments").click()
    settle(page2)
    panel = page2.get_by_role("list", name="Comments", exact=True)
    expect(panel).to_have_count(1)
    page2.get_by_label("Comment", exact=True).fill("which brand?")
    page2.get_by_role("button", name="Send").click()
    settle(page2)
    expect(panel.get_by_role("listitem").filter(has_text="which brand?")).to_have_count(1)
    expect(panel.get_by_role("listitem").filter(has_text="Bob")).to_have_count(1)

    # Anna re-opens the list and answers
    page.reload()
    ui_open_list(page, "Week")
    milk_row = page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    )
    milk_row.get_by_role("button", name="Comments").click()
    settle(page)
    panel = page.get_by_role("list", name="Comments", exact=True)
    expect(panel.get_by_role("listitem").filter(has_text="which brand?")).to_have_count(1)

    page.evaluate("window.__marker = 42")
    page.get_by_label("Comment", exact=True).fill("oat")
    page.get_by_role("button", name="Send").click()
    settle(page)

    # both comments are in the list, "Comment" is empty, and the line shows
    # "2 comments" — all without a reload
    expect(panel.get_by_role("listitem")).to_have_count(2)
    expect(panel.get_by_role("listitem").filter(has_text="oat")).to_have_count(1)
    expect(page.get_by_label("Comment", exact=True)).to_have_value("")
    expect(
        page.get_by_role("list", name="To buy")
        .get_by_role("listitem")
        .filter(has_text="Milk")
        .filter(has_text="2 comments")
    ).to_have_count(1)
    assert page.evaluate("window.__marker") == 42

    # only one item's comments are open at a time
    ui_add_item(page, "Bread")
    tobuy = page.get_by_role("list", name="To buy")
    tobuy.get_by_role("listitem").filter(has_text="Bread").get_by_role(
        "button", name="Comments"
    ).click()
    settle(page)
    expect(page.get_by_role("list", name="Comments", exact=True)).to_have_count(1)
    expect(
        page.get_by_role("list", name="Comments", exact=True)
        .get_by_role("listitem")
        .filter(has_text="oat")
    ).to_have_count(0)


def test_archived_comments_are_read_only(page, browser, base_url):
    _open_week(page)
    ui_add_item(page, "Milk")
    page2 = _bob_joins(page, browser, base_url)

    # Bob comments before archiving
    page2.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    ).get_by_role("button", name="Comments").click()
    settle(page2)
    page2.get_by_label("Comment", exact=True).fill("which brand?")
    page2.get_by_role("button", name="Send").click()
    settle(page2)

    # Anna archives the list and re-opens it
    page.reload()
    ui_open_list(page, "Week")
    page.get_by_role("button", name="Archive list").click()
    page.get_by_role("button", name="Back to My lists").click()
    ui_open_list(page, "Week")

    # the "Comments" button stays; the panel shows the comment but has no
    # "Comment" field and no "Send" (FR-106)
    milk_row = page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    )
    milk_row.get_by_role("button", name="Comments").click()
    settle(page)
    panel = page.get_by_role("list", name="Comments", exact=True)
    expect(panel.get_by_role("listitem").filter(has_text="which brand?")).to_have_count(1)
    expect(page.get_by_label("Comment", exact=True)).to_have_count(0)
    expect(page.get_by_role("button", name="Send")).to_have_count(0)