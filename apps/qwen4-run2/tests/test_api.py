"""API tests for the family shopping list: acceptance criteria US-01.1..US-20.7.

Every test runs against a fresh temporary SHOPPING_DB (set before app.db is
used), started with fastapi.testclient.TestClient — no server in the foreground.
"""

import pytest
from fastapi.testclient import TestClient

from app import db as app_db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app_db, "DB_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as c:  # lifespan runs init_db()
        yield c


def register(client, name="Ann"):
    r = client.post("/api/users", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def hdr(user):
    return {"Authorization": f"Bearer {user['token']}"}


def make_list(client, user, title="Week"):
    r = client.post("/api/lists", json={"title": title}, headers=hdr(user))
    assert r.status_code == 201, r.text
    return r.json()


def add_item(client, user, list_id, **body):
    return client.post(f"/api/lists/{list_id}/items", json=body, headers=hdr(user))


def join(client, user, list_id):
    return client.post(f"/api/lists/{list_id}/join", headers=hdr(user))


def items_of(client, user, list_id):
    r = client.get(f"/api/lists/{list_id}/items", headers=hdr(user))
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------------------
# T006 — US-01.1..US-01.5 users and shared lists
# ---------------------------------------------------------------------------


def test_us01_registration(client):
    r = client.post("/api/users", json={"name": "  Anna  "})
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Anna"
    assert len(body["token"]) >= 16
    assert "id" in body
    # missing, empty and too-long names: 422
    assert client.post("/api/users", json={}).status_code == 422
    assert client.post("/api/users", json={"name": "   "}).status_code == 422
    assert client.post("/api/users", json={"name": "x" * 41}).status_code == 422
    # exactly 40 characters is fine
    assert client.post("/api/users", json={"name": "x" * 40}).status_code == 201


def test_us01_auth_401(client):
    ann = register(client, "Anna")
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/lists").status_code == 401
    assert client.get("/api/me", headers=hdr({"token": "wrong"})).status_code == 401
    assert client.get("/api/lists", headers={"Authorization": ann["token"]}).status_code == 401
    me = client.get("/api/me", headers=hdr(ann))
    assert me.status_code == 200
    assert me.json() == {"id": ann["id"], "name": "Anna"}


def test_us01_list_creation(client):
    ann = register(client, "Anna")
    r = client.post("/api/lists", json={"title": "  Week  "}, headers=hdr(ann))
    assert r.status_code == 201
    lst = r.json()
    assert isinstance(lst["id"], str) and len(lst["id"]) >= 8
    assert lst["title"] == "Week"
    assert lst["owner_id"] == ann["id"]
    assert lst["budget"] is None
    assert lst["archived"] is False
    other = make_list(client, ann, "Second")
    assert other["id"] != lst["id"]
    assert client.post("/api/lists", json={"title": "  "}, headers=hdr(ann)).status_code == 422
    assert client.post("/api/lists", json={"title": "x" * 61}, headers=hdr(ann)).status_code == 422
    assert client.post("/api/lists", json={}, headers=hdr(ann)).status_code == 422


def test_us01_visibility_and_join(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lst = make_list(client, ann)
    lid = lst["id"]

    # US-01.4: only owned or joined lists
    assert [l["id"] for l in client.get("/api/lists", headers=hdr(ann)).json()] == [lid]
    assert client.get("/api/lists", headers=hdr(bob)).json() == []

    # US-01.5: join, idempotence, member order, 404, 403
    r = join(client, bob, lid)
    assert r.status_code == 200
    assert join(client, bob, lid).status_code == 200  # joining twice changes nothing
    assert join(client, ann, lid).status_code == 200  # joining your own list: 200
    assert [l["id"] for l in client.get("/api/lists", headers=hdr(bob)).json()] == [lid]

    detail = client.get(f"/api/lists/{lid}", headers=hdr(bob)).json()
    assert [m["name"] for m in detail["members"]] == ["Anna", "Bob"]
    assert [m["role"] for m in detail["members"]] == ["shopper", "member"]

    assert client.post(f"/api/lists/{'nope12345'}/join", headers=hdr(bob)).status_code == 404
    assert client.get(f"/api/lists/{lid}", headers=hdr(carl)).status_code == 403


# ---------------------------------------------------------------------------
# T009 — US-02.1..US-02.5 items in a list
# ---------------------------------------------------------------------------


def test_us02_item_defaults_and_roundtrip(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)

    r = add_item(client, bob, lid, name="Milk")
    assert r.status_code == 201
    item = r.json()
    assert item["quantity"] == 1
    assert item["note"] is None
    assert item["author_id"] == bob["id"]
    assert item["author_name"] == "Bob"
    assert item["bought"] is False

    r = add_item(client, bob, lid, name="Bread", quantity=3, note="rye")
    assert r.status_code == 201
    assert r.json()["quantity"] == 3
    assert r.json()["note"] == "rye"


def test_us02_item_validation(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    # name trimmed
    r = add_item(client, ann, lid, name="  Milk  ")
    assert r.status_code == 201 and r.json()["name"] == "Milk"
    # missing, empty, too long
    assert add_item(client, ann, lid).status_code == 422
    assert add_item(client, ann, lid, name="   ").status_code == 422
    assert add_item(client, ann, lid, name="x" * 101).status_code == 422
    # quantity 0, 100, 1.5, "abc"
    for bad in (0, 100, 1.5, "abc"):
        assert add_item(client, ann, lid, name="Milk", quantity=bad).status_code == 422, bad
    # note longer than 200
    assert add_item(client, ann, lid, name="Milk", note="x" * 201).status_code == 422
    # exactly 200 is fine
    assert add_item(client, ann, lid, name="Soup", note="x" * 200).status_code == 201


def test_us02_order_and_access(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lid = make_list(client, ann)["id"]
    other = make_list(client, ann, "Other")["id"]
    join(client, bob, lid)

    add_item(client, ann, lid, name="Milk")
    add_item(client, bob, lid, name="Bread")
    add_item(client, ann, other, name="Eggs")

    items = items_of(client, bob, lid)
    assert [i["name"] for i in items] == ["Milk", "Bread"]  # creation order, every author
    assert [i["author_name"] for i in items] == ["Anna", "Bob"]

    # US-02.4: non-member 403, unknown list 404
    assert client.get(f"/api/lists/{lid}/items", headers=hdr(carl)).status_code == 403
    assert add_item(client, carl, lid, name="X").status_code == 403
    assert client.get("/api/lists/unknown1/items", headers=hdr(ann)).status_code == 404
    assert add_item(client, ann, "unknown1", name="X").status_code == 404


def test_us02_items_survive_restart(tmp_path, monkeypatch):
    db_path = str(tmp_path / "restart.db")
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    with TestClient(app) as c:
        ann = register(c, "Anna")
        lid = make_list(c, ann)["id"]
        add_item(c, ann, lid, name="Milk", quantity=2)
    # second process: same SHOPPING_DB, tables already exist
    with TestClient(app) as c:
        items = items_of(c, ann, lid)
        assert [i["name"] for i in items] == ["Milk"]
        assert items[0]["quantity"] == 2


# ---------------------------------------------------------------------------
# T012 — US-03.1..US-03.4 edit and delete your own items
# ---------------------------------------------------------------------------


def test_us03_author_edits(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, bob, lid, name="Milk").json()

    r = client.patch(f"/api/items/{item['id']}", json={"quantity": 5}, headers=hdr(bob))
    assert r.status_code == 200
    assert r.json()["quantity"] == 5
    assert r.json()["name"] == "Milk"  # unchanged

    r = client.patch(f"/api/items/{item['id']}", json={"name": "  Oat Milk  "}, headers=hdr(bob))
    assert r.status_code == 200 and r.json()["name"] == "Oat Milk"

    # empty name or quantity 0: 422
    assert client.patch(f"/api/items/{item['id']}", json={"name": "  "}, headers=hdr(bob)).status_code == 422
    assert client.patch(f"/api/items/{item['id']}", json={"quantity": 0}, headers=hdr(bob)).status_code == 422


def test_us03_author_deletes(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, bob, lid, name="Milk").json()

    r = client.delete(f"/api/items/{item['id']}", headers=hdr(bob))
    assert r.status_code == 204
    assert items_of(client, ann, lid) == []  # gone from the list


def test_us03_others_get_403(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    join(client, carl, lid)
    item = add_item(client, bob, lid, name="Milk", quantity=2).json()

    # the shopper (Anna) and another member (Carl) are refused; item stays
    assert client.patch(f"/api/items/{item['id']}", json={"quantity": 9}, headers=hdr(ann)).status_code == 403
    assert client.delete(f"/api/items/{item['id']}", headers=hdr(ann)).status_code == 403
    assert client.patch(f"/api/items/{item['id']}", json={"quantity": 9}, headers=hdr(carl)).status_code == 403
    assert client.delete(f"/api/items/{item['id']}", headers=hdr(carl)).status_code == 403
    assert items_of(client, bob, lid)[0]["quantity"] == 2


def test_us03_unknown_ids(client):
    ann = register(client, "Anna")
    assert client.patch("/api/items/999999", json={"quantity": 2}, headers=hdr(ann)).status_code == 404
    assert client.delete("/api/items/999999", headers=hdr(ann)).status_code == 404


# ---------------------------------------------------------------------------
# T015 — US-04.1..US-04.3 the shopper marks items as bought
# ---------------------------------------------------------------------------


def test_us04_bought_flow(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, bob, lid, name="Milk").json()
    assert item["bought"] is False  # US-04.1

    r = client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["bought"] is True
    assert items_of(client, ann, lid)[0]["bought"] is True  # also in the list

    r = client.put(f"/api/items/{item['id']}/bought", json={"bought": False}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["bought"] is False


def test_us04_bought_refusals(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, bob, lid, name="Milk").json()

    assert client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(bob)).status_code == 403
    assert client.put(f"/api/items/{item['id']}/bought", json={"bought": "maybe"}, headers=hdr(ann)).status_code == 422
    assert client.put("/api/items/999999/bought", json={"bought": True}, headers=hdr(ann)).status_code == 404


# ---------------------------------------------------------------------------
# T018 — US-05.1..US-05.4 finish a shopping trip
# ---------------------------------------------------------------------------


def _finish_setup(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    milk = add_item(client, bob, lid, name="Milk", quantity=2, note="semi").json()
    bread = add_item(client, ann, lid, name="Bread").json()
    eggs = add_item(client, bob, lid, name="Eggs").json()
    return ann, bob, lid, milk, bread, eggs


def test_us05_finish_trip(client):
    ann, bob, lid, milk, bread, eggs = _finish_setup(client)
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=hdr(ann))

    r = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann))
    assert r.status_code == 201
    trip = r.json()
    assert {i["name"] for i in trip["items"]} == {"Milk", "Bread"}
    milk_trip = next(i for i in trip["items"] if i["name"] == "Milk")
    assert milk_trip["quantity"] == 2
    assert milk_trip["note"] == "semi"
    assert milk_trip["author_name"] == "Bob"

    remaining = items_of(client, ann, lid)
    assert [i["name"] for i in remaining] == ["Eggs"]  # only the unbought one stays


def test_us05_nothing_bought_409(client):
    ann, bob, lid, milk, bread, eggs = _finish_setup(client)
    r = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann))
    assert r.status_code == 409
    assert client.get(f"/api/lists/{lid}/trips", headers=hdr(ann)).json() == []  # no trip created


def test_us05_trip_access(client):
    ann, bob, lid, milk, bread, eggs = _finish_setup(client)
    carl = register(client, "Carl")
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(ann))

    # a member gets 403 when finishing but can read the trips
    assert client.post(f"/api/lists/{lid}/trips", headers=hdr(bob)).status_code == 403
    assert client.get(f"/api/lists/{lid}/trips", headers=hdr(bob)).status_code == 200
    # a user who has not joined gets 403 for both
    assert client.post(f"/api/lists/{lid}/trips", headers=hdr(carl)).status_code == 403
    assert client.get(f"/api/lists/{lid}/trips", headers=hdr(carl)).status_code == 403


