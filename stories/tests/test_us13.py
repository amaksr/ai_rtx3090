import pytest
from playwright.sync_api import expect

from helpers import (add_item, bought_list, button, eventually, field, get_list, history,
                     items_count, join, members_list, open_as, row, set_bought, set_role, t, to_buy, trips)


def roles(user, list_id):
    return {m["name"]: m["role"] for m in get_list(user, list_id)["members"]}


def role_url(family, user_id):
    return f"/api/lists/{family.list_id}/members/{user_id}/role"


@pytest.mark.ac("US-13.1")
def test_roles(family, new_user):
    carl = new_user("Carl")
    assert roles(family.bob, family.list_id) == {"Anna": "shopper", "Bob": "member"}
    for role in ("helper", "member"):
        lst = set_role(family.anna, family.list_id, family.bob.id, role)
        assert {m["name"]: m["role"] for m in lst["members"]} == {"Anna": "shopper", "Bob": role}
        assert roles(family.bob, family.list_id)["Bob"] == role
    client = family.anna.client
    assert client.put(role_url(family, family.bob.id), json={"role": "shopper"}).status_code == 422
    assert client.put(role_url(family, carl.id), json={"role": "helper"}).status_code == 404
    r = family.bob.client.put(role_url(family, family.bob.id), json={"role": "helper"})
    assert r.status_code == 403
    assert roles(family.anna, family.list_id)["Bob"] == "member"


@pytest.mark.ac("US-13.2")
def test_helper_buys(family):
    milk = add_item(family.anna, family.list_id, "Milk")
    set_role(family.anna, family.list_id, family.bob.id, "helper")
    assert set_bought(family.bob, milk["id"])["bought"] is True
    r = family.bob.client.post(f"/api/lists/{family.list_id}/trips")
    assert r.status_code == 201, r.text

    set_role(family.anna, family.list_id, family.bob.id, "member")
    bread = add_item(family.anna, family.list_id, "Bread")
    r = family.bob.client.put(f"/api/items/{bread['id']}/bought", json={"bought": True})
    assert r.status_code == 403
    set_bought(family.anna, bread["id"])
    assert family.bob.client.post(f"/api/lists/{family.list_id}/trips").status_code == 403
    assert len(trips(family.anna, family.list_id)) == 1


@pytest.mark.ac("US-13.3")
def test_helper_limits(family, new_user):
    carl = new_user("Carl")
    join(carl, family.list_id)
    milk = add_item(family.anna, family.list_id, "Milk")
    set_role(family.anna, family.list_id, family.bob.id, "helper")
    url = f"/api/lists/{family.list_id}"
    client = family.bob.client
    attempts = {
        "budget": client.patch(url, json={"budget": 100}),
        "rename": client.patch(url, json={"title": "Mine"}),
        "archive": client.patch(url, json={"archived": True}),
        "remove": client.delete(f"{url}/members/{carl.id}"),
        "hand over": client.put(f"{url}/owner", json={"user_id": carl.id}),
        "change": client.patch(f"/api/items/{milk['id']}", json={"quantity": 5}),
        "delete": client.delete(f"/api/items/{milk['id']}"),
    }
    assert {name: r.status_code for name, r in attempts.items()} == {name: 403 for name in attempts}


@pytest.mark.ac("US-13.4")
def test_role_after_handover_and_rejoin(family, new_user):
    carl = new_user("Carl")
    join(carl, family.list_id)
    milk = add_item(family.bob, family.list_id, "Milk")
    set_role(family.anna, family.list_id, family.bob.id, "helper")
    set_role(family.anna, family.list_id, carl.id, "helper")
    r = family.anna.client.put(f"/api/lists/{family.list_id}/owner", json={"user_id": family.bob.id})
    assert r.status_code == 200, r.text
    assert roles(family.bob, family.list_id) == {"Bob": "shopper", "Anna": "member", "Carl": "helper"}
    r = family.anna.client.put(f"/api/items/{milk['id']}/bought", json={"bought": True})
    assert r.status_code == 403

    r = family.bob.client.delete(f"/api/lists/{family.list_id}/members/{carl.id}")
    assert r.status_code == 204, r.text
    join(carl, family.list_id)
    assert roles(carl, family.list_id)["Carl"] == "member"


@pytest.mark.ac("US-13.5")
def test_make_helper_in_ui(page, server, family):
    open_as(page, server, family.anna)
    bob = row(members_list(page), "Bob")
    button(bob, "Make helper").click()
    expect(bob).to_contain_text(f"Bob {t('(helper)')}")
    button(bob, "Make member").click()
    expect(button(bob, "Make helper")).to_have_count(1)
    expect(bob).not_to_contain_text(t("(helper)"))

    def saved():
        assert roles(family.anna, family.list_id)["Bob"] == "member"
    eventually(saved)


@pytest.mark.ac("US-13.6")
def test_helper_shops_in_ui(page, server, family):
    add_item(family.anna, family.list_id, "Milk")
    set_role(family.anna, family.list_id, family.bob.id, "helper")
    open_as(page, server, family.bob)
    row(to_buy(page), "Milk").get_by_role("checkbox").click()
    expect(row(bought_list(page), "Milk")).to_have_count(1)
    expect(row(to_buy(page), "Milk")).to_have_count(0)
    expect(field(page, "Budget")).to_have_count(0)
    button(page, "Finish shopping").click()
    # US-05 asks for the date and the number of items in "History", not for the names.
    expect(history(page).get_by_role("listitem").first).to_contain_text(items_count(1))
