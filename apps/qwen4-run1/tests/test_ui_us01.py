"""UI tests for US-01.6–US-01.7 (T011): sign-in, create, open, join, persistence."""

from playwright.sync_api import expect

from conftest import (
    sign_in,
    ui_create_list,
    ui_join_list,
    ui_open_list,
    ui_second_page,
)


def test_first_run_create_and_open(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")

    my = page.get_by_role("list", name="My lists")
    expect(my.get_by_role("listitem").filter(has_text="Week")).to_have_count(1)

    ui_open_list(page, "Week")
    # title as heading, list ID as plain text
    expect(page.get_by_role("heading", name="Week")).to_have_count(1)
    list_id = page.locator("#list-id").inner_text().strip()
    assert len(list_id) >= 8
    # a visible way back to "My lists"
    expect(page.get_by_role("button", name="Back to My lists")).to_have_count(1)


def test_still_signed_in_and_list_there_after_reload(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    page.reload()
    my = page.get_by_role("list", name="My lists")
    expect(my.get_by_role("listitem").filter(has_text="Week")).to_have_count(1)


def test_second_user_joins(page, browser, base_url):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")
    list_id = page.locator("#list-id").inner_text().strip()

    page2 = ui_second_page(browser, base_url)
    page2.goto("/")
    sign_in(page2, "Bob")
    ui_join_list(page2, list_id)
    my = page2.get_by_role("list", name="My lists")
    expect(my.get_by_role("listitem").filter(has_text="Week")).to_have_count(1)