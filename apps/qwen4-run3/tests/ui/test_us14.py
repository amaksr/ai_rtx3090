"""US-14.5–US-14.6 UI acceptance tests (T065)."""

from tests.ui.helpers_ui import (add_item, create_list, item_li, list_named, open_list,
                                 register, to_buy)
from playwright.sync_api import expect


def _setup(page):
    register(page, "Anna")
    title = "US14 list"
    create_list(page, title)
    open_list(page, title)


def test_unit_select_defaults_and_reset(page):
    _setup(page)
    select = page.get_by_label("Unit")
    assert select.locator("option").all_inner_texts() == ["pcs", "kg", "l", "pack"]
    expect(select).to_have_value("pcs")
    add_item(page, "Flour", quantity=2, unit="kg")
    expect(item_li(page, to_buy(page), "Flour (2 kg)")).to_be_visible()
    expect(select).to_have_value("pcs")  # back to "pcs" after "Add"


def test_unit_display_rules(page):
    _setup(page)
    add_item(page, "Milk")            # pcs, quantity 1
    add_item(page, "Milk", quantity=2)  # merges into the pcs line -> Milk (3)
    expect(item_li(page, to_buy(page), "Milk (3)")).to_be_visible()
    add_item(page, "Flour", quantity=1, unit="kg")
    expect(item_li(page, to_buy(page), "Flour (1 kg)")).to_be_visible()
    # "Increase quantity" on the kg item
    item_li(page, to_buy(page), "Flour (1 kg)").get_by_role(
        "button", name="Increase quantity").click()
    expect(item_li(page, to_buy(page), "Flour (2 kg)")).to_be_visible()


def test_often_bought_unit_labels_and_merge(page):
    _setup(page)
    # one trip with Flour in kg
    add_item(page, "Flour", quantity=2, unit="kg")
    item_li(page, to_buy(page), "Flour (2 kg)").get_by_role("checkbox").check()
    page.get_by_role("button", name="Finish shopping").click()
    entry = list_named(page, "Often bought").get_by_role(
        "listitem").filter(has_text="Flour, kg: 1 trip")
    expect(entry).to_be_visible()
    # US-14.6: a 1 kg item shows as "Flour (1 kg)"; "Increase quantity" -> "Flour (2 kg)"
    add_item(page, "Flour", quantity=1, unit="kg")
    expect(item_li(page, to_buy(page), "Flour (1 kg)")).to_be_visible()
    item_li(page, to_buy(page), "Flour (1 kg)").get_by_role(
        "button", name="Increase quantity").click()
    expect(item_li(page, to_buy(page), "Flour (2 kg)")).to_be_visible()
    # "Add to list" adds 1 in the entry's unit and merges into the same line -> 3 kg
    entry.get_by_role("button", name="Add to list").click()
    expect(item_li(page, to_buy(page), "Flour (3 kg)")).to_be_visible()