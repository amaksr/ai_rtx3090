import pytest
from playwright.sync_api import expect

from helpers import (add_item, button, eventually, get_list, item_named, join, members_list, open_as,
                     row, t, to_buy)


def hand_over(user, list_id, new_owner_id):
    return user.client.put(f"/api/lists/{list_id}/owner", json={"user_id": new_owner_id})


@pytest.mark.ac("US-10.1")
def test_hand_over(family, new_user):
    carl = new_user("Carl")
    join(carl, family.list_id)
    r = hand_over(family.anna, family.list_id, family.bob.id)
    assert r.status_code == 200, r.text
    assert r.json()["owner_id"] == family.bob.id
    lst = get_list(carl, family.list_id)
    assert lst["owner_id"] == family.bob.id
    assert lst["owner_name"] == "Bob"
    assert [m["id"] for m in lst["members"]] == [family.bob.id, carl.id, family.anna.id]


@pytest.mark.ac("US-10.2")
def test_rights_move(family):
    milk = add_item(family.anna, family.list_id, "Milk")
    assert hand_over(family.anna, family.list_id, family.bob.id).status_code == 200

    bought = f"/api/items/{milk['id']}/bought"
    trips = f"/api/lists/{family.list_id}/trips"
    assert family.anna.client.put(bought, json={"bought": True}).status_code == 403
    assert family.bob.client.put(bought, json={"bought": True}).status_code == 200
    assert item_named(family.bob, family.list_id, "Milk")["author_name"] == "Anna"
    assert family.anna.client.post(trips).status_code == 403
    r = family.bob.client.post(trips)
    assert r.status_code == 201, r.text
    assert r.json()["items"][0]["author_name"] == "Anna"


@pytest.mark.ac("US-10.3")
def test_hand_over_errors(family, new_user):
    carl = new_user("Carl")
    assert hand_over(family.anna, family.list_id, carl.id).status_code == 422
    assert hand_over(family.bob, family.list_id, family.bob.id).status_code == 403
    assert hand_over(family.anna, "no-such-list", family.bob.id).status_code == 404
    assert get_list(family.anna, family.list_id)["owner_id"] == family.anna.id


@pytest.mark.ac("US-10.4")
def test_shopper_mark(page, server, family):
    open_as(page, server, family.anna)
    people = members_list(page).get_by_role("listitem")
    expect(people.first).to_contain_text(f"Anna {t('(shopper)')}")
    expect(row(members_list(page), "Bob")).to_have_count(1)
    expect(row(members_list(page), "Bob")).not_to_contain_text(t("(shopper)"))


@pytest.mark.ac("US-10.5")
def test_hand_over_in_ui(page, server, browser, family):
    add_item(family.bob, family.list_id, "Milk")
    open_as(page, server, family.anna)
    expect(row(to_buy(page), "Milk").get_by_role("checkbox")).to_have_count(1)
    button(row(members_list(page), "Bob"), "Make shopper").click()
    expect(page.get_by_role("checkbox")).to_have_count(0)
    expect(button(page, "Finish shopping")).to_have_count(0)
    expect(button(page, "Leave list")).to_have_count(1)

    def handed_over():
        assert get_list(family.anna, family.list_id)["owner_id"] == family.bob.id
    eventually(handed_over)

    context = browser.new_context()
    try:
        bob_page = context.new_page()
        open_as(bob_page, server, family.bob)
        expect(button(bob_page, "Finish shopping")).to_have_count(1)
    finally:
        context.close()
