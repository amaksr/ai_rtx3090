import pytest
from playwright.sync_api import expect

from helpers import (add_item, bought_list, button, finish_trip, history, items, items_count,
                     open_as, reload_list, row, set_bought, to_buy, trips)


@pytest.mark.ac("US-05.1")
def test_finish_moves_bought_items(family):
    for name in ("Milk", "Eggs"):
        set_bought(family.anna, add_item(family.bob, family.list_id, name)["id"])
    add_item(family.bob, family.list_id, "Bread")

    r = family.anna.client.post(f"/api/lists/{family.list_id}/trips")
    assert r.status_code == 201
    trip = r.json()
    assert isinstance(trip["id"], int)
    assert isinstance(trip["finished_at"], str) and trip["finished_at"]
    assert sorted(i["name"] for i in trip["items"]) == ["Eggs", "Milk"]
    assert [i["name"] for i in items(family.anna, family.list_id)] == ["Bread"]


@pytest.mark.ac("US-05.2")
def test_finish_without_bought_items(family):
    add_item(family.bob, family.list_id, "Milk")
    assert family.anna.client.post(f"/api/lists/{family.list_id}/trips").status_code == 409
    assert trips(family.anna, family.list_id) == []
    assert [i["name"] for i in items(family.anna, family.list_id)] == ["Milk"]


@pytest.mark.ac("US-05.3")
def test_trip_access(family, new_user):
    eve = new_user("Eve")
    set_bought(family.anna, add_item(family.bob, family.list_id, "Milk")["id"])
    url = f"/api/lists/{family.list_id}/trips"
    assert family.bob.client.post(url).status_code == 403
    assert family.bob.client.get(url).status_code == 200
    assert eve.client.post(url).status_code == 403
    assert eve.client.get(url).status_code == 403
    assert trips(family.anna, family.list_id) == []


@pytest.mark.ac("US-05.4")
def test_trips_newest_first_with_details(family):
    milk = add_item(family.bob, family.list_id, "Milk", quantity=2, note="lactose free")
    set_bought(family.anna, milk["id"])
    first = finish_trip(family.anna, family.list_id)
    set_bought(family.anna, add_item(family.anna, family.list_id, "Eggs")["id"])
    second = finish_trip(family.anna, family.list_id)

    listed = trips(family.bob, family.list_id)
    assert [x["id"] for x in listed] == [second["id"], first["id"]]
    [item] = listed[1]["items"]
    assert item["name"] == "Milk"
    assert item["quantity"] == 2
    assert item["note"] == "lactose free"
    assert item["author_name"] == "Bob"


@pytest.mark.ac("US-05.5")
def test_finish_button(page, server, browser, family):
    add_item(family.bob, family.list_id, "Milk")
    open_as(page, server, family.anna)
    finish = button(page, "Finish shopping")
    expect(finish).to_be_disabled()
    row(to_buy(page), "Milk").get_by_role("checkbox").click()
    expect(finish).to_be_enabled()

    context = browser.new_context()
    try:
        bob_page = context.new_page()
        open_as(bob_page, server, family.bob)
        expect(row(to_buy(bob_page), "Milk").or_(row(bought_list(bob_page), "Milk"))).to_have_count(1)
        expect(button(bob_page, "Finish shopping")).to_have_count(0)
    finally:
        context.close()


@pytest.mark.ac("US-05.6")
def test_finish_in_ui(page, server, family):
    for name in ("Milk", "Eggs"):
        set_bought(family.anna, add_item(family.bob, family.list_id, name)["id"])
    open_as(page, server, family.anna)
    button(page, "Finish shopping").click()
    expect(bought_list(page).get_by_role("listitem")).to_have_count(0)

    latest = history(page).get_by_role("listitem").first
    expect(latest).to_contain_text(items_count(2))
    [trip] = trips(family.anna, family.list_id)
    expect(latest).to_contain_text(trip["finished_at"][:10])

    reload_list(page)
    expect(history(page).get_by_role("listitem").first).to_contain_text(items_count(2))
    expect(bought_list(page).get_by_role("listitem")).to_have_count(0)
