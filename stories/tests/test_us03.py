import pytest
from playwright.sync_api import expect

from helpers import (add_item, button, eventually, item_named, items, join, open_as, reload_list,
                     row, to_buy)


@pytest.mark.ac("US-03.1")
def test_author_edits_item(family):
    item = add_item(family.bob, family.list_id, "Milk")
    url = f"/api/items/{item['id']}"
    r = family.bob.client.patch(url, json={"quantity": 5})
    assert r.status_code == 200
    assert r.json()["quantity"] == 5
    assert r.json()["name"] == "Milk"
    assert item_named(family.anna, family.list_id, "Milk")["quantity"] == 5

    r = family.bob.client.patch(url, json={"name": "  Oat milk "})
    assert r.status_code == 200
    assert r.json()["name"] == "Oat milk"
    for payload in ({"name": ""}, {"quantity": 0}):
        r = family.bob.client.patch(url, json=payload)
        assert r.status_code == 422, f"{payload}: {r.status_code}"


@pytest.mark.ac("US-03.2")
def test_author_deletes_item(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    add_item(family.bob, family.list_id, "Bread")
    assert family.bob.client.delete(f"/api/items/{milk['id']}").status_code == 204
    assert [i["name"] for i in items(family.anna, family.list_id)] == ["Bread"]


@pytest.mark.ac("US-03.3")
def test_others_cannot_touch_item(family, new_user):
    carl = new_user("Carl")
    join(carl, family.list_id)
    item = add_item(family.bob, family.list_id, "Milk")
    url = f"/api/items/{item['id']}"
    for user in (family.anna, carl):
        assert user.client.patch(url, json={"quantity": 5}).status_code == 403, user.name
        assert user.client.delete(url).status_code == 403, user.name
    saved = item_named(family.bob, family.list_id, "Milk")
    assert saved["quantity"] == 1


@pytest.mark.ac("US-03.4")
def test_unknown_item_is_404(family):
    assert family.anna.client.patch("/api/items/99999", json={"quantity": 2}).status_code == 404
    assert family.anna.client.delete("/api/items/99999").status_code == 404


@pytest.mark.ac("US-03.5")
def test_change_quantity_in_ui(page, server, family):
    add_item(family.anna, family.list_id, "Milk")
    open_as(page, server, family.anna)
    milk = row(to_buy(page), "Milk")
    increase = button(milk, "Increase quantity")
    decrease = button(milk, "Decrease quantity")
    expect(decrease).to_be_disabled()

    increase.click()
    expect(milk).to_contain_text("Milk (2)")
    expect(decrease).to_be_enabled()
    decrease.click()
    expect(milk).not_to_contain_text("(2)")
    expect(decrease).to_be_disabled()

    increase.click()
    expect(milk).to_contain_text("Milk (2)")

    def saved():
        assert item_named(family.anna, family.list_id, "Milk")["quantity"] == 2
    eventually(saved)
    reload_list(page)
    expect(row(to_buy(page), "Milk")).to_contain_text("Milk (2)")


@pytest.mark.ac("US-03.6")
def test_delete_in_ui(page, server, family):
    add_item(family.anna, family.list_id, "Milk")
    add_item(family.anna, family.list_id, "Bread")
    open_as(page, server, family.anna)
    button(row(to_buy(page), "Milk"), "Delete").click()
    expect(row(to_buy(page), "Milk")).to_have_count(0)
    expect(row(to_buy(page), "Bread")).to_have_count(1)

    def deleted():
        assert [i["name"] for i in items(family.anna, family.list_id)] == ["Bread"]
    eventually(deleted)
    reload_list(page)
    expect(row(to_buy(page), "Bread")).to_have_count(1)
    expect(row(to_buy(page), "Milk")).to_have_count(0)


@pytest.mark.ac("US-03.7")
def test_no_buttons_on_others_items(page, server, family):
    add_item(family.bob, family.list_id, "Milk")
    add_item(family.anna, family.list_id, "Bread")
    open_as(page, server, family.anna)
    expect(button(row(to_buy(page), "Bread"), "Delete")).to_have_count(1)
    milk = row(to_buy(page), "Milk")
    expect(milk).to_have_count(1)
    for name in ("Increase quantity", "Decrease quantity", "Delete"):
        expect(button(milk, name)).to_have_count(0)
