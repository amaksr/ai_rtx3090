"""UI tests for US-07.4–US-07.5 (T036): category in the form, rows and filter."""

from playwright.sync_api import expect

from conftest import sign_in, ui_add_item, ui_create_list, ui_open_list


def _open_week(page):
    page.goto("/")
    sign_in(page, "Anna")
    ui_create_list(page, "Week")
    ui_open_list(page, "Week")


def test_add_with_category_and_filter_reset(page):
    _open_week(page)
    ui_add_item(page, "Milk", category="Dairy")
    tobuy = page.get_by_role("list", name="To buy")
    row = tobuy.get_by_role("listitem").filter(has_text="Milk")
    expect(row.filter(has_text="Dairy")).to_have_count(1)
    # "Category" goes back to "Other" after "Add"
    expect(page.get_by_label("Category", exact=True)).to_have_value("Other")


def test_show_category_filters_only_to_buy(page):
    _open_week(page)
    ui_add_item(page, "Milk", category="Dairy")
    ui_add_item(page, "Bread", category="Bakery")

    page.get_by_label("Show category").select_option("Bakery")
    tobuy = page.get_by_role("list", name="To buy")
    expect(tobuy.get_by_role("listitem")).to_have_count(1)
    expect(tobuy.get_by_role("listitem").filter(has_text="Bread")).to_have_count(1)

    # "All categories" shows both again
    page.get_by_label("Show category").select_option("All categories")
    expect(tobuy.get_by_role("listitem")).to_have_count(2)


def test_bought_always_shows_all_categories(page):
    _open_week(page)
    ui_add_item(page, "Milk", category="Dairy")
    ui_add_item(page, "Bread", category="Bakery")
    tobuy = page.get_by_role("list", name="To buy")
    for name in ("Milk", "Bread"):
        tobuy.get_by_role("listitem").filter(has_text=name).get_by_role(
            "checkbox"
        ).check()

    # filter "To buy" to Dairy — "Bought" still shows both bought items
    page.get_by_label("Show category").select_option("Dairy")
    expect(page.get_by_role("list", name="To buy").get_by_role("listitem")).to_have_count(0)
    expect(page.get_by_role("list", name="Bought", exact=True).get_by_role("listitem")).to_have_count(2)