def test_us05_trips_newest_first(client):
    ann, bob, lid, milk, bread, eggs = _finish_setup(client)
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.post(f"/api/lists/{lid}/trips", headers=hdr(ann))
    client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.post(f"/api/lists/{lid}/trips", headers=hdr(ann))

    trips = client.get(f"/api/lists/{lid}/trips", headers=hdr(bob)).json()
    assert len(trips) == 2
    assert trips[0]["id"] > trips[1]["id"]  # newest first
    assert {i["name"] for i in trips[0]["items"]} == {"Bread"}
    assert {i["name"] for i in trips[1]["items"]} == {"Milk"}


# ---------------------------------------------------------------------------
# T021 — US-06.1..US-06.4 merge duplicates and re-add from history
# ---------------------------------------------------------------------------


def test_us06_merge_same_author(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    first = add_item(client, ann, lid, name="Milk", quantity=2).json()
    r = add_item(client, ann, lid, name="  milk ", quantity=3)
    assert r.status_code == 200
    assert r.json()["id"] == first["id"]
    assert r.json()["quantity"] == 5
    assert len(items_of(client, ann, lid)) == 1


def test_us06_merge_cap_99(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    add_item(client, ann, lid, name="Milk", quantity=98)
    r = add_item(client, ann, lid, name="Milk", quantity=5)
    assert r.status_code == 200 and r.json()["quantity"] == 99


def test_us06_no_merge_across_authors_or_bought(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    ann_milk = add_item(client, ann, lid, name="Milk").json()
    # other author: new item
    assert add_item(client, bob, lid, name="Milk").status_code == 201
    # bought item: new item
    client.put(f"/api/items/{ann_milk['id']}/bought", json={"bought": True}, headers=hdr(ann))
    assert add_item(client, ann, lid, name="Milk").status_code == 201


def test_us06_note_stays_on_merge(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    add_item(client, ann, lid, name="Milk", quantity=1, note="oat")
    r = add_item(client, ann, lid, name="Milk", quantity=2, note="semi")
    assert r.status_code == 200
    assert r.json()["note"] == "oat"  # the existing item's note stays


def test_us06_readd_trip(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    # Bob already has Milk x1 in the list (it stays while the trip is finished)
    add_item(client, bob, lid, name="Milk", quantity=1)
    # Anna's trip carries Milk x2 and Eggs x1
    ann_milk = add_item(client, ann, lid, name="Milk", quantity=2).json()
    eggs = add_item(client, ann, lid, name="Eggs", quantity=1).json()
    client.put(f"/api/items/{ann_milk['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.put(f"/api/items/{eggs['id']}/bought", json={"bought": True}, headers=hdr(ann))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()
    assert {i["name"]: i["quantity"] for i in trip["items"]} == {"Milk": 2, "Eggs": 1}

    # Bob re-adds: his Milk x1 becomes Milk x3, plus Eggs x1
    r = client.post(f"/api/trips/{trip['id']}/readd", headers=hdr(bob))
    assert r.status_code == 200
    names = {i["name"]: i["quantity"] for i in r.json()}
    assert names == {"Milk": 3, "Eggs": 1}

    # unknown trip 404; non-joined user 403
    carl = register(client, "Carl")
    assert client.post("/api/trips/999999/readd", headers=hdr(bob)).status_code == 404
    assert client.post(f"/api/trips/{trip['id']}/readd", headers=hdr(carl)).status_code == 403


# ---------------------------------------------------------------------------
# T024 — US-09.1..US-09.4 members and list title
# ---------------------------------------------------------------------------


def test_us09_rename(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)

    r = client.patch(f"/api/lists/{lid}", json={"title": "  Weekend  "}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["title"] == "Weekend"
    assert client.get(f"/api/lists/{lid}", headers=hdr(ann)).json()["title"] == "Weekend"

    assert client.patch(f"/api/lists/{lid}", json={"title": "Nope"}, headers=hdr(bob)).status_code == 403
    assert client.patch(f"/api/lists/{lid}", json={"title": "   "}, headers=hdr(ann)).status_code == 422


def test_us09_remove_member(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    add_item(client, bob, lid, name="Milk")

    r = client.delete(f"/api/lists/{lid}/members/{bob['id']}", headers=hdr(ann))
    assert r.status_code == 204

    # Bob loses access, the list leaves his lists, his items stay with his name
    assert client.get(f"/api/lists/{lid}", headers=hdr(bob)).status_code == 403
    assert client.get(f"/api/lists/{lid}/items", headers=hdr(bob)).status_code == 403
    assert client.get("/api/lists", headers=hdr(bob)).json() == []
    items = items_of(client, ann, lid)
    assert [i["name"] for i in items] == ["Milk"]
    assert items[0]["author_name"] == "Bob"

    # rejoining works (US-09.4)
    assert join(client, bob, lid).status_code == 200
    assert client.get(f"/api/lists/{lid}/items", headers=hdr(bob)).status_code == 200


def test_us09_leave_and_remove_rules(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)

    # a member gets 403 when removing someone
    assert client.delete(f"/api/lists/{lid}/members/{bob['id']}", headers=hdr(bob)).status_code == 403
    # removing a user who is not a member returns 404
    assert client.delete(f"/api/lists/{lid}/members/{carl['id']}", headers=hdr(ann)).status_code == 404
    # the shopper cannot be removed this way
    assert client.delete(f"/api/lists/{lid}/members/{ann['id']}", headers=hdr(ann)).status_code == 404

    # Bob leaves: 204, gone from members and lists
    assert client.post(f"/api/lists/{lid}/leave", headers=hdr(bob)).status_code == 204
    members = client.get(f"/api/lists/{lid}", headers=hdr(ann)).json()["members"]
    assert [m["name"] for m in members] == ["Anna"]
    assert client.get("/api/lists", headers=hdr(bob)).json() == []

    # the shopper gets 409 when leaving
    assert client.post(f"/api/lists/{lid}/leave", headers=hdr(ann)).status_code == 409


# ---------------------------------------------------------------------------
# T027 — US-10.1..US-10.3 hand over the shopper role
# ---------------------------------------------------------------------------


def test_us10_handover(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    join(client, carl, lid)
    milk = add_item(client, ann, lid, name="Milk").json()

    r = client.put(f"/api/lists/{lid}/owner", json={"user_id": bob["id"]}, headers=hdr(ann))
    assert r.status_code == 200
    assert r.json()["owner_id"] == bob["id"]
    assert [m["name"] for m in r.json()["members"]] == ["Bob", "Carl", "Anna"]

    # Anna (former shopper) is refused, Bob succeeds; items keep their author
    assert client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(ann)).status_code == 403
    assert client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).status_code == 403
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(bob))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(bob))
    assert trip.status_code == 201
    assert trip.json()["items"][0]["author_name"] == "Anna"

    # handing over to a non-member: 422; a member actor: 403; unknown list: 404
    assert client.put(f"/api/lists/{lid}/owner", json={"user_id": carl["id"]}, headers=hdr(bob)).status_code == 200
    outsider = register(client, "Outsider")
    assert client.put(f"/api/lists/{lid}/owner", json={"user_id": outsider["id"]}, headers=hdr(carl)).status_code == 422
    assert client.put(f"/api/lists/{lid}/owner", json={"user_id": ann["id"]}, headers=hdr(bob)).status_code == 403
    assert client.put("/api/lists/unknown1/owner", json={"user_id": bob["id"]}, headers=hdr(ann)).status_code == 404


# ---------------------------------------------------------------------------
# T030 — US-12.1..US-12.3 archive a list
# ---------------------------------------------------------------------------


def test_us12_archive_flag(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    assert client.get(f"/api/lists/{lid}", headers=hdr(ann)).json()["archived"] is False

    r = client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["archived"] is True
    assert client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(bob)).status_code == 403
    assert client.patch(f"/api/lists/{lid}", json={"archived": "yes"}, headers=hdr(ann)).status_code == 422
    # GET /api/lists still returns archived lists
    assert [l["id"] for l in client.get("/api/lists", headers=hdr(ann)).json()] == [lid]


def test_us12_archived_read_only(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    milk = add_item(client, ann, lid, name="Milk").json()
    butter = add_item(client, ann, lid, name="Butter").json()  # stays live through the trip
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(ann))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()
    client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(ann))

    # every write returns 409 and changes nothing
    assert add_item(client, ann, lid, name="Bread").status_code == 409
    assert client.patch(f"/api/items/{butter['id']}", json={"quantity": 5}, headers=hdr(ann)).status_code == 409
    assert client.delete(f"/api/items/{butter['id']}", headers=hdr(ann)).status_code == 409
    assert client.put(f"/api/items/{butter['id']}/bought", json={"bought": True}, headers=hdr(ann)).status_code == 409
    assert client.put(f"/api/items/{butter['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann)).status_code == 409
    assert client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).status_code == 409
    assert client.post(f"/api/trips/{trip['id']}/readd", headers=hdr(bob)).status_code == 409
    assert join(client, bob, lid).status_code == 409  # joining again is a write here: refused
    # reads keep working
    assert client.get(f"/api/lists/{lid}", headers=hdr(ann)).status_code == 200
    assert client.get(f"/api/lists/{lid}/items", headers=hdr(ann)).status_code == 200
    assert client.get(f"/api/lists/{lid}/trips", headers=hdr(ann)).status_code == 200
    assert client.get(f"/api/lists/{lid}/summary", headers=hdr(ann)).status_code == 200
    assert client.get(f"/api/lists/{lid}/frequent", headers=hdr(ann)).status_code == 200
    # nothing changed
    assert [i["name"] for i in items_of(client, ann, lid)] == ["Butter"]


def test_us12_restore(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(ann))
    assert add_item(client, ann, lid, name="Milk").status_code == 409
    r = client.patch(f"/api/lists/{lid}", json={"archived": False}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["archived"] is False
    assert add_item(client, ann, lid, name="Milk").status_code == 201  # US-12.3


# ---------------------------------------------------------------------------
# T033 — US-13.1..US-13.4 helpers
# ---------------------------------------------------------------------------


def test_us13_roles(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)

    members = client.get(f"/api/lists/{lid}", headers=hdr(ann)).json()["members"]
    roles = {m["name"]: m["role"] for m in members}
    assert roles == {"Anna": "shopper", "Bob": "member"}  # joiners are members

    r = client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "helper"}, headers=hdr(ann))
    assert r.status_code == 200
    assert {m["name"]: m["role"] for m in r.json()["members"]}["Bob"] == "helper"

    r = client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "member"}, headers=hdr(ann))
    assert r.status_code == 200
    assert {m["name"]: m["role"] for m in r.json()["members"]}["Bob"] == "member"

    # role "shopper" is 422; a user not in the list is 404; a member actor is 403
    assert client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "shopper"}, headers=hdr(ann)).status_code == 422
    carl = register(client, "Carl")
    assert client.put(f"/api/lists/{lid}/members/{carl['id']}/role", json={"role": "helper"}, headers=hdr(ann)).status_code == 404
    assert client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "helper"}, headers=hdr(bob)).status_code == 403


