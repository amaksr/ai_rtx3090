"""Shared steps for acceptance tests."""

import json
import time

from playwright.sync_api import expect

# UI labels as written in stories/en; stories/ru uses the translations below.
LANG = "en"
LABELS = {
    "en": {},
    "ru": {
        "Your name": "Ваше имя",
        "Start": "Начать",
        "List title": "Название списка",
        "Create list": "Создать список",
        "List ID": "ID списка",
        "Join list": "Присоединиться",
        "My lists": "Мои списки",
        "Open": "Открыть",
        "Item name": "Товар",
        "Quantity": "Количество",
        "Note": "Заметка",
        "Add": "Добавить",
        "To buy": "Купить",
        "Bought": "Куплено",
        "Increase quantity": "Увеличить количество",
        "Decrease quantity": "Уменьшить количество",
        "Delete": "Удалить",
        "Finish shopping": "Завершить покупки",
        "History": "История",
        "Add all again": "Добавить снова",
    },
}


def t(label):
    return LABELS[LANG].get(label, label)


def items_count(n):
    if LANG == "ru":
        if n % 10 == 1 and n % 100 != 11:
            word = "товар"
        elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
            word = "товара"
        else:
            word = "товаров"
        return f"{n} {word}"
    return f"{n} item" if n == 1 else f"{n} items"


# API steps. `user` is a conftest.User.

def create_list(user, title):
    r = user.client.post("/api/lists", json={"title": title})
    assert r.status_code == 201, r.text
    return r.json()


def join(user, list_id):
    r = user.client.post(f"/api/lists/{list_id}/join")
    assert r.status_code == 200, r.text
    return r.json()


def add_item(user, list_id, name, **fields):
    r = user.client.post(f"/api/lists/{list_id}/items", json={"name": name, **fields})
    assert r.status_code == 201, r.text
    return r.json()


def items(user, list_id):
    r = user.client.get(f"/api/lists/{list_id}/items")
    assert r.status_code == 200, r.text
    return r.json()


def item_named(user, list_id, name):
    found = [i for i in items(user, list_id) if i["name"] == name]
    assert len(found) == 1, f"expected one {name!r}, got {found}"
    return found[0]


def set_bought(user, item_id, bought=True):
    r = user.client.put(f"/api/items/{item_id}/bought", json={"bought": bought})
    assert r.status_code == 200, r.text
    return r.json()


def finish_trip(user, list_id):
    r = user.client.post(f"/api/lists/{list_id}/trips")
    assert r.status_code == 201, r.text
    return r.json()


def trips(user, list_id):
    r = user.client.get(f"/api/lists/{list_id}/trips")
    assert r.status_code == 200, r.text
    return r.json()


def eventually(check, timeout=5.0):
    """Retry check() until it stops raising AssertionError: the UI may save after it renders."""
    deadline = time.time() + timeout
    while True:
        try:
            return check()
        except AssertionError:
            if time.time() > deadline:
                raise
            time.sleep(0.1)


# UI steps

def field(scope, label):
    return scope.get_by_label(t(label), exact=True)


def button(scope, name):
    return scope.get_by_role("button", name=t(name), exact=True)


def named_list(page, name):
    return page.get_by_role("list", name=t(name), exact=True)


def my_lists(page):
    return named_list(page, "My lists")


def to_buy(page):
    return named_list(page, "To buy")


def bought_list(page):
    return named_list(page, "Bought")


def history(page):
    return named_list(page, "History")


def row(list_locator, text):
    return list_locator.get_by_role("listitem").filter(has_text=text)


def sign_in(page, server, user):
    """Open the app as `user` by putting the user's token where the UI keeps it."""
    page.add_init_script(f"localStorage.setItem('shopping_token', {json.dumps(user.token)})")
    page.goto(server.url)


def open_list(page, title):
    button(row(my_lists(page), title), "Open").click()
    expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()


def open_as(page, server, user, title="Family"):
    sign_in(page, server, user)
    open_list(page, title)


def reload_list(page, title="Family"):
    page.reload()
    open_list(page, title)


def add_via_form(page, name, quantity=None, note=None):
    field(page, "Item name").fill(name)
    if quantity is not None:
        field(page, "Quantity").fill(str(quantity))
    if note is not None:
        field(page, "Note").fill(note)
    button(page, "Add").click()


def mark_page(page):
    """Set a marker that a full page reload would erase."""
    page.evaluate("window.__noReload = true")


def assert_not_reloaded(page):
    assert page.evaluate("window.__noReload === true"), "page was reloaded"
