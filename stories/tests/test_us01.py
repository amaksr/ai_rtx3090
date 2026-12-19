import httpx
import pytest
from playwright.sync_api import expect

from helpers import button, create_list, field, join, my_lists, open_list, row, show_my_lists, sign_in


@pytest.mark.ac("US-01.1")
def test_register(server):
    r = httpx.post(server.url + "/api/users", json={"name": "  Anna "})
    assert r.status_code == 201
    body = r.json()
    assert isinstance(body["id"], int)
    assert body["name"] == "Anna"
    assert isinstance(body["token"], str) and len(body["token"]) >= 16
    for payload in ({}, {"name": ""}, {"name": "   "}, {"name": "x" * 41}):
        r = httpx.post(server.url + "/api/users", json=payload)
        assert r.status_code == 422, f"{payload}: {r.status_code}"


@pytest.mark.ac("US-01.2")
def test_token_required(server, new_user):
    anna = new_user("Anna")
    for headers in ({}, {"Authorization": "Bearer wrong-token-0123456789"}):
        for path in ("/api/me", "/api/lists"):
            r = httpx.get(server.url + path, headers=headers)
            assert r.status_code == 401, f"{path} {headers}: {r.status_code}"
    r = anna.client.get("/api/me")
    assert r.status_code == 200
    assert r.json()["id"] == anna.id
    assert r.json()["name"] == "Anna"


@pytest.mark.ac("US-01.3")
def test_create_list(new_user):
    anna = new_user("Anna")
    first = create_list(anna, "  Family ")
    assert isinstance(first["id"], str) and len(first["id"]) >= 8
    assert first["title"] == "Family"
    assert first["owner_id"] == anna.id
    assert first["owner_name"] == "Anna"
    second = create_list(anna, "Cottage")
    assert second["id"] != first["id"]
    for title in ("", "   ", "x" * 61):
        r = anna.client.post("/api/lists", json={"title": title})
        assert r.status_code == 422, f"{title!r}: {r.status_code}"


@pytest.mark.ac("US-01.4")
def test_only_own_and_joined_lists(new_user):
    anna, bob = new_user("Anna"), new_user("Bob")
    annas = create_list(anna, "Anna's list")
    create_list(bob, "Bob's list")
    r = anna.client.get("/api/lists")
    assert r.status_code == 200
    assert [lst["id"] for lst in r.json()] == [annas["id"]]


@pytest.mark.ac("US-01.5")
def test_join(new_user):
    anna, bob, eve = new_user("Anna"), new_user("Bob"), new_user("Eve")
    lst = create_list(anna, "Family")
    assert eve.client.get(f"/api/lists/{lst['id']}").status_code == 403

    assert join(bob, lst["id"])["id"] == lst["id"]
    join(bob, lst["id"])
    join(anna, lst["id"])
    assert [x["id"] for x in bob.client.get("/api/lists").json()] == [lst["id"]]

    r = bob.client.get(f"/api/lists/{lst['id']}")
    assert r.status_code == 200
    assert [m["name"] for m in r.json()["members"]] == ["Anna", "Bob"]

    assert bob.client.post("/api/lists/no-such-list/join").status_code == 404


@pytest.mark.ac("US-01.6")
def test_sign_up_and_create_list_in_ui(page, server):
    page.goto(server.url)
    field(page, "Your name").fill("Anna")
    button(page, "Start").click()
    field(page, "List title").fill("Family")
    button(page, "Create list").click()
    expect(row(my_lists(page), "Family")).to_have_count(1)

    token = page.evaluate("localStorage.getItem('shopping_token')")
    assert token, "token is not in localStorage['shopping_token']"
    with httpx.Client(base_url=server.url, headers={"Authorization": f"Bearer {token}"}) as client:
        assert client.get("/api/me").json()["name"] == "Anna"
        [lst] = client.get("/api/lists").json()

    open_list(page, "Family")
    expect(page.get_by_text(lst["id"]).first).to_be_visible()

    page.reload()
    show_my_lists(page)
    expect(row(my_lists(page), "Family")).to_have_count(1)
    expect(field(page, "Your name")).to_be_hidden()


@pytest.mark.ac("US-01.7")
def test_join_in_ui(page, server, new_user):
    anna, bob = new_user("Anna"), new_user("Bob")
    lst = create_list(anna, "Family")
    sign_in(page, server, bob)
    field(page, "List ID").fill(lst["id"])
    button(page, "Join list").click()
    expect(row(my_lists(page), "Family")).to_have_count(1)
    assert [x["id"] for x in bob.client.get("/api/lists").json()] == [lst["id"]]
