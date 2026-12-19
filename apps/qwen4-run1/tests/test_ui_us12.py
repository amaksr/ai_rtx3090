"""UI tests for US-12.4–US-12.5 (T056): archiving in the page."""

from playwright.sync_api import expect

from conftest import sign_in, ui_add_item, ui_create_list, ui_open_list


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_archive_moves_between_lists(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    page.evaluate("window.__marker = 42")

    page.get_by_role("button", name="Archive list").click()
    page.get_by_role("button", name="Back to My lists").click()

    # the list leaves "My lists" and appears in "Archived lists" without a reload
    expect(page.get_by_role("list", name="My lists").get_by_role("listitem")).to_have_count(0)
    expect(
        page.get_by_role("list", name="Archived lists")
        .get_by_role("listitem")
        .filter(has_text="Week")
    ).to_have_count(1)
    assert page.evaluate("window.__marker") == 42

    # "Restore list" moves it back
    ui_open_list(page, "Week")
    page.get_by_role("button", name="Restore list").click()
    page.get_by_role("button", name="Back to My lists").click()
    expect(
        page.get_by_role("list", name="My lists")
        .get_by_role("listitem")
        .filter(has_text="Week")
    ).to_have_count(1)
    expect(page.get_by_role("list", name="Archived lists").get_by_role("listitem")).to_have_count(0)


def test_archived_open_view_is_read_only(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    page.get_by_role("button", name="Archive list").click()
    page.get_by_role("button", name="Back to My lists").click()
    # reopen the archived list from "Archived lists"
    ui_open_list(page, "Week")

    # the notice and no add form
    expect(page.get_by_text("This list is archived.")).to_have_count(1)
    expect(page.get_by_label("Item name")).to_have_count(0)

    # no checkboxes, no buttons on items
    expect(page.get_by_role("checkbox")).to_have_count(0)
    expect(page.get_by_role("button", name="Increase quantity")).to_have_count(0)
    expect(page.get_by_role("button", name="Delete")).to_have_count(0)

    # no "Finish shopping", no "Add all again", no "Add to list"
    expect(page.get_by_role("button", name="Finish shopping")).to_have_count(0)
    expect(page.get_by_role("button", name="Add all again")).to_have_count(0)
    expect(page.get_by_role("button", name="Add to list")).to_have_count(0)
    # (the archived "Comments" panel behaviour is verified in test_ui_us16.py,
    #  per T072/FR-106)