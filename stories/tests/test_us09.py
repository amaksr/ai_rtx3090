import pytest
from playwright.sync_api import expect

from helpers import (add_item, button, create_list, eventually, field, get_list, items, join,
                     members_list, my_lists, open_as, row, show_my_lists)


@pytest.mark.ac("US-09.1")
def test_rename_list(family):
    url = f"/api/lists/{family.list_id}"
    r = family.anna.client.patch(url, json={"title": "  Weekend "})
    assert r.status_code == 200, r.text
    assert r.json()["title"] == "Weekend"
    assert get_list(family.bob, family.list_id)["title"] == "Weekend"
    assert family.bob.client.patch(url, json={"title": "Mine"}).status_code == 403
    assert family.anna.client.patch(url, json={"title": ""}).status_code == 422
    assert get_list(family.anna, family.list_id)["title"] == "Weekend"


@pytest.mark.ac("US-09.2")
def test_remove_member(family):
    add_item(family.bob, family.list_id, "Milk")
    r = family.anna.client.delete(f"/api/lists/{family.list_id}/members/{family.bob.id}")
    assert r.status_code == 204, r.text
    assert family.bob.client.get(f"/api/lists/{family.list_id}").status_code == 403
    assert family.bob.client.get(f"/api/lists/{family.list_id}/items").status_code == 403
    assert family.list_id not in [lst["id"] for lst in family.bob.client.get("/api/lists").json()]
    assert [m["id"] for m in get_list(family.anna, family.list_id)["members"]] == [family.anna.id]
    [milk] = items(family.anna, family.list_id)
    assert milk["author_name"] == "Bob"


@pytest.mark.ac("US-09.3")
def test_leave_list(family, new_user):
    carl = new_user("Carl")
    join(carl, family.list_id)
    stranger = new_user("Dora")
    assert family.bob.client.post(f"/api/lists/{family.list_id}/leave").status_code == 204
    members = [m["id"] for m in get_list(family.anna, family.list_id)["members"]]
    assert members == [family.anna.id, carl.id]

    assert family.anna.client.post(f"/api/lists/{family.list_id}/leave").status_code == 409
    url = f"/api/lists/{family.list_id}/members"
    assert family.anna.client.delete(f"{url}/{stranger.id}").status_code == 404
    assert carl.client.delete(f"{url}/{family.anna.id}").status_code == 403
    members = [m["id"] for m in get_list(family.anna, family.list_id)["members"]]
    assert members == [family.anna.id, carl.id]


@pytest.mark.ac("US-09.4")
def test_join_again(family):
    add_item(family.anna, family.list_id, "Milk")
    r = family.anna.client.delete(f"/api/lists/{family.list_id}/members/{family.bob.id}")
    assert r.status_code == 204
    join(family.bob, family.list_id)
    assert [i["name"] for i in items(family.bob, family.list_id)] == ["Milk"]


@pytest.mark.ac("US-09.5")
def test_remove_in_ui(page, server, family):
    open_as(page, server, family.anna)
    members = members_list(page)
    expect(row(members, "Anna")).to_have_count(1)
    expect(row(members, "Bob")).to_have_count(1)
    button(row(members, "Bob"), "Remove").click()
    expect(row(members, "Bob")).to_have_count(0)
    expect(row(members, "Anna")).to_have_count(1)

    def removed():
        assert [m["id"] for m in get_list(family.anna, family.list_id)["members"]] == [family.anna.id]
    eventually(removed)


@pytest.mark.ac("US-09.6")
def test_leave_in_ui(page, server, family):
    create_list(family.bob, "Bob's list")
    open_as(page, server, family.bob)
    button(page, "Leave list").click()
    expect(row(my_lists(page), "Family")).to_have_count(0)
    expect(row(my_lists(page), "Bob's list")).to_have_count(1)

    def left():
        assert family.bob.client.get(f"/api/lists/{family.list_id}").status_code == 403
    eventually(left)
    page.reload()
    show_my_lists(page)
    expect(row(my_lists(page), "Bob's list")).to_have_count(1)
    expect(row(my_lists(page), "Family")).to_have_count(0)


@pytest.mark.ac("US-09.7")
def test_rename_in_ui(page, server, family):
    open_as(page, server, family.anna)
    field(page, "New title").fill("Weekend")
    button(page, "Rename").click()
    expect(page.get_by_role("heading", name="Weekend", exact=True)).to_be_visible()

    def saved():
        assert get_list(family.anna, family.list_id)["title"] == "Weekend"
    eventually(saved)
    show_my_lists(page)
    expect(row(my_lists(page), "Weekend")).to_have_count(1)
    expect(row(my_lists(page), "Family")).to_have_count(0)