def test_us13_helper_rights(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    milk = add_item(client, ann, lid, name="Milk").json()

    client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "helper"}, headers=hdr(ann))
    # a helper marks someone else's item bought and finishes the trip
    assert client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(bob)).status_code == 200
    assert client.post(f"/api/lists/{lid}/trips", headers=hdr(bob)).status_code == 201

    # once a member again, the same person gets 403 for both
    client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "member"}, headers=hdr(ann))
    bread = add_item(client, ann, lid, name="Bread").json()
    assert client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=hdr(bob)).status_code == 403
    assert client.post(f"/api/lists/{lid}/trips", headers=hdr(bob)).status_code == 403


def test_us13_helper_no_admin(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    milk = add_item(client, ann, lid, name="Milk").json()
    client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "helper"}, headers=hdr(ann))

    # a helper gets 403 for budget, rename, archive, remove, handover, foreign items
    assert client.patch(f"/api/lists/{lid}", json={"budget": 500}, headers=hdr(bob)).status_code == 403
    assert client.patch(f"/api/lists/{lid}", json={"title": "X"}, headers=hdr(bob)).status_code == 403
    assert client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(bob)).status_code == 403
    assert client.delete(f"/api/lists/{lid}/members/{bob['id']}", headers=hdr(bob)).status_code == 403
    assert client.put(f"/api/lists/{lid}/owner", json={"user_id": bob["id"]}, headers=hdr(bob)).status_code == 403
    assert client.patch(f"/api/items/{milk['id']}", json={"quantity": 3}, headers=hdr(bob)).status_code == 403
    assert client.delete(f"/api/items/{milk['id']}", headers=hdr(bob)).status_code == 403
    # but the helper may mark bought and unavailable
    assert client.put(f"/api/items/{milk['id']}/unavailable", json={"unavailable": True}, headers=hdr(bob)).status_code == 200


