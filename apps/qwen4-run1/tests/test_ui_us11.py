"""UI tests for US-11.4–US-11.6 (T052): the "Often bought" list."""

from playwright.sync_api import expect

from conftest import sign_in, ui_add_item, ui_create_list, ui_open_list


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def _buy_all(page, names):
    tobuy = page.get_by_role("list", name="To buy")
    for name in names:
        tobuy.get_by_role("listitem").filter(has_text=name).get_by_role(
            "checkbox"
        ).check()


def test_often_bought_and_add_to_list(page):
    _open_week(page)
    # two trips with Milk, one with Bread
    for trip_items in (("Milk",), ("Bread",), ("Milk",)):
        for name in trip_items:
            ui_add_item(page, name)
        _buy_all(page, trip_items)
        page.evaluate("window.__marker = 42")
        page.get_by_role("button", name="Finish shopping").click()

    frequent = page.get_by_role("list", name="Often bought")
    expect(frequent.get_by_role("listitem").filter(has_text="Milk: 2 trips")).to_have_count(1)
    expect(frequent.get_by_role("listitem").filter(has_text="Bread: 1 trip")).to_have_count(1)
    # Milk first
    first = frequent.get_by_role("listitem").first
    expect(first.filter(has_text="Milk: 2 trips")).to_have_count(1)

    # "Add to list" adds Milk to "To buy"; a second click shows one merged Milk (2)
    frequent.get_by_role("listitem").filter(has_text="Milk").get_by_role(
        "button", name="Add to list"
    ).click()
    expect(
        page.get_by_role("list", name="To buy").get_by_role("listitem")
    ).to_have_count(1)
    frequent.get_by_role("listitem").filter(has_text="Milk").get_by_role(
        "button", name="Add to list"
    ).click()
    tobuy = page.get_by_role("list", name="To buy")
    expect(tobuy.get_by_role("listitem")).to_have_count(1)
    expect(tobuy.get_by_role("listitem").filter(has_text="Milk (2)")).to_have_count(1)
    assert page.evaluate("window.__marker") == 42


def test_often_bought_updates_after_finish(page):
    _open_week(page)
    ui_add_item(page, "Eggs")
    expect(page.get_by_role("list", name="Often bought").get_by_role("listitem")).to_have_count(0)

    _buy_all(page, ("Eggs",))
    page.evaluate("window.__marker = 42")
    page.get_by_role("button", name="Finish shopping").click()

    frequent = page.get_by_role("list", name="Often bought")
    expect(frequent.get_by_role("listitem").filter(has_text="Eggs: 1 trip")).to_have_count(1)
    assert page.evaluate("window.__marker") == 42