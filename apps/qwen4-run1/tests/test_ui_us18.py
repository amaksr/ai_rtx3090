"""UI tests for US-18.5–US-18.6 (T080): templates in the page."""

from playwright.sync_api import expect

from conftest import settle, sign_in, ui_add_item, ui_create_list, ui_open_list


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_save_use_delete_template(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    ui_add_item(page, "Bread")

    page.get_by_label("Template name").fill("Weekly")
    page.get_by_role("button", name="Save as template").click()
    settle(page)

    templates = page.get_by_role("list", name="Templates")
    expect(templates.get_by_role("listitem").filter(has_text="Weekly: 2 items")).to_have_count(1)

    # empty "To buy" so "Use" creates fresh lines
    tobuy = page.get_by_role("list", name="To buy")
    for name in ("Milk", "Bread"):
        tobuy.get_by_role("listitem").filter(has_text=name).get_by_role(
            "button", name="Delete"
        ).click()
        settle(page)

    page.evaluate("window.__marker = 42")
    templates.get_by_role("listitem").filter(has_text="Weekly").get_by_role(
        "button", name="Use"
    ).click()
    settle(page)

    # the template's items are back in "To buy", without a reload
    tobuy = page.get_by_role("list", name="To buy")
    expect(tobuy.get_by_role("listitem").filter(has_text="Milk")).to_have_count(1)
    expect(tobuy.get_by_role("listitem").filter(has_text="Bread")).to_have_count(1)
    assert page.evaluate("window.__marker") == 42

    # "Delete template" removes it
    templates.get_by_role("listitem").filter(has_text="Weekly").get_by_role(
        "button", name="Delete template"
    ).click()
    settle(page)
    expect(templates.get_by_role("listitem")).to_have_count(0)


def test_archived_list_has_no_use_buttons(page):
    _open_week(page)
    ui_add_item(page, "Milk")
    page.get_by_label("Template name").fill("Weekly")
    page.get_by_role("button", name="Save as template").click()
    settle(page)

    page.get_by_role("button", name="Archive list").click()
    page.get_by_role("button", name="Back to My lists").click()
    ui_open_list(page, "Week")

    templates = page.get_by_role("list", name="Templates")
    expect(templates.get_by_role("listitem").filter(has_text="Weekly: 1 item")).to_have_count(1)
    # no "Use" buttons when archived (FR-121)
    expect(templates.get_by_role("button", name="Use", exact=True)).to_have_count(0)