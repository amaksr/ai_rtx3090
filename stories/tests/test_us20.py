import pytest
from playwright.sync_api import expect

from helpers import (activity_list, add_item, add_via_form, assert_not_reloaded, button, delete_item,
                     finish_trip, join, mark_page, open_as, readd, restore, row, save_template,
                     set_bought, set_unavailable, t, to_buy, update_list, use_template)


def activity(user, list_id):
    r = user.client.get(f"/api/lists/{list_id}/activity")
    assert r.status_code == 200, r.text
    return r.json()


def entries(user, list_id, count=50):
    """The newest `count` entries, newest first."""
    return [(e["user_name"], e["action"], e["subject"]) for e in activity(user, list_id)[:count]]


@pytest.mark.ac("US-20.1")
def test_item_entries(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    r = family.bob.client.post(f"/api/lists/{family.list_id}/items", json={"name": "Milk"})
    assert r.status_code == 200, r.text
    delete_item(family.bob, milk["id"])
    restore(family.bob, milk["id"])
    assert entries(family.anna, family.list_id, 4) == [
        ("Bob", action, "Milk") for action in ("item_restored", "item_deleted", "item_added", "item_added")]
    newest = activity(family.anna, family.list_id)[0]
    assert newest["id"] and newest["at"]


@pytest.mark.ac("US-20.2")
def test_shopping_entries(family):
    milk = add_item(family.bob, family.list_id, "Milk")
    set_bought(family.anna, milk["id"])
    set_unavailable(family.anna, milk["id"])
    set_unavailable(family.anna, milk["id"], False)
    set_bought(family.anna, milk["id"])
    set_bought(family.anna, milk["id"], False)
    set_bought(family.anna, milk["id"], False)
    assert entries(family.bob, family.list_id, 6) == [
        ("Anna", "item_unbought", "Milk"),
        ("Anna", "item_bought", "Milk"),
        ("Anna", "item_available", "Milk"),
        ("Anna", "item_unavailable", "Milk"),
        ("Anna", "item_bought", "Milk"),
        ("Bob", "item_added", "Milk")]


@pytest.mark.ac("US-20.3")
def test_member_entries(family, new_user):
    carl = new_user("Carl")
    url = f"/api/lists/{family.list_id}"
    join(carl, family.list_id)
    join(carl, family.list_id)
    assert carl.client.post(f"{url}/leave").status_code == 204
    assert family.anna.client.delete(f"{url}/members/{family.bob.id}").status_code == 204
    join(family.bob, family.list_id)
    r = family.anna.client.put(f"{url}/owner", json={"user_id": family.bob.id})
    assert r.status_code == 200, r.text
    assert entries(family.anna, family.list_id) == [
        ("Anna", "shopper_changed", "Bob"),
        ("Bob", "member_joined", None),
        ("Anna", "member_removed", "Bob"),
        ("Carl", "member_left", None),
        ("Carl", "member_joined", None),
        ("Bob", "member_joined", None)]


@pytest.mark.ac("US-20.4")
def test_list_entries(family):
    bought = [add_item(family.bob, family.list_id, name) for name in ("Milk", "Eggs")]
    template = save_template(family.bob, family.list_id, "Weekly")
    for item in bought:
        set_bought(family.anna, item["id"])
    before = len(entries(family.bob, family.list_id))
    trip = finish_trip(family.anna, family.list_id)
    readd(family.bob, trip["id"])
    use_template(family.bob, family.list_id, template["id"])
    update_list(family.anna, family.list_id, title="Home")
    update_list(family.anna, family.list_id, archived=True)
    update_list(family.anna, family.list_id, archived=False)
    assert entries(family.bob, family.list_id)[:-before] == [
        ("Anna", "list_restored", None),
        ("Anna", "list_archived", None),
        ("Anna", "list_renamed", "Home"),
        ("Bob", "template_used", "Weekly"),
        ("Bob", "trip_readded", "Milk, Eggs"),
        ("Anna", "trip_finished", "Milk, Eggs")]


@pytest.mark.ac("US-20.5")
def test_refused_requests_and_access(family, new_user):
    milk = add_item(family.bob, family.list_id, "Milk")
    url = f"/api/lists/{family.list_id}"
    before = activity(family.bob, family.list_id)
    assert family.bob.client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}).status_code == 403
    assert family.bob.client.patch(url, json={"title": "Mine"}).status_code == 403
    assert family.anna.client.post(f"{url}/trips").status_code == 409
    assert family.bob.client.post(f"{url}/items", json={"name": ""}).status_code == 422
    assert activity(family.bob, family.list_id) == before

    carl = new_user("Carl")
    assert carl.client.get(f"{url}/activity").status_code == 403
    update_list(family.anna, family.list_id, archived=True)
    assert entries(family.bob, family.list_id, 1) == [("Anna", "list_archived", None)]


@pytest.mark.ac("US-20.6")
def test_activity_limit(family):
    for n in range(1, 56):
        add_item(family.bob, family.list_id, f"Item {n}")
    assert entries(family.anna, family.list_id, 100) == [
        ("Bob", "item_added", f"Item {n}") for n in range(55, 5, -1)]


@pytest.mark.ac("US-20.7")
def test_activity_in_ui(page, server, family):
    open_as(page, server, family.bob)
    mark_page(page)
    add_via_form(page, "Milk")
    first = activity_list(page).get_by_role("listitem").first
    expect(first).to_contain_text(f"Bob: {t('added')} Milk")
    button(row(to_buy(page), "Milk"), "Delete").click()
    expect(first).to_contain_text(f"Bob: {t('deleted')} Milk")
    assert_not_reloaded(page)
