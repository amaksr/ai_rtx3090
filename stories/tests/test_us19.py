import pytest
from playwright.sync_api import expect

from helpers import (add_item, button, delete_item, finish_trip, item_named, open_as, readd, restore,
                     row, set_bought, set_unavailable, summary, t, to_buy)


def expect_order(page, *names):
    lines = to_buy(page).get_by_role("listitem")
    expect(lines).to_have_count(len(names))
    for n, name in enumerate(names):
        expect(lines.nth(n)).to_contain_text(name)


@pytest.mark.ac("US-19.1")
def test_urgent(family):
    assert add_item(family.bob, family.list_id, "Milk")["urgent"] is False
    bread = add_item(family.bob, family.list_id, "Bread", urgent=True)
    assert bread["urgent"] is True
    url = f"/api/items/{bread['id']}"
    r = family.bob.client.patch(url, json={"urgent": False})
    assert r.status_code == 200, r.text
    assert r.json()["urgent"] is False
    for wrong in ("maybe", None):
        assert family.bob.client.patch(url, json={"urgent": wrong}).status_code == 422
        r = family.bob.client.post(f"/api/lists/{family.list_id}/items", json={"name": "Salt", "urgent": wrong})
        assert r.status_code == 422
    assert family.anna.client.patch(url, json={"urgent": True}).status_code == 403
    assert item_named(family.bob, family.list_id, "Bread")["urgent"] is False


@pytest.mark.ac("US-19.2")
def test_urgent_merge(family):
    add_item(family.bob, family.list_id, "Milk")
    for urgent in (True, False):
        r = family.bob.client.post(f"/api/lists/{family.list_id}/items",
                                   json={"name": "Milk", "urgent": urgent})
        assert r.status_code == 200, r.text
        assert r.json()["urgent"] is True

    bread = add_item(family.bob, family.list_id, "Bread", urgent=True)
    delete_item(family.bob, bread["id"])
    other = add_item(family.bob, family.list_id, "Bread")
    assert other["urgent"] is False
    merged = restore(family.bob, bread["id"])
    assert (merged["id"], merged["urgent"]) == (other["id"], True)


@pytest.mark.ac("US-19.3")
def test_urgent_in_summary_and_trip(family):
    add_item(family.bob, family.list_id, "Milk", urgent=True)
    add_item(family.bob, family.list_id, "Salt")
    bread = add_item(family.bob, family.list_id, "Bread", urgent=True)
    eggs = add_item(family.bob, family.list_id, "Eggs", urgent=True)
    set_bought(family.anna, bread["id"])
    set_unavailable(family.anna, eggs["id"])
    assert summary(family.bob, family.list_id)["urgent"] == 1

    trip = finish_trip(family.anna, family.list_id)
    readd(family.bob, trip["id"])
    assert item_named(family.bob, family.list_id, "Bread")["urgent"] is False


@pytest.mark.ac("US-19.4")
def test_urgent_in_ui(page, server, family):
    for name in ("Milk", "Bread", "Eggs"):
        add_item(family.anna, family.list_id, name)
    open_as(page, server, family.anna)
    expect_order(page, "Milk", "Bread", "Eggs")
    button(row(to_buy(page), "Eggs"), "Mark as urgent").click()
    expect_order(page, "Eggs", "Milk", "Bread")
    expect(row(to_buy(page), "Eggs")).to_contain_text(t("Urgent"))
    button(row(to_buy(page), "Eggs"), "Not urgent").click()
    expect_order(page, "Milk", "Bread", "Eggs")


@pytest.mark.ac("US-19.5")
def test_urgent_of_others_in_ui(page, server, family):
    add_item(family.anna, family.list_id, "Milk")
    add_item(family.bob, family.list_id, "Bread", urgent=True)
    open_as(page, server, family.anna)
    expect_order(page, "Bread", "Milk")
    bread = row(to_buy(page), "Bread")
    expect(bread).to_contain_text(t("Urgent"))
    expect(button(bread, "Mark as urgent")).to_have_count(0)
    expect(button(bread, "Not urgent")).to_have_count(0)