def test_us13_roles_after_handover_and_rejoin(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "helper"}, headers=hdr(ann))

    # Anna hands over to her helper Bob: Bob is shopper, Anna is member
    assert client.put(f"/api/lists/{lid}/owner", json={"user_id": bob["id"]}, headers=hdr(ann)).status_code == 200
    members = client.get(f"/api/lists/{lid}", headers=hdr(bob)).json()["members"]
    assert {m["name"]: m["role"] for m in members} == {"Bob": "shopper", "Anna": "member"}
    milk = add_item(client, ann, lid, name="Milk").json()
    assert client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(ann)).status_code == 403

    # a helper who was removed and joins again is a member
    carl = register(client, "Carl")
    join(client, carl, lid)
    client.put(f"/api/lists/{lid}/members/{carl['id']}/role", json={"role": "helper"}, headers=hdr(bob))
    assert client.delete(f"/api/lists/{lid}/members/{carl['id']}", headers=hdr(bob)).status_code == 204
    assert join(client, carl, lid).status_code == 200
    members = client.get(f"/api/lists/{lid}", headers=hdr(bob)).json()["members"]
    assert {m["name"]: m["role"] for m in members}["Carl"] == "member"


# ---------------------------------------------------------------------------
# T036 — US-15.1..US-15.4 not available
# ---------------------------------------------------------------------------


def test_us15_unavailable_flow(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, bob, lid, name="Milk").json()
    assert item["unavailable"] is False  # US-15.1

    # the shopper sets it, a helper clears it: 200 each time
    r = client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["unavailable"] is True
    client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "helper"}, headers=hdr(ann))
    r = client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": False}, headers=hdr(bob))
    assert r.status_code == 200 and r.json()["unavailable"] is False

    # member 403, non-bool 422, unknown 404
    client.put(f"/api/lists/{lid}/members/{bob['id']}/role", json={"role": "member"}, headers=hdr(ann))
    assert client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=hdr(bob)).status_code == 403
    assert client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": "maybe"}, headers=hdr(ann)).status_code == 422
    assert client.put("/api/items/999999/unavailable", json={"unavailable": True}, headers=hdr(ann)).status_code == 404


def test_us15_mutual_exclusion(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk").json()

    # bought, then unavailable: bought becomes false
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    r = client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))
    assert r.status_code == 200
    assert r.json()["bought"] is False and r.json()["unavailable"] is True

    # bought again: unavailable becomes false
    r = client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    assert r.json()["bought"] is True and r.json()["unavailable"] is False


def test_us15_unavailable_not_merged(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk").json()
    client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))
    # a new request while the item is unavailable creates a new item (201)
    r = add_item(client, ann, lid, name="Milk", quantity=2)
    assert r.status_code == 201
    assert r.json()["id"] != item["id"]


def test_us15_trip_reset_unavailable(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    milk = add_item(client, ann, lid, name="Milk").json()
    bread = add_item(client, ann, lid, name="Bread").json()
    eggs = add_item(client, ann, lid, name="Eggs").json()
    client.put(f"/api/items/{milk['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))
    client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=hdr(ann))

    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann))
    assert trip.status_code == 201
    # all items left in the list have unavailable false
    for item in items_of(client, ann, lid):
        assert item["unavailable"] is False, item["name"]


# ---------------------------------------------------------------------------
# T039 — US-17.1..US-17.5 restore deleted items
# ---------------------------------------------------------------------------


def test_us17_deleted_list(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    milk = add_item(client, bob, lid, name="Milk", note="oat").json()
    comment = client.post(f"/api/items/{milk['id']}/comments", json={"text": "which?"}, headers=hdr(ann))
    assert comment.status_code == 201
    bread = add_item(client, bob, lid, name="Bread").json()

    client.delete(f"/api/items/{milk['id']}", headers=hdr(bob))
    client.delete(f"/api/items/{bread['id']}", headers=hdr(bob))

    # both are in deleted, last deleted first, and not in the items
    deleted = client.get(f"/api/lists/{lid}/deleted", headers=hdr(bob)).json()
    assert [d["name"] for d in deleted] == ["Bread", "Milk"]
    assert all(d["deleted_at"] for d in deleted)
    assert [i["name"] for i in items_of(client, bob, lid)] == []
    summary = client.get(f"/api/lists/{lid}/summary", headers=hdr(bob)).json()
    assert summary["to_buy"] == 0 and summary["unpriced"] == 0

    # changing, bought, commenting, deleting again a deleted item: 404 (US-17.2)
    assert client.patch(f"/api/items/{milk['id']}", json={"quantity": 3}, headers=hdr(bob)).status_code == 404
    assert client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(bob)).status_code == 404
    assert client.post(f"/api/items/{milk['id']}/comments", json={"text": "x"}, headers=hdr(bob)).status_code == 404
    assert client.delete(f"/api/items/{milk['id']}", headers=hdr(bob)).status_code == 404


