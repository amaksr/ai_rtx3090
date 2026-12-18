import pytest
from playwright.sync_api import expect

from helpers import (add_item, button, eventually, field, finish_trip, get_list, item_named, open_as,
                     page_text, reload_list, row, set_bought, t, to_buy)


def summary(user, list_id):
    r = user.client.get(f"/api/lists/{list_id}/summary")
    assert r.status_code == 200, r.text
    return r.json()


def priced_list(family):
    """Milk ×2 at 125 not bought, Bread ×1 at 200 bought, Eggs without a price."""
    add_item(family.bob, family.list_id, "Milk", quantity=2, price=125)
    bread = add_item(family.bob, family.list_id, "Bread", price=200)
    set_bought(family.anna, bread["id"])
    add_item(family.bob, family.list_id, "Eggs")


@pytest.mark.ac("US-08.1")
def test_item_price(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    assert milk["price"] is None
    bread = add_item(family.bob, family.list_id, "Bread", price=125)
    assert bread["price"] == 125

    url = f"/api/items/{bread['id']}"
    r = family.bob.client.patch(url, json={"price": 300})
    assert r.status_code == 200
    assert r.json()["price"] == 300
    r = family.bob.client.patch(url, json={"price": None})
    assert r.status_code == 200
    assert r.json()["price"] is None

    for bad in (-1, 100001, 1.5, "abc"):
        r = family.bob.client.post(f"/api/lists/{family.list_id}/items", json={"name": "Salt", "price": bad})
        assert r.status_code == 422, f"{bad!r}: {r.status_code}"
    assert item_named(family.anna, family.list_id, "Bread")["price"] is None


@pytest.mark.ac("US-08.2")
def test_summary(family):
    priced_list(family)
    expected = {"to_buy": 250, "bought": 200, "unpriced": 1, "budget": None, "over_budget": False}
    for user in (family.anna, family.bob):
        got = summary(user, family.list_id)
        assert {key: got.get(key) for key in expected} == expected, user.name


@pytest.mark.ac("US-08.3")
def test_budget(family):
    priced_list(family)
    assert get_list(family.anna, family.list_id)["budget"] is None

    url = f"/api/lists/{family.list_id}"
    r = family.anna.client.patch(url, json={"budget": 400})
    assert r.status_code == 200, r.text
    assert r.json()["budget"] == 400
    assert get_list(family.bob, family.list_id)["budget"] == 400
    got = summary(family.anna, family.list_id)
    assert got["budget"] == 400
    assert got["over_budget"] is True

    r = family.anna.client.patch(url, json={"budget": None})
    assert r.status_code == 200
    assert r.json()["budget"] is None
    assert summary(family.anna, family.list_id)["over_budget"] is False

    assert family.bob.client.patch(url, json={"budget": 1000}).status_code == 403
    assert family.anna.client.patch(url, json={"budget": 0}).status_code == 422
    assert get_list(family.anna, family.list_id)["budget"] is None


@pytest.mark.ac("US-08.4")
def test_trip_total(family):
    for name, quantity, price in (("Milk", 2, 125), ("Eggs", 1, None), ("Bread", 1, 200)):
        item = add_item(family.bob, family.list_id, name, quantity=quantity, price=price)
        set_bought(family.anna, item["id"])
    trip = finish_trip(family.anna, family.list_id)
    assert {i["name"]: i["price"] for i in trip["items"]} == {"Milk": 125, "Eggs": None, "Bread": 200}
    assert trip["total"] == 450


@pytest.mark.ac("US-08.5")
def test_price_in_form(page, server, family):
    open_as(page, server, family.anna)
    field(page, "Item name").fill("Milk")
    field(page, "Quantity").fill("2")
    field(page, "Price").fill("1.25")
    button(page, "Add").click()
    expect(row(to_buy(page), "Milk")).to_contain_text("@ 1.25")
    expect(page_text(page)).to_contain_text(f"{t('Total:')} 2.50")

    def saved():
        assert item_named(family.anna, family.list_id, "Milk")["price"] == 125
    eventually(saved)


@pytest.mark.ac("US-08.6")
def test_budget_in_ui(page, server, browser, family):
    add_item(family.anna, family.list_id, "Milk", quantity=2, price=125)
    open_as(page, server, family.anna)
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(page_text(page)).not_to_contain_text(t("Over budget"))

    field(page, "Budget").fill("2.00")
    button(page, "Save budget").click()
    expect(page_text(page)).to_contain_text(t("Over budget"))

    def saved():
        assert get_list(family.anna, family.list_id)["budget"] == 200
    eventually(saved)
    reload_list(page)
    expect(page_text(page)).to_contain_text(t("Over budget"))

    context = browser.new_context()
    try:
        bob_page = context.new_page()
        open_as(bob_page, server, family.bob)
        expect(row(to_buy(bob_page), "Milk")).to_have_count(1)
        expect(field(bob_page, "Budget")).to_have_count(0)
    finally:
        context.close()
