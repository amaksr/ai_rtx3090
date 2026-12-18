import pytest
from playwright.sync_api import expect

from helpers import (add_item, button, eventually, field, finish_trip, item_named, open_as, row,
                     selected_text, set_bought, t, to_buy, trips)


@pytest.mark.ac("US-07.1")
def test_item_category(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    assert milk["category"] == "Other"
    cheese = add_item(family.bob, family.list_id, "Cheese", category="Dairy")
    assert cheese["category"] == "Dairy"
    r = family.bob.client.patch(f"/api/items/{cheese['id']}", json={"category": "Bakery"})
    assert r.status_code == 200
    assert r.json()["category"] == "Bakery"

    for bad in ("Fish", "dairy"):
        r = family.bob.client.post(f"/api/lists/{family.list_id}/items", json={"name": "Salt", "category": bad})
        assert r.status_code == 422, f"add {bad}: {r.status_code}"
        r = family.bob.client.patch(f"/api/items/{milk['id']}", json={"category": bad})
        assert r.status_code == 422, f"change {bad}: {r.status_code}"
    assert item_named(family.anna, family.list_id, "Milk")["category"] == "Other"
    assert item_named(family.anna, family.list_id, "Cheese")["category"] == "Bakery"


@pytest.mark.ac("US-07.2")
def test_trip_keeps_category(family):
    milk = add_item(family.bob, family.list_id, "Milk", category="Dairy")
    set_bought(family.anna, milk["id"])
    trip = finish_trip(family.anna, family.list_id)
    assert trip["items"][0]["category"] == "Dairy"
    assert trips(family.anna, family.list_id)[0]["items"][0]["category"] == "Dairy"

    r = family.bob.client.post(f"/api/trips/{trip['id']}/readd")
    assert r.status_code == 200, r.text
    assert item_named(family.bob, family.list_id, "Milk")["category"] == "Dairy"


@pytest.mark.ac("US-07.3")
def test_merge_keeps_category(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    r = family.bob.client.post(f"/api/lists/{family.list_id}/items",
                               json={"name": "Milk", "quantity": 2, "category": "Dairy"})
    assert r.status_code == 200, r.text
    assert r.json()["id"] == milk["id"]
    assert r.json()["quantity"] == 3
    assert r.json()["category"] == "Other"


@pytest.mark.ac("US-07.4")
def test_category_in_form(page, server, family):
    open_as(page, server, family.anna)
    field(page, "Item name").fill("Milk")
    field(page, "Category").select_option(label=t("Dairy"))
    button(page, "Add").click()
    expect(row(to_buy(page), "Milk")).to_contain_text(t("Dairy"))

    def saved():
        assert item_named(family.anna, family.list_id, "Milk")["category"] == "Dairy"
    eventually(saved)
    eventually(lambda: _assert_equal(selected_text(field(page, "Category")), t("Other")))


@pytest.mark.ac("US-07.5")
def test_show_category(page, server, family):
    add_item(family.anna, family.list_id, "Milk", category="Dairy")
    add_item(family.bob, family.list_id, "Bread", category="Bakery")
    open_as(page, server, family.anna)
    expect(row(to_buy(page), "Milk")).to_have_count(1)

    field(page, "Show category").select_option(label=t("Bakery"))
    expect(row(to_buy(page), "Milk")).to_have_count(0)
    expect(row(to_buy(page), "Bread")).to_have_count(1)

    field(page, "Show category").select_option(label=t("All categories"))
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Bread")).to_have_count(1)


def _assert_equal(actual, expected):
    assert actual == expected, f"{actual!r} != {expected!r}"
