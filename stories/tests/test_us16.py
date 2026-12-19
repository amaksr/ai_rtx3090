import pytest
from playwright.sync_api import expect

from helpers import (add_comment, add_item, button, comments_count, field, finish_trip, item_named,
                     named_list, open_as, row, set_bought, to_buy, update_list)


def comments(user, item_id):
    r = user.client.get(f"/api/items/{item_id}/comments")
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.ac("US-16.1")
def test_add_comment(family):
    milk = add_item(family.anna, family.list_id, "Milk")
    comment = add_comment(family.bob, milk["id"], "  Which one?  ")
    assert comment["text"] == "Which one?"
    assert (comment["author_id"], comment["author_name"]) == (family.bob.id, "Bob")
    assert comment["id"] and comment["created_at"]
    url = f"/api/items/{milk['id']}/comments"
    for wrong in ("", "   ", "x" * 301):
        assert family.bob.client.post(url, json={"text": wrong}).status_code == 422
    add_comment(family.bob, milk["id"], "x" * 300)


@pytest.mark.ac("US-16.2")
def test_comments_order_and_count(family):
    milk = add_item(family.anna, family.list_id, "Milk")
    assert milk["comments"] == 0
    add_comment(family.bob, milk["id"], "Which one?")
    add_comment(family.anna, milk["id"], "The blue one")
    assert [(c["author_name"], c["text"]) for c in comments(family.bob, milk["id"])] == [
        ("Bob", "Which one?"), ("Anna", "The blue one")]
    assert item_named(family.bob, family.list_id, "Milk")["comments"] == 2


@pytest.mark.ac("US-16.3")
def test_comments_access(family, new_user):
    milk = add_item(family.anna, family.list_id, "Milk")
    add_comment(family.bob, milk["id"], "Which one?")
    carl = new_user("Carl")
    url = f"/api/items/{milk['id']}/comments"
    assert carl.client.get(url).status_code == 403
    assert carl.client.post(url, json={"text": "Hi"}).status_code == 403
    unknown = "/api/items/999999/comments"
    assert family.bob.client.get(unknown).status_code == 404
    assert family.bob.client.post(unknown, json={"text": "Hi"}).status_code == 404
    update_list(family.anna, family.list_id, archived=True)
    assert family.bob.client.post(url, json={"text": "Hi"}).status_code == 409
    assert len(comments(family.bob, milk["id"])) == 1


@pytest.mark.ac("US-16.4")
def test_comments_in_trip(family):
    milk = add_item(family.anna, family.list_id, "Milk")
    add_comment(family.bob, milk["id"], "Which one?")
    add_comment(family.anna, milk["id"], "The blue one")
    set_bought(family.anna, milk["id"])
    trip = finish_trip(family.anna, family.list_id)
    assert [(c["author_name"], c["text"]) for c in trip["items"][0]["comments"]] == [
        ("Bob", "Which one?"), ("Anna", "The blue one")]


@pytest.mark.ac("US-16.5")
def test_comments_in_ui(page, server, family):
    milk = add_item(family.anna, family.list_id, "Milk")
    add_comment(family.bob, milk["id"], "Which one?")
    open_as(page, server, family.anna)
    expect(row(to_buy(page), "Milk")).to_contain_text(comments_count(1))
    button(row(to_buy(page), "Milk"), "Comments").click()
    lines = named_list(page, "Comments").get_by_role("listitem")
    expect(lines).to_have_count(1)
    expect(lines.first).to_contain_text("Which one?")
    expect(lines.first).to_contain_text("Bob")
    field(page, "Comment").fill("The blue one")
    button(page, "Send").click()
    expect(lines).to_have_count(2)
    expect(lines.nth(0)).to_contain_text("Which one?")
    expect(lines.nth(1)).to_contain_text("The blue one")
    expect(field(page, "Comment")).to_have_value("")
    expect(row(to_buy(page), "Milk")).to_contain_text(comments_count(2))
