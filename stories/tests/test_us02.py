import pytest
from playwright.sync_api import expect

from helpers import (add_item, add_via_form, assert_not_reloaded, create_list, field, item_named,
                     items, mark_page, open_as, row, to_buy)


@pytest.mark.ac("US-02.1")
def test_member_adds_item(family):
    item = add_item(family.bob, family.list_id, "Milk")
    assert isinstance(item["id"], int)
    assert item["name"] == "Milk"
    assert item["quantity"] == 1
    assert item["note"] is None
    assert item["author_id"] == family.bob.id
    assert item["author_name"] == "Bob"
    assert isinstance(item["created_at"], str) and item["created_at"]

    eggs = add_item(family.bob, family.list_id, "Eggs", quantity=3, note="free range")
    assert eggs["quantity"] == 3
    assert eggs["note"] == "free range"


@pytest.mark.ac("US-02.2")
def test_item_validation(family):
    assert add_item(family.anna, family.list_id, "  Milk  ")["name"] == "Milk"
    url = f"/api/lists/{family.list_id}/items"
    for payload in ({}, {"name": ""}, {"name": "   "}, {"name": "x" * 101},
                    {"name": "Milk", "quantity": 0}, {"name": "Milk", "quantity": 100},
                    {"name": "Milk", "quantity": 1.5}, {"name": "Milk", "quantity": "abc"},
                    {"name": "Milk", "note": "x" * 201}):
        r = family.anna.client.post(url, json=payload)
        assert r.status_code == 422, f"{payload}: {r.status_code}"


@pytest.mark.ac("US-02.3")
def test_items_of_everyone_in_creation_order(family):
    add_item(family.anna, family.list_id, "Milk")
    add_item(family.bob, family.list_id, "Bread")
    add_item(family.anna, family.list_id, "Eggs")
    listed = items(family.bob, family.list_id)
    assert [i["name"] for i in listed] == ["Milk", "Bread", "Eggs"]
    assert [i["author_name"] for i in listed] == ["Anna", "Bob", "Anna"]


@pytest.mark.ac("US-02.4")
def test_items_access(family, new_user):
    eve = new_user("Eve")
    url = f"/api/lists/{family.list_id}/items"
    assert eve.client.get(url).status_code == 403
    assert eve.client.post(url, json={"name": "Cake"}).status_code == 403

    eves = create_list(eve, "Eve's list")
    add_item(eve, eves["id"], "Cheese")
    assert items(family.anna, family.list_id) == []

    assert family.anna.client.get("/api/lists/no-such-list/items").status_code == 404


@pytest.mark.ac("US-02.5")
def test_items_survive_restart(server, family):
    add_item(family.bob, family.list_id, "Milk")
    server.restart()
    assert [i["name"] for i in items(family.anna, family.list_id)] == ["Milk"]


@pytest.mark.ac("US-02.6")
def test_list_shows_items(page, server, family):
    add_item(family.bob, family.list_id, "Milk", quantity=3, note="lactose free")
    add_item(family.anna, family.list_id, "Bread")
    open_as(page, server, family.anna)
    milk = row(to_buy(page), "Milk")
    expect(milk).to_contain_text("Milk (3)")
    expect(milk).to_contain_text("lactose free")
    expect(milk).to_contain_text("Bob")
    bread = row(to_buy(page), "Bread")
    expect(bread).to_contain_text("Anna")
    expect(bread).not_to_contain_text("(1)")


@pytest.mark.ac("US-02.7")
def test_add_item_in_ui(page, server, family):
    open_as(page, server, family.bob)
    mark_page(page)
    add_via_form(page, "Milk", quantity=3, note="lactose free")
    expect(row(to_buy(page), "Milk")).to_contain_text("Bob")
    expect(field(page, "Item name")).to_have_value("")
    expect(field(page, "Quantity")).to_have_value("1")
    expect(field(page, "Note")).to_have_value("")
    assert_not_reloaded(page)

    saved = item_named(family.anna, family.list_id, "Milk")
    assert saved["quantity"] == 3
    assert saved["note"] == "lactose free"
    assert saved["author_id"] == family.bob.id
