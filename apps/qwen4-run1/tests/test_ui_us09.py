"""UI tests for US-09.5–US-09.7 (T044): member management and renaming."""

from playwright.sync_api import expect

from conftest import (
    sign_in,
    ui_create_list,
    ui_open_list,
    ui_second_page,
)


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_shopper_removes_member(page, browser, base_url):
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()

    # Anna re-opens the list; "Members" shows Anna and Bob
    page.reload()
    ui_open_list(page, "Week")
    members = page.get_by_role("list", name="Members")
    expect(members.get_by_role("listitem").filter(has_text="Anna")).to_have_count(1)
    expect(members.get_by_role("listitem").filter(has_text="Bob")).to_have_count(1)

    page.evaluate("window.__marker = 42")
    members.get_by_role("listitem").filter(has_text="Bob").get_by_role(
        "button", name="Remove"
    ).click()
    expect(members.get_by_role("listitem").filter(has_text="Bob")).to_have_count(0)
    assert page.evaluate("window.__marker") == 42


def test_member_leaves(page, browser, base_url):
    _open_week(page)
    list_id = page.locator("#list-id").inner_text().strip()

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    page2.get_by_label("List ID").fill(list_id)
    page2.get_by_role("button", name="Join list").click()
    page2.get_by_role("listitem").filter(has_text="Week").get_by_role("button", name="Open").click()

    page2.get_by_role("button", name="Leave list").click()

    # the list is gone from Bob's "My lists", also after a reload
    my = page2.get_by_role("list", name="My lists")
    expect(my.get_by_role("listitem").filter(has_text="Week")).to_have_count(0)
    page2.reload()
    expect(
        page2.get_by_role("list", name="My lists")
        .get_by_role("listitem")
        .filter(has_text="Week")
    ).to_have_count(0)


def test_shopper_renames(page):
    _open_week(page)
    page.get_by_label("New title").fill("Weekend")
    page.get_by_role("button", name="Rename").click()

    # the heading shows the new title
    expect(page.get_by_role("heading", name="Weekend")).to_have_count(1)
    # and so does "My lists" after going back
    page.get_by_role("button", name="Back to My lists").click()
    expect(
        page.get_by_role("list", name="My lists")
        .get_by_role("listitem")
        .filter(has_text="Weekend")
    ).to_have_count(1)