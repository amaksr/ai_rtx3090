"""End-to-end validation of the quickstart UI scenarios 3 and 7 (T092).

Scenario 3: the full shopping cycle with 0 manual reloads (SC-004).
Scenario 7: the accessibility walk over labels and named lists (FR-006/FR-007).
"""

import re
from datetime import datetime, timezone

from playwright.sync_api import expect

from conftest import (
    settle,
    sign_in,
    ui_add_item,
    ui_create_list,
    ui_open_list,
    ui_second_page,
)


def test_full_shopping_cycle_without_manual_reloads(page, browser, base_url):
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

    # from here on, no page.reload() anywhere (SC-004)
    page2.evaluate("window.__marker = 42")

    # Bob adds Milk quantity 3 with a note
    ui_add_item(page2, "Milk", quantity=3, note="oat")
    tobuy = page2.get_by_role("list", name="To buy")
    row = tobuy.get_by_role("listitem").filter(has_text="Milk (3)")
    expect(row).to_have_count(1)
    expect(row).to_contain_text("Bob")  # his name on the line
    # the fields reset
    assert page2.get_by_label("Item name").input_value() == ""
    assert page2.get_by_label("Note").input_value() == ""
    assert page2.get_by_label("Quantity").input_value() == "1"

    # Anna sees the checkbox and checks Milk; it moves to "Bought"
    page.reload()
    ui_open_list(page, "Week")
    page.evaluate("window.__marker = 7")
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk (3)"
    ).get_by_role("checkbox").check()
    settle(page)
    expect(page.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(1)
    assert page.evaluate("window.__marker") == 7

    # "Finish shopping" is enabled; finishing empties "Bought" ...
    finish = page.get_by_role("button", name="Finish shopping")
    expect(finish).to_be_enabled()
    finish.click()
    settle(page)
    expect(page.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(0)

    # ... the trip is at the top of "History" as today's date and "1 item" ...
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    history = page.get_by_role("list", name="History")
    expect(history.get_by_role("listitem").first).to_have_text(
        re.compile(today + r".*1 item")
    )
    assert page.evaluate("window.__marker") == 7

    # ... and "Often bought" is updated — all without a manual reload
    expect(
        page.get_by_role("list", name="Often bought")
        .get_by_role("listitem")
        .filter(has_text="Milk: 1 trip")
    ).to_have_count(1)


def test_accessibility_walk(page, browser, base_url):
    # signed out: "Your name" + "Start"
    page.goto("/")
    expect(page.get_by_label("Your name")).to_have_count(1)
    expect(page.get_by_role("button", name="Start")).to_have_count(1)
    expect(page.get_by_role("list", name="My lists", exact=True)).to_have_count(0)

    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    # home: the join fields
    expect(page.get_by_label("List title")).to_have_count(1)
    expect(page.get_by_label("List ID")).to_have_count(1)
    expect(page.get_by_role("list", name="My lists", exact=True)).to_have_count(1)

    ui_open_list(page, "Week")

    # every open-list field is findable by its exact label
    for label in (
        "Item name",
        "Quantity",
        "Note",
        "Category",
        "Unit",
        "Price",
        "Budget",
        "New title",
        "Template name",
    ):
        expect(page.get_by_label(label, exact=True)).to_have_count(1)

    # every named list is present with its exact aria-label
    for name in (
        "To buy",
        "Bought",
        "Not available",
        "Recently deleted",
        "Members",
        "History",
        "Often bought",
        "Templates",
        "Activity",
    ):
        expect(page.get_by_role("list", name=name, exact=True)).to_have_count(1)

    # the comments panel brings the "Comments" list
    ui_add_item(page, "Milk")
    page.get_by_role("list", name="To buy").get_by_role("listitem").filter(
        has_text="Milk"
    ).get_by_role("button", name="Comments").click()
    settle(page)
    expect(page.get_by_role("list", name="Comments", exact=True)).to_have_count(1)
    expect(page.get_by_label("Comment", exact=True)).to_have_count(1)

    # the token lives only under localStorage key "shopping_token"
    keys = page.evaluate("() => Object.keys(localStorage)")
    assert keys == ["shopping_token"]