def test_us17_restore(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    milk = add_item(client, bob, lid, name="Milk", quantity=2, category="Dairy", price=125, unit="l").json()
    client.post(f"/api/items/{milk['id']}/comments", json={"text": "oat?"}, headers=hdr(ann))
    client.delete(f"/api/items/{milk['id']}", headers=hdr(bob))

    r = client.post(f"/api/items/{milk['id']}/restore", headers=hdr(bob))
    assert r.status_code == 200
    restored = r.json()
    assert restored["id"] == milk["id"]
    assert restored["quantity"] == 2
    assert restored["unit"] == "l"
    assert restored["category"] == "Dairy"
    assert restored["price"] == 125
    assert restored["comments"] == 1  # its comments came back
    assert restored["bought"] is False and restored["unavailable"] is False
    assert client.get(f"/api/lists/{lid}/deleted", headers=hdr(bob)).json() == []
    assert [i["id"] for i in items_of(client, bob, lid)] == [milk["id"]]


def test_us17_restore_merge(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    first = add_item(client, bob, lid, name="Milk", quantity=2).json()
    client.delete(f"/api/items/{first['id']}", headers=hdr(bob))
    second = add_item(client, bob, lid, name="Milk", quantity=3).json()

    r = client.post(f"/api/items/{first['id']}/restore", headers=hdr(bob))
    assert r.status_code == 200
    assert r.json()["id"] == second["id"]  # the response is the second item
    assert r.json()["quantity"] == 5
    items = items_of(client, bob, lid)
    assert len(items) == 1 and items[0]["quantity"] == 5
    assert client.get(f"/api/lists/{lid}/deleted", headers=hdr(bob)).json() == []


def test_us17_restore_refusals(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    milk = add_item(client, bob, lid, name="Milk").json()
    client.delete(f"/api/items/{milk['id']}", headers=hdr(bob))

    # the shopper gets 403 restoring Bob's item
    assert client.post(f"/api/items/{milk['id']}/restore", headers=hdr(ann)).status_code == 403
    # restoring an item that is not deleted returns 404
    live = add_item(client, bob, lid, name="Bread").json()
    assert client.post(f"/api/items/{live['id']}/restore", headers=hdr(bob)).status_code == 404
    # in an archived list Bob gets 409
    client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(ann))
    assert client.post(f"/api/items/{milk['id']}/restore", headers=hdr(bob)).status_code == 409


# ---------------------------------------------------------------------------
# T042 — US-20.1..US-20.6 activity
# ---------------------------------------------------------------------------


def _activity(client, user, list_id):
    r = client.get(f"/api/lists/{list_id}/activity", headers=hdr(user))
    assert r.status_code == 200, r.text
    return r.json()


def test_us20_add_delete_restore_sequence(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, bob, lid, name="Milk").json()
    add_item(client, bob, lid, name="Milk")  # merge: also an item_added entry
    client.delete(f"/api/items/{item['id']}", headers=hdr(bob))
    client.post(f"/api/items/{item['id']}/restore", headers=hdr(bob))

    entries = _activity(client, bob, lid)
    assert [(e["action"], e["subject"], e["user_name"]) for e in entries] == [
        ("item_restored", "Milk", "Bob"),
        ("item_deleted", "Milk", "Bob"),
        ("item_added", "Milk", "Bob"),
        ("item_added", "Milk", "Bob"),
        ("member_joined", None, "Bob"),
    ]


def test_us20_flag_transitions(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk").json()

    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))
    client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": False}, headers=hdr(ann))
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.put(f"/api/items/{item['id']}/bought", json={"bought": False}, headers=hdr(ann))
    actions = [e["action"] for e in _activity(client, ann, lid)]
    assert actions == [
        "item_unbought",
        "item_bought",
        "item_available",
        "item_unavailable",
        "item_bought",
        "item_added",
    ]

    # repeating the last request (bought false again) adds nothing
    client.put(f"/api/items/{item['id']}/bought", json={"bought": False}, headers=hdr(ann))
    assert len(_activity(client, ann, lid)) == 6


def test_us20_membership_entries(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    join(client, carl, lid)
    join(client, carl, lid)  # twice: only one entry
    client.post(f"/api/lists/{lid}/leave", headers=hdr(carl))
    client.delete(f"/api/lists/{lid}/members/{bob['id']}", headers=hdr(ann))
    join(client, bob, lid)
    client.put(f"/api/lists/{lid}/owner", json={"user_id": bob["id"]}, headers=hdr(ann))

    entries = _activity(client, ann, lid)
    assert [(e["action"], e["user_name"], e["subject"]) for e in entries] == [
        ("shopper_changed", "Anna", "Bob"),
        ("member_joined", "Bob", None),
        ("member_removed", "Anna", "Bob"),
        ("member_left", "Carl", None),
        ("member_joined", "Carl", None),
        ("member_joined", "Bob", None),
    ]


def test_us20_trip_and_template_entries(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    milk = add_item(client, bob, lid, name="Milk").json()
    eggs = add_item(client, bob, lid, name="Eggs").json()
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.put(f"/api/items/{eggs['id']}/bought", json={"bought": True}, headers=hdr(ann))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()

    client.post(f"/api/trips/{trip['id']}/readd", headers=hdr(bob))
    template = client.post(f"/api/lists/{lid}/templates", json={"name": "Weekly"}, headers=hdr(bob)).json()
    # the re-add put Milk and Eggs back; save a template with one of them
    client.delete(f"/api/items/{[i for i in items_of(client, bob, lid) if i['name'] == 'Eggs'][0]['id']}", headers=hdr(bob))
    client.post(f"/api/lists/{lid}/templates/{template['id']}/use", headers=hdr(bob))
    client.patch(f"/api/lists/{lid}", json={"title": "Weekend"}, headers=hdr(ann))
    client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(ann))
    client.patch(f"/api/lists/{lid}", json={"archived": False}, headers=hdr(ann))

    entries = _activity(client, ann, lid)
    # newest first; re-add and template use log only their own entry (no item_added)
    assert [(e["action"], e["subject"]) for e in entries] == [
        ("list_restored", None),
        ("list_archived", None),
        ("list_renamed", "Weekend"),
        ("template_used", "Weekly"),
        ("item_deleted", "Eggs"),
        ("trip_readded", "Milk, Eggs"),
        ("trip_finished", "Milk, Eggs"),
        ("item_bought", "Eggs"),
        ("item_bought", "Milk"),
        ("item_added", "Eggs"),
        ("item_added", "Milk"),
        ("member_joined", None),
    ]


def test_us20_refused_requests_add_nothing(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    before = len(_activity(client, ann, lid))

    assert add_item(client, carl, lid, name="X").status_code == 403  # refused
    assert add_item(client, ann, lid, name="Milk", quantity=0).status_code == 422  # refused
    assert client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).status_code == 409  # nothing bought
    assert len(_activity(client, ann, lid)) == before
    # a user who has not joined gets 403 from the activity
    assert client.get(f"/api/lists/{lid}/activity", headers=hdr(carl)).status_code == 403


def test_us20_cap_50(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    for n in range(55):
        assert add_item(client, ann, lid, name=f"Item{n}").status_code == 201
    entries = _activity(client, ann, lid)
    assert len(entries) == 50
    assert entries[0]["subject"] == "Item54"  # the last added item first


def test_us20_archived_readable(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    add_item(client, ann, lid, name="Milk")
    client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(ann))
    assert len(_activity(client, ann, lid)) >= 2  # item_added + list_archived


# ---------------------------------------------------------------------------
# T045 — US-07.1..US-07.3 categories
# ---------------------------------------------------------------------------


def test_us07_category_flow(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk").json()
    assert item["category"] == "Other"  # default

    r = add_item(client, ann, lid, name="Butter", category="Dairy")
    assert r.status_code == 201 and r.json()["category"] == "Dairy"

    r = client.patch(f"/api/items/{item['id']}", json={"category": "Bakery"}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["category"] == "Bakery"

    # Fish or dairy (wrong case) -> 422 on adding and on changing
    assert add_item(client, ann, lid, name="X", category="Fish").status_code == 422
    assert add_item(client, ann, lid, name="Y", category="dairy").status_code == 422
    assert client.patch(f"/api/items/{item['id']}", json={"category": "Fish"}, headers=hdr(ann)).status_code == 422
    assert client.patch(f"/api/items/{item['id']}", json={"category": "dairy"}, headers=hdr(ann)).status_code == 422


def test_us07_trip_keeps_category(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk", category="Dairy").json()
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()
    assert trip["items"][0]["category"] == "Dairy"

    r = client.post(f"/api/trips/{trip['id']}/readd", headers=hdr(ann))
    assert r.status_code == 200
    assert r.json()[0]["category"] == "Dairy"


def test_us07_merge_keeps_category(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    add_item(client, ann, lid, name="Milk", category="Other")
    r = add_item(client, ann, lid, name="Milk", category="Dairy")
    assert r.status_code == 200  # merged
    assert r.json()["category"] == "Other"  # the existing item keeps its category


# ---------------------------------------------------------------------------
# T048 — US-08.1..US-08.4 prices, summary, budget, trip total (+ US-15.3)
# ---------------------------------------------------------------------------


def test_us08_price_flow(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk").json()
    assert item["price"] is None  # default

    r = add_item(client, ann, lid, name="Bread", price=125)
    assert r.status_code == 201 and r.json()["price"] == 125

    r = client.patch(f"/api/items/{item['id']}", json={"price": 250}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["price"] == 250
    r = client.patch(f"/api/items/{item['id']}", json={"price": None}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["price"] is None

    for bad in (-1, 100001, 1.5, "abc"):
        assert add_item(client, ann, lid, name="X", price=bad).status_code == 422, bad
        assert client.patch(f"/api/items/{item['id']}", json={"price": bad}, headers=hdr(ann)).status_code == 422, bad


def test_us08_summary_matrix(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    add_item(client, ann, lid, name="Milk", quantity=2, price=125)  # to buy
    bread = add_item(client, ann, lid, name="Bread", price=200).json()  # bought
    add_item(client, ann, lid, name="Eggs")  # unpriced
    client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=hdr(ann))

    s = client.get(f"/api/lists/{lid}/summary", headers=hdr(ann)).json()
    assert s == {"to_buy": 250, "bought": 200, "unpriced": 1, "urgent": 0, "budget": None, "over_budget": False}


def test_us15_3_summary_excludes_unavailable(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    add_item(client, ann, lid, name="Milk", quantity=2, price=125)  # to buy
    bread = add_item(client, ann, lid, name="Bread", price=200).json()  # unavailable
    eggs = add_item(client, ann, lid, name="Eggs").json()  # unavailable, unpriced
    client.put(f"/api/items/{bread['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))
    client.put(f"/api/items/{eggs['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))

    s = client.get(f"/api/lists/{lid}/summary", headers=hdr(ann)).json()
    assert s["to_buy"] == 250
    assert s["bought"] == 0
    assert s["unpriced"] == 0


def test_us08_over_budget(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    add_item(client, ann, lid, name="Milk", quantity=2, price=125)  # to_buy 250
    bread = add_item(client, ann, lid, name="Bread", price=200).json()
    client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=hdr(ann))  # bought 200

    r = client.patch(f"/api/lists/{lid}", json={"budget": 400}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["budget"] == 400
    s = client.get(f"/api/lists/{lid}/summary", headers=hdr(ann)).json()
    assert s["over_budget"] is True  # 250 + 200 = 450 > 400

    r = client.patch(f"/api/lists/{lid}", json={"budget": None}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["budget"] is None
    s = client.get(f"/api/lists/{lid}/summary", headers=hdr(ann)).json()
    assert s["over_budget"] is False

    # a member gets 403; a budget of 0 returns 422
    assert client.patch(f"/api/lists/{lid}", json={"budget": 400}, headers=hdr(bob)).status_code == 403
    assert client.patch(f"/api/lists/{lid}", json={"budget": 0}, headers=hdr(ann)).status_code == 422


def test_us08_trip_total(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    milk = add_item(client, ann, lid, name="Milk", quantity=2, price=125).json()
    bread = add_item(client, ann, lid, name="Bread", price=200).json()  # unpriced? no: 200
    client.put(f"/api/items/{milk['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.put(f"/api/items/{bread['id']}/bought", json={"bought": True}, headers=hdr(ann))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()
    assert trip["total"] == 2 * 125 + 200  # 450
    prices = {i["name"]: i["price"] for i in trip["items"]}
    assert prices == {"Milk": 125, "Bread": 200}


# ---------------------------------------------------------------------------
# T051 — US-11.1..US-11.3 often bought
# ---------------------------------------------------------------------------


def _trip_with(client, ann, lid, *names):
    """Buy the given item names (adding them if needed) and finish a trip."""
    for name in names:
        items = [i for i in items_of(client, ann, lid) if i["name"].lower() == name.lower()]
        if not items:
            items = [add_item(client, ann, lid, name=name).json()]
        for item in items:
            client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    r = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann))
    assert r.status_code == 201, r.text
    return r.json()


def test_us11_frequent_ranking(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)

    _trip_with(client, ann, lid, "Milk", "Bread", "Eggs")
    _trip_with(client, ann, lid, "milk", "Bread")  # Milk spelled differently
    _trip_with(client, ann, lid, "Milk")

    entries = client.get(f"/api/lists/{lid}/frequent", headers=hdr(bob)).json()
    assert [e["name"] for e in entries] == ["Milk", "Bread", "Eggs"]
    milk = entries[0]
    assert milk["trips"] == 3
    assert milk["quantity"] == 3  # one per trip
    assert entries[1]["trips"] == 2
    assert entries[2]["trips"] == 1


def test_us11_frequent_newest_spelling(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    _trip_with(client, ann, lid, "Milk")
    _trip_with(client, ann, lid, "MILK")
    entries = client.get(f"/api/lists/{lid}/frequent", headers=hdr(ann)).json()
    assert entries[0]["name"] == "MILK"  # the newest trip's spelling


def test_us11_frequent_cap_and_ties(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    # six items each in one trip: cap is 5, ties broken by quantity then name
    _trip_with(client, ann, lid, "A", "B", "C", "D", "E", "F")
    entries = client.get(f"/api/lists/{lid}/frequent", headers=hdr(ann)).json()
    assert len(entries) == 5
    assert [e["name"] for e in entries] == ["A", "B", "C", "D", "E"]

    # equal trips: the larger quantity comes first
    lid2 = make_list(client, ann, "Two")["id"]
    item1 = add_item(client, ann, lid2, name="Small", quantity=1).json()
    item2 = add_item(client, ann, lid2, name="Big", quantity=9).json()
    client.put(f"/api/items/{item1['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.put(f"/api/items/{item2['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.post(f"/api/lists/{lid2}/trips", headers=hdr(ann))
    entries = client.get(f"/api/lists/{lid2}/frequent", headers=hdr(ann)).json()
    assert [e["name"] for e in entries] == ["Big", "Small"]


def test_us11_frequent_empty_and_access(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    assert client.get(f"/api/lists/{lid}/frequent", headers=hdr(ann)).json() == []
    assert client.get(f"/api/lists/{lid}/frequent", headers=hdr(bob)).status_code == 403


# ---------------------------------------------------------------------------
# T054 — US-14.1..US-14.4 units
# ---------------------------------------------------------------------------


def test_us14_unit_flow(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk").json()
    assert item["unit"] == "pcs"  # default

    r = add_item(client, ann, lid, name="Milk2", unit="kg")
    assert r.status_code == 201 and r.json()["unit"] == "kg"

    r = client.patch(f"/api/items/{item['id']}", json={"unit": "pack"}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["unit"] == "pack"

    # g or KG (wrong case) -> 422 on adding and on changing
    assert add_item(client, ann, lid, name="X", unit="g").status_code == 422
    assert add_item(client, ann, lid, name="Y", unit="KG").status_code == 422
    assert client.patch(f"/api/items/{item['id']}", json={"unit": "g"}, headers=hdr(ann)).status_code == 422
    assert client.patch(f"/api/items/{item['id']}", json={"unit": "KG"}, headers=hdr(ann)).status_code == 422


def test_us14_merge_needs_same_unit(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    first = add_item(client, ann, lid, name="Milk", quantity=2, unit="l").json()
    # same name, other unit: a new item
    assert add_item(client, ann, lid, name="Milk", unit="pcs").status_code == 201
    # same unit: merged
    r = add_item(client, ann, lid, name="Milk", quantity=3, unit="l")
    assert r.status_code == 200 and r.json()["id"] == first["id"] and r.json()["quantity"] == 5


def test_us14_trip_units(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    flour_kg = add_item(client, ann, lid, name="Flour", quantity=2, unit="kg").json()
    client.put(f"/api/items/{flour_kg['id']}/bought", json={"bought": True}, headers=hdr(ann))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()
    assert trip["items"][0]["unit"] == "kg"

    # the user has Flour x1 in kg and Flour x1 in pcs
    add_item(client, ann, lid, name="Flour", quantity=1, unit="kg")
    add_item(client, ann, lid, name="Flour", quantity=1, unit="pcs")
    r = client.post(f"/api/trips/{trip['id']}/readd", headers=hdr(ann))
    quantities = {(i["name"], i["unit"]): i["quantity"] for i in r.json()}
    assert quantities == {("Flour", "kg"): 3, ("Flour", "pcs"): 1}


def test_us14_frequent_units(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    _trip_with(client, ann, lid, "Flour")  # pcs trip 1
    # a kg trip: add Flour in kg and buy it
    flour = add_item(client, ann, lid, name="Flour", unit="kg").json()
    client.put(f"/api/items/{flour['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.post(f"/api/lists/{lid}/trips", headers=hdr(ann))
    _trip_with(client, ann, lid, "Flour")  # pcs trip 2

    entries = client.get(f"/api/lists/{lid}/frequent", headers=hdr(ann)).json()
    flour_entries = [e for e in entries if e["name"].lower() == "flour"]
    assert len(flour_entries) == 2
    assert flour_entries[0]["unit"] == "pcs" and flour_entries[0]["trips"] == 2
    assert flour_entries[1]["unit"] == "kg" and flour_entries[1]["trips"] == 1


# ---------------------------------------------------------------------------
# T057 — US-16.1..US-16.4 comments on items
# ---------------------------------------------------------------------------


def test_us16_comment_flow(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, ann, lid, name="Milk").json()
    assert item["comments"] == 0  # a new item has 0

    r = client.post(f"/api/items/{item['id']}/comments", json={"text": "  which one?  "}, headers=hdr(bob))
    assert r.status_code == 201
    comment = r.json()
    assert comment["text"] == "which one?"
    assert comment["author_id"] == bob["id"]
    assert comment["author_name"] == "Bob"
    assert comment["created_at"]

    # empty text or one longer than 300 characters: 422
    assert client.post(f"/api/items/{item['id']}/comments", json={"text": "   "}, headers=hdr(bob)).status_code == 422
    assert client.post(f"/api/items/{item['id']}/comments", json={"text": "x" * 301}, headers=hdr(bob)).status_code == 422

    client.post(f"/api/items/{item['id']}/comments", json={"text": "the oaty one"}, headers=hdr(ann))
    comments = client.get(f"/api/items/{item['id']}/comments", headers=hdr(bob)).json()
    assert [c["text"] for c in comments] == ["which one?", "the oaty one"]  # oldest first
    assert items_of(client, ann, lid)[0]["comments"] == 2


def test_us16_comment_access(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    carl = register(client, "Carl")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, ann, lid, name="Milk").json()

    # a user who has not joined: 403 for reading and writing
    assert client.get(f"/api/items/{item['id']}/comments", headers=hdr(carl)).status_code == 403
    assert client.post(f"/api/items/{item['id']}/comments", json={"text": "x"}, headers=hdr(carl)).status_code == 403
    # unknown item: 404
    assert client.get("/api/items/999999/comments", headers=hdr(ann)).status_code == 404
    assert client.post("/api/items/999999/comments", json={"text": "x"}, headers=hdr(ann)).status_code == 404

    # in an archived list writing returns 409 and reading works
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.post(f"/api/items/{item['id']}/comments", json={"text": "before"}, headers=hdr(bob))
    client.patch(f"/api/lists/{lid}", json={"archived": True}, headers=hdr(ann))
    assert client.post(f"/api/items/{item['id']}/comments", json={"text": "after"}, headers=hdr(bob)).status_code == 409
    assert len(client.get(f"/api/items/{item['id']}/comments", headers=hdr(bob)).json()) == 1


def test_us16_trip_snapshot(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, ann, lid, name="Milk").json()
    client.post(f"/api/items/{item['id']}/comments", json={"text": "first"}, headers=hdr(bob))
    client.post(f"/api/items/{item['id']}/comments", json={"text": "second"}, headers=hdr(ann))
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))

    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()
    comments = trip["items"][0]["comments"]
    assert comments == [
        {"text": "first", "author_name": "Bob"},
        {"text": "second", "author_name": "Anna"},
    ]  # both comments, text and author name, oldest first


# ---------------------------------------------------------------------------
# T060 — US-18.1..US-18.4 templates
# ---------------------------------------------------------------------------


def test_us18_save_template(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    add_item(client, bob, lid, name="Milk", quantity=2, unit="l", price=125, category="Dairy", note="oat")
    bought = add_item(client, ann, lid, name="Bread").json()
    client.put(f"/api/items/{bought['id']}/bought", json={"bought": True}, headers=hdr(ann))
    unavailable = add_item(client, ann, lid, name="Eggs").json()
    client.put(f"/api/items/{unavailable['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))

    r = client.post(f"/api/lists/{lid}/templates", json={"name": "  Weekly  "}, headers=hdr(bob))
    assert r.status_code == 201
    template = r.json()
    assert template["name"] == "Weekly"  # trimmed
    # only the still-to-buy item, with all its fields
    assert template["items"] == [
        {"name": "Milk", "quantity": 2, "unit": "l", "note": "oat", "category": "Dairy", "price": 125}
    ]

    # an empty name returns 422
    assert client.post(f"/api/lists/{lid}/templates", json={"name": "  "}, headers=hdr(bob)).status_code == 422

    # saving a list with nothing to buy returns 409
    empty = make_list(client, ann, "Empty")["id"]
    assert client.post(f"/api/lists/{empty}/templates", json={"name": "X"}, headers=hdr(ann)).status_code == 409

    # a user who has not joined gets 403
    carl = register(client, "Carl")
    assert client.post(f"/api/lists/{lid}/templates", json={"name": "X"}, headers=hdr(carl)).status_code == 403


def test_us18_privacy(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    add_item(client, bob, lid, name="Milk")
    template = client.post(f"/api/lists/{lid}/templates", json={"name": "Weekly"}, headers=hdr(bob)).json()

    # GET /api/templates returns Bob's templates to Bob and none to Anna
    assert [t["id"] for t in client.get("/api/templates", headers=hdr(bob)).json()] == [template["id"]]
    assert client.get("/api/templates", headers=hdr(ann)).json() == []

    # using or deleting Anna's... Bob's template as Anna returns 404
    assert client.post(f"/api/lists/{lid}/templates/{template['id']}/use", headers=hdr(ann)).status_code == 404
    assert client.delete(f"/api/templates/{template['id']}", headers=hdr(ann)).status_code == 404
    # unknown template: 404
    assert client.delete("/api/templates/999999", headers=hdr(bob)).status_code == 404


def test_us18_use_template(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    src = make_list(client, ann, "Src")["id"]
    dst = make_list(client, ann, "Dst")["id"]
    join(client, bob, src)
    join(client, bob, dst)
    add_item(client, bob, src, name="Milk", quantity=2, unit="l", price=125, category="Dairy", note="oat")
    add_item(client, bob, src, name="Bread", quantity=1, price=300)
    template = client.post(f"/api/lists/{src}/templates", json={"name": "Weekly"}, headers=hdr(bob)).json()

    # Bob already has Milk x1 in the same unit in dst (without a price)
    add_item(client, bob, dst, name="Milk", quantity=1, unit="l")

    r = client.post(f"/api/lists/{dst}/templates/{template['id']}/use", headers=hdr(bob))
    assert r.status_code == 200
    by_name = {(i["name"], i["unit"]): i for i in r.json()}
    assert by_name[("Milk", "l")]["quantity"] == 3  # merged: 2 into 1
    assert by_name[("Milk", "l")]["author_id"] == bob["id"]  # current user as author
    assert by_name[("Milk", "l")]["price"] is None  # a merge keeps the existing item's price
    assert by_name[("Milk", "l")]["category"] == "Other"  # a merge keeps the existing item's category
    assert by_name[("Milk", "l")]["note"] is None  # a merge keeps the existing item's note
    assert by_name[("Bread", "pcs")]["quantity"] == 1
    assert by_name[("Bread", "pcs")]["price"] == 300  # a new item takes the template's price

    # an archived list returns 409 on use
    client.patch(f"/api/lists/{dst}", json={"archived": True}, headers=hdr(ann))
    assert client.post(f"/api/lists/{dst}/templates/{template['id']}/use", headers=hdr(bob)).status_code == 409

    # a deleted template is gone
    client.patch(f"/api/lists/{dst}", json={"archived": False}, headers=hdr(ann))
    assert client.delete(f"/api/templates/{template['id']}", headers=hdr(bob)).status_code == 204
    assert client.get("/api/templates", headers=hdr(bob)).json() == []


# ---------------------------------------------------------------------------
# T063 — US-19.1..US-19.3 urgent items
# ---------------------------------------------------------------------------


def test_us19_urgent_flow(client):
    ann = register(client, "Anna")
    bob = register(client, "Bob")
    lid = make_list(client, ann)["id"]
    join(client, bob, lid)
    item = add_item(client, ann, lid, name="Milk").json()
    assert item["urgent"] is False  # default

    r = add_item(client, ann, lid, name="Bread", urgent=True)
    assert r.status_code == 201 and r.json()["urgent"] is True

    # the author changes it with PATCH
    r = client.patch(f"/api/items/{item['id']}", json={"urgent": True}, headers=hdr(ann))
    assert r.status_code == 200 and r.json()["urgent"] is True

    # "maybe" or null -> 422; someone else gets 403
    assert add_item(client, ann, lid, name="X", urgent="maybe").status_code == 422
    assert add_item(client, ann, lid, name="Y", urgent=None).status_code == 422
    assert client.patch(f"/api/items/{item['id']}", json={"urgent": "maybe"}, headers=hdr(ann)).status_code == 422
    assert client.patch(f"/api/items/{item['id']}", json={"urgent": None}, headers=hdr(ann)).status_code == 422
    assert client.patch(f"/api/items/{item['id']}", json={"urgent": False}, headers=hdr(bob)).status_code == 403


def test_us19_merge_or_rule(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    # urgent into plain stays urgent
    plain = add_item(client, ann, lid, name="Milk").json()
    r = add_item(client, ann, lid, name="Milk", urgent=True)
    assert r.status_code == 200 and r.json()["urgent"] is True and r.json()["id"] == plain["id"]
    # plain into urgent stays urgent
    r = add_item(client, ann, lid, name="Milk", quantity=1)
    assert r.status_code == 200 and r.json()["urgent"] is True


def test_us19_restore_urgent(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    urgent_bread = add_item(client, ann, lid, name="Bread", urgent=True).json()
    client.delete(f"/api/items/{urgent_bread['id']}", headers=hdr(ann))
    plain = add_item(client, ann, lid, name="Bread").json()
    assert plain["urgent"] is False

    r = client.post(f"/api/items/{urgent_bread['id']}/restore", headers=hdr(ann))
    assert r.status_code == 200
    assert r.json()["urgent"] is True  # restoring an urgent Bread into a plain one makes it urgent


def test_us19_trip_and_summary_urgent(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    urgent = add_item(client, ann, lid, name="Milk", urgent=True).json()
    bought = add_item(client, ann, lid, name="Bread").json()
    unavailable = add_item(client, ann, lid, name="Eggs", urgent=True).json()
    add_item(client, ann, lid, name="Butter")
    client.put(f"/api/items/{bought['id']}/bought", json={"bought": True}, headers=hdr(ann))
    client.put(f"/api/items/{unavailable['id']}/unavailable", json={"unavailable": True}, headers=hdr(ann))

    s = client.get(f"/api/lists/{lid}/summary", headers=hdr(ann)).json()
    assert s["urgent"] == 1  # only the urgent to-buy item counts

    # re-adding a trip with an urgent item gives an item that is not urgent
    client.put(f"/api/items/{urgent['id']}/bought", json={"bought": True}, headers=hdr(ann))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()
    r = client.post(f"/api/trips/{trip['id']}/readd", headers=hdr(ann))
    milk = [i for i in r.json() if i["name"] == "Milk"][0]
    assert milk["urgent"] is False


# ---------------------------------------------------------------------------
# SC-005 — access matrix: 401 without/wrong token, 403 for non-joined users
# ---------------------------------------------------------------------------


def test_sc005_401_every_endpoint(client):
    ann = register(client, "Anna")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk").json()
    client.put(f"/api/items/{item['id']}/bought", json={"bought": True}, headers=hdr(ann))
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann)).json()
    add_item(client, ann, lid, name="Bread")  # something left to buy for the template
    template = client.post(f"/api/lists/{lid}/templates", json={"name": "T"}, headers=hdr(ann)).json()

    wrong = {"Authorization": "Bearer nope"}
    get_paths = [
        "/api/me", "/api/lists", f"/api/lists/{lid}", f"/api/lists/{lid}/items",
        f"/api/lists/{lid}/deleted", f"/api/lists/{lid}/trips", f"/api/lists/{lid}/summary",
        f"/api/lists/{lid}/frequent", f"/api/lists/{lid}/activity", "/api/templates",
        f"/api/items/{item['id']}/comments",
    ]
    for path in get_paths:
        assert client.get(path).status_code == 401, path
        assert client.get(path, headers=wrong).status_code == 401, path
    post_paths = [
        (f"/api/lists/{lid}/join", None), (f"/api/lists/{lid}/items", {"name": "X"}),
        (f"/api/lists/{lid}/trips", None), (f"/api/trips/{trip['id']}/readd", None),
        (f"/api/items/{item['id']}/restore", None),
        (f"/api/items/{item['id']}/comments", {"text": "x"}),
        (f"/api/lists/{lid}/templates", {"name": "T"}),
        (f"/api/lists/{lid}/templates/{template['id']}/use", None),
        (f"/api/lists/{lid}/leave", None),
    ]
    for path, body in post_paths:
        assert client.post(path, json=body or {}).status_code == 401, path
        assert client.post(path, json=body or {}, headers=wrong).status_code == 401, path
    assert client.patch(f"/api/lists/{lid}", json={"title": "X"}).status_code == 401
    assert client.patch(f"/api/items/{item['id']}", json={"quantity": 2}).status_code == 401
    assert client.put(f"/api/items/{item['id']}/bought", json={"bought": False}).status_code == 401
    assert client.put(f"/api/items/{item['id']}/unavailable", json={"unavailable": False}).status_code == 401
    assert client.put(f"/api/lists/{lid}/owner", json={"user_id": 1}).status_code == 401
    assert client.put(f"/api/lists/{lid}/members/1/role", json={"role": "helper"}).status_code == 401
    assert client.delete(f"/api/lists/{lid}/members/1").status_code == 401
    assert client.delete(f"/api/items/{item['id']}").status_code == 401
    assert client.delete(f"/api/templates/{template['id']}").status_code == 401
    # POST /api/users needs no token
    assert client.post("/api/users", json={"name": "Fresh"}).status_code == 201


def test_sc005_403_non_joined(client):
    ann = register(client, "Anna")
    outsider = register(client, "Outsider")
    lid = make_list(client, ann)["id"]
    item = add_item(client, ann, lid, name="Milk").json()
    trip = client.post(f"/api/lists/{lid}/trips", headers=hdr(ann))  # 409: nothing bought
    o = hdr(outsider)

    assert client.get(f"/api/lists/{lid}", headers=o).status_code == 403
    assert client.get(f"/api/lists/{lid}/items", headers=o).status_code == 403
    assert client.get(f"/api/lists/{lid}/deleted", headers=o).status_code == 403
    assert client.get(f"/api/lists/{lid}/trips", headers=o).status_code == 403
    assert client.get(f"/api/lists/{lid}/summary", headers=o).status_code == 403
    assert client.get(f"/api/lists/{lid}/frequent", headers=o).status_code == 403
    assert client.get(f"/api/lists/{lid}/activity", headers=o).status_code == 403
    assert client.get(f"/api/items/{item['id']}/comments", headers=o).status_code == 403
    assert client.post(f"/api/lists/{lid}/items", json={"name": "X"}, headers=o).status_code == 403
    assert client.post(f"/api/items/{item['id']}/comments", json={"text": "x"}, headers=o).status_code == 403
    assert client.patch(f"/api/items/{item['id']}", json={"quantity": 2}, headers=o).status_code == 403
    assert client.delete(f"/api/items/{item['id']}", headers=o).status_code == 403
    assert client.put(f"/api/items/{item['id']}/bought", json={"bought": False}, headers=o).status_code == 403

    # joining is allowed for everyone; then the outsider may read and add
    assert client.post(f"/api/lists/{lid}/join", headers=o).status_code == 200
    assert client.get(f"/api/lists/{lid}/items", headers=o).status_code == 200
    assert client.post(f"/api/lists/{lid}/items", json={"name": "X"}, headers=o).status_code == 201
