import pytest
from playwright.sync_api import expect

from helpers import (add_comment, add_item, button, delete_item, deleted_items, items, open_as,
                     recently_deleted, restore, row, summary, to_buy, update_list)


@pytest.mark.ac("US-17.1")
def test_deleted(family):
    milk = add_item(family.bob, family.list_id, "Milk", price=125)
    bread = add_item(family.bob, family.list_id, "Bread")
    delete_item(family.bob, milk["id"])
    delete_item(family.bob, bread["id"])
    deleted = deleted_items(family.anna, family.list_id)
    assert [i["name"] for i in deleted] == ["Bread", "Milk"]
    assert all(i["deleted_at"] for i in deleted)
    assert items(family.anna, family.list_id) == []
    s = summary(family.anna, family.list_id)
    assert (s["to_buy"], s["unpriced"]) == (0, 0)


@pytest.mark.ac("US-17.2")
def test_deleted_is_not_found(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    delete_item(family.bob, milk["id"])
    url = f"/api/items/{milk['id']}"
    attempts = {
        "change": family.bob.client.patch(url, json={"quantity": 5}),
        "bought": family.anna.client.put(f"{url}/bought", json={"bought": True}),
        "comment": family.bob.client.post(f"{url}/comments", json={"text": "Hi"}),
        "delete": family.bob.client.delete(url),
    }
    assert {name: r.status_code for name, r in attempts.items()} == {name: 404 for name in attempts}


@pytest.mark.ac("US-17.3")
def test_restore(family):
    milk = add_item(family.bob, family.list_id, "Milk", quantity=2, unit="l", category="Dairy", price=125)
    add_comment(family.anna, milk["id"], "Which one?")
    delete_item(family.bob, milk["id"])
    restored = restore(family.bob, milk["id"])
    fields = ("id", "name", "quantity", "unit", "category", "price")
    assert [restored[f] for f in fields] == [milk[f] for f in fields]
    assert restored["comments"] == 1
    assert [i["id"] for i in items(family.anna, family.list_id)] == [milk["id"]]
    assert deleted_items(family.anna, family.list_id) == []


@pytest.mark.ac("US-17.4")
def test_restore_merges(family):
    first = add_item(family.bob, family.list_id, "Milk", quantity=2)
    delete_item(family.bob, first["id"])
    second = add_item(family.bob, family.list_id, "Milk", quantity=3)
    merged = restore(family.bob, first["id"])
    assert (merged["id"], merged["quantity"]) == (second["id"], 5)
    assert [(i["id"], i["quantity"]) for i in items(family.bob, family.list_id)] == [(second["id"], 5)]
    assert deleted_items(family.bob, family.list_id) == []


@pytest.mark.ac("US-17.5")
def test_restore_errors(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    url = f"/api/items/{milk['id']}/restore"
    assert family.bob.client.post(url).status_code == 404
    delete_item(family.bob, milk["id"])
    assert family.anna.client.post(url).status_code == 403
    update_list(family.anna, family.list_id, archived=True)
    assert family.bob.client.post(url).status_code == 409
    assert [i["name"] for i in deleted_items(family.bob, family.list_id)] == ["Milk"]


@pytest.mark.ac("US-17.6")
def test_restore_in_ui(page, server, family):
    bread = add_item(family.anna, family.list_id, "Bread")
    delete_item(family.anna, bread["id"])
    add_item(family.bob, family.list_id, "Milk")
    open_as(page, server, family.bob)
    expect(row(recently_deleted(page), "Bread")).to_have_count(1)
    expect(button(row(recently_deleted(page), "Bread"), "Restore")).to_have_count(0)
    button(row(to_buy(page), "Milk"), "Delete").click()
    expect(row(recently_deleted(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Milk")).to_have_count(0)
    button(row(recently_deleted(page), "Milk"), "Restore").click()
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(row(recently_deleted(page), "Milk")).to_have_count(0)
