import pytest
from playwright.sync_api import expect

from helpers import (add_item, archived_lists, button, eventually, field, get_list, items, my_lists,
                     open_list, page_text, row, set_bought, shop, show_my_lists, sign_in, t,
                     to_buy, trips, update_list)


@pytest.mark.ac("US-12.1")
def test_archive_list(family):
    assert get_list(family.anna, family.list_id)["archived"] is False
    url = f"/api/lists/{family.list_id}"
    r = family.anna.client.patch(url, json={"archived": True})
    assert r.status_code == 200, r.text
    assert r.json()["archived"] is True
    assert family.bob.client.patch(url, json={"archived": False}).status_code == 403
    assert family.anna.client.patch(url, json={"archived": "yes"}).status_code == 422
    assert get_list(family.bob, family.list_id)["archived"] is True
    assert family.list_id in [lst["id"] for lst in family.anna.client.get("/api/lists").json()]


@pytest.mark.ac("US-12.2")
def test_archived_is_read_only(family, new_user):
    trip = shop(family, "Eggs")
    milk = add_item(family.bob, family.list_id, "Milk")
    bread = add_item(family.bob, family.list_id, "Bread")
    set_bought(family.anna, bread["id"])
    update_list(family.anna, family.list_id, archived=True)
    carl = new_user("Carl")

    attempts = {
        "add": family.bob.client.post(f"/api/lists/{family.list_id}/items", json={"name": "Salt"}),
        "change": family.bob.client.patch(f"/api/items/{milk['id']}", json={"quantity": 5}),
        "delete": family.bob.client.delete(f"/api/items/{milk['id']}"),
        "bought": family.anna.client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}),
        "finish": family.anna.client.post(f"/api/lists/{family.list_id}/trips"),
        "readd": family.bob.client.post(f"/api/trips/{trip['id']}/readd"),
        "join": carl.client.post(f"/api/lists/{family.list_id}/join"),
    }
    assert {name: r.status_code for name, r in attempts.items()} == {name: 409 for name in attempts}

    assert [(i["name"], i["quantity"], i["bought"]) for i in items(family.bob, family.list_id)] == [
        ("Milk", 1, False), ("Bread", 1, True)]
    assert len(trips(family.bob, family.list_id)) == 1
    assert carl.client.get(f"/api/lists/{family.list_id}").status_code == 403


@pytest.mark.ac("US-12.3")
def test_restore_list(family):
    update_list(family.anna, family.list_id, archived=True)
    restored = update_list(family.anna, family.list_id, archived=False)
    assert restored["archived"] is False
    r = family.bob.client.post(f"/api/lists/{family.list_id}/items", json={"name": "Milk"})
    assert r.status_code == 201, r.text


@pytest.mark.ac("US-12.4")
def test_archive_in_ui(page, server, family):
    sign_in(page, server, family.anna)
    open_list(page, "Family")
    button(page, "Archive list").click()

    def archived():
        assert get_list(family.anna, family.list_id)["archived"] is True
    eventually(archived)
    show_my_lists(page)
    expect(row(archived_lists(page), "Family")).to_have_count(1)
    expect(row(my_lists(page), "Family")).to_have_count(0)


@pytest.mark.ac("US-12.5")
def test_open_archived_list(page, server, family):
    add_item(family.anna, family.list_id, "Milk")
    update_list(family.anna, family.list_id, archived=True)
    sign_in(page, server, family.anna)
    button(row(archived_lists(page), "Family"), "Open").click()
    expect(page.get_by_role("heading", name="Family", exact=True)).to_be_visible()
    expect(page_text(page)).to_contain_text(t("This list is archived."))
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(field(page, "Item name")).to_have_count(0)
    expect(button(row(to_buy(page), "Milk"), "Increase quantity")).to_have_count(0)

    button(page, "Restore list").click()

    def restored():
        assert get_list(family.anna, family.list_id)["archived"] is False
    eventually(restored)
    show_my_lists(page)
    expect(row(my_lists(page), "Family")).to_have_count(1)
    expect(row(archived_lists(page), "Family")).to_have_count(0)
