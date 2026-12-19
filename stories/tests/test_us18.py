import pytest
from playwright.sync_api import expect

from helpers import (add_item, assert_not_reloaded, button, create_list, eventually, field, item_named,
                     items, items_count, mark_page, open_as, row, save_template, set_bought,
                     set_unavailable, templates_list, to_buy, update_list, use_template)


def templates(user):
    r = user.client.get("/api/templates")
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.ac("US-18.1")
def test_save_template(family):
    add_item(family.anna, family.list_id, "Milk", quantity=2, unit="l", price=125, category="Dairy",
             note="Low fat")
    bread = add_item(family.bob, family.list_id, "Bread")
    eggs = add_item(family.bob, family.list_id, "Eggs")
    set_bought(family.anna, bread["id"])
    set_unavailable(family.anna, eggs["id"])
    template = save_template(family.bob, family.list_id, "  Weekly ")
    assert template["name"] == "Weekly"
    fields = ("name", "quantity", "unit", "note", "category", "price")
    assert [[i[f] for f in fields] for i in template["items"]] == [["Milk", 2, "l", "Low fat", "Dairy", 125]]
    for wrong in ("", "  "):
        r = family.bob.client.post(f"/api/lists/{family.list_id}/templates", json={"name": wrong})
        assert r.status_code == 422


@pytest.mark.ac("US-18.2")
def test_templates_access(family, new_user):
    url = f"/api/lists/{family.list_id}/templates"
    assert family.bob.client.post(url, json={"name": "Weekly"}).status_code == 409
    add_item(family.bob, family.list_id, "Milk")
    carl = new_user("Carl")
    assert carl.client.post(url, json={"name": "Weekly"}).status_code == 403
    save_template(family.bob, family.list_id, "Weekly")
    save_template(family.bob, family.list_id, "Party")
    assert [tpl["name"] for tpl in templates(family.bob)] == ["Weekly", "Party"]
    assert templates(family.anna) == []


@pytest.mark.ac("US-18.3")
def test_use_template(family):
    add_item(family.anna, family.list_id, "Milk", quantity=2, unit="l", price=125, category="Dairy",
             note="Low fat")
    add_item(family.bob, family.list_id, "Bread")
    template = save_template(family.bob, family.list_id, "Weekly")
    other = create_list(family.bob, "Cottage")
    use_template(family.bob, other["id"], template["id"])
    fields = ("name", "author_name", "quantity", "unit", "category", "price", "note")
    assert [[i[f] for f in fields] for i in items(family.bob, other["id"])] == [
        ["Milk", "Bob", 2, "l", "Dairy", 125, "Low fat"],
        ["Bread", "Bob", 1, "pcs", "Other", None, None]]


@pytest.mark.ac("US-18.4")
def test_use_template_merge_and_errors(family):
    milk = add_item(family.bob, family.list_id, "Milk", quantity=2)
    mine = save_template(family.bob, family.list_id, "Weekly")
    annas = save_template(family.anna, family.list_id, "Mine")
    r = family.bob.client.patch(f"/api/items/{milk['id']}", json={"quantity": 1})
    assert r.status_code == 200, r.text
    result = use_template(family.bob, family.list_id, mine["id"])
    assert [(i["id"], i["quantity"]) for i in result] == [(milk["id"], 3)]

    url = f"/api/lists/{family.list_id}/templates"
    assert family.bob.client.post(f"{url}/{annas['id']}/use").status_code == 404
    assert family.bob.client.delete(f"/api/templates/{annas['id']}").status_code == 404
    update_list(family.anna, family.list_id, archived=True)
    assert family.bob.client.post(f"{url}/{mine['id']}/use").status_code == 409
    assert item_named(family.bob, family.list_id, "Milk")["quantity"] == 3
    assert family.bob.client.delete(f"/api/templates/{mine['id']}").status_code == 204
    assert templates(family.bob) == []
    assert [tpl["name"] for tpl in templates(family.anna)] == ["Mine"]


@pytest.mark.ac("US-18.5")
def test_templates_in_ui(page, server, family):
    add_item(family.bob, family.list_id, "Milk")
    add_item(family.anna, family.list_id, "Bread")
    open_as(page, server, family.anna)
    field(page, "Template name").fill("Weekly")
    button(page, "Save as template").click()
    line = row(templates_list(page), "Weekly")
    expect(line).to_contain_text(f"Weekly: {items_count(2)}")
    button(line, "Delete template").click()
    expect(line).to_have_count(0)

    def deleted():
        assert templates(family.anna) == []
    eventually(deleted)


@pytest.mark.ac("US-18.6")
def test_use_template_in_ui(page, server, family):
    cottage = create_list(family.anna, "Cottage")
    add_item(family.anna, cottage["id"], "Milk")
    add_item(family.anna, cottage["id"], "Bread")
    save_template(family.anna, cottage["id"], "Weekly")
    open_as(page, server, family.anna)
    expect(row(to_buy(page), "Milk")).to_have_count(0)
    mark_page(page)
    button(row(templates_list(page), "Weekly"), "Use").click()
    expect(row(to_buy(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Bread")).to_have_count(1)
    assert_not_reloaded(page)
