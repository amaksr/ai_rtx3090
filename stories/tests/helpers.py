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
        "Category": "Категория",
        "Show category": "Показать категорию",
        "All categories": "Все категории",
        "Produce": "Овощи и фрукты",
        "Dairy": "Молочное",
        "Bakery": "Выпечка",
        "Meat": "Мясо",
        "Household": "Хозтовары",
        "Other": "Другое",
        "Price": "Цена",
        "Total:": "Итого:",
        "Budget": "Бюджет",
        "Save budget": "Сохранить бюджет",
        "Over budget": "Бюджет превышен",
        "Members": "Участники",
        "(shopper)": "(шоппер)",
        "Remove": "Исключить",
        "Make shopper": "Сделать шоппером",
        "Leave list": "Выйти из списка",
        "New title": "Новое название",
        "Rename": "Переименовать",
        "Often bought": "Часто покупаем",
        "Add to list": "В список",
        "Archived lists": "Архив списков",
        "Archive list": "В архив",
        "Restore list": "Вернуть из архива",
        "This list is archived.": "Список в архиве.",
        "(helper)": "(помощник)",
        "Make helper": "Сделать помощником",
        "Make member": "Сделать участником",
        "Unit": "Единица",
        "pcs": "шт",
        "kg": "кг",
        "l": "л",
        "pack": "уп",
        "Not available": "Нет в наличии",
        "Back to list": "Вернуть в список",
        "Comments": "Комментарии",
        "Comment": "Комментарий",
        "Send": "Отправить",
        "Recently deleted": "Недавно удалённые",
        "Restore": "Восстановить",
        "Templates": "Шаблоны",
        "Template name": "Название шаблона",
        "Save as template": "Сохранить как шаблон",
        "Use": "Применить",
        "Delete template": "Удалить шаблон",
        "Urgent": "Срочно",
        "Mark as urgent": "Отметить срочным",
        "Not urgent": "Не срочно",
        "Activity": "Журнал",
        "added": "добавление",
        "deleted": "удаление",
    },
}


def t(label):
    return LABELS[LANG].get(label, label)


def _ru_plural(n, one, few, many):
    if n % 10 == 1 and n % 100 != 11:
        return one
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return few
    return many


def items_count(n):
    if LANG == "ru":
        return f"{n} {_ru_plural(n, 'товар', 'товара', 'товаров')}"
    return f"{n} item" if n == 1 else f"{n} items"


def trips_count(n):
    if LANG == "ru":
        return f"{n} {_ru_plural(n, 'поход', 'похода', 'походов')}"
    return f"{n} trip" if n == 1 else f"{n} trips"


def comments_count(n):
    if LANG == "ru":
        return f"{n} {_ru_plural(n, 'комментарий', 'комментария', 'комментариев')}"
    return f"{n} comment" if n == 1 else f"{n} comments"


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


def set_unavailable(user, item_id, unavailable=True):
    r = user.client.put(f"/api/items/{item_id}/unavailable", json={"unavailable": unavailable})
    assert r.status_code == 200, r.text
    return r.json()


def set_role(user, list_id, user_id, role):
    r = user.client.put(f"/api/lists/{list_id}/members/{user_id}/role", json={"role": role})
    assert r.status_code == 200, r.text
    return r.json()


def add_comment(user, item_id, text):
    r = user.client.post(f"/api/items/{item_id}/comments", json={"text": text})
    assert r.status_code == 201, r.text
    return r.json()


def delete_item(user, item_id):
    r = user.client.delete(f"/api/items/{item_id}")
    assert r.status_code == 204, r.text


def deleted_items(user, list_id):
    r = user.client.get(f"/api/lists/{list_id}/deleted")
    assert r.status_code == 200, r.text
    return r.json()


def restore(user, item_id):
    r = user.client.post(f"/api/items/{item_id}/restore")
    assert r.status_code == 200, r.text
    return r.json()


def save_template(user, list_id, name):
    r = user.client.post(f"/api/lists/{list_id}/templates", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def use_template(user, list_id, template_id):
    r = user.client.post(f"/api/lists/{list_id}/templates/{template_id}/use")
    assert r.status_code == 200, r.text
    return r.json()


def readd(user, trip_id):
    r = user.client.post(f"/api/trips/{trip_id}/readd")
    assert r.status_code == 200, r.text
    return r.json()


def summary(user, list_id):
    r = user.client.get(f"/api/lists/{list_id}/summary")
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


def get_list(user, list_id):
    r = user.client.get(f"/api/lists/{list_id}")
    assert r.status_code == 200, r.text
    return r.json()


def update_list(user, list_id, **fields):
    r = user.client.patch(f"/api/lists/{list_id}", json=fields)
    assert r.status_code == 200, r.text
    return r.json()


def shop(family, *names):
    """Bob adds the items, Anna buys them and finishes a trip. A name may be a (name, quantity) pair."""
    for entry in names:
        name, quantity = entry if isinstance(entry, tuple) else (entry, 1)
        item = add_item(family.bob, family.list_id, name, quantity=quantity)
        set_bought(family.anna, item["id"])
    return finish_trip(family.anna, family.list_id)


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
    """A form field by its label. A <select> inside its <label> is found by role: there
    get_by_label sees the options as a part of the label text."""
    return scope.get_by_label(t(label), exact=True).or_(
        scope.get_by_role("combobox", name=t(label), exact=True))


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


def members_list(page):
    return named_list(page, "Members")


def often_bought(page):
    return named_list(page, "Often bought")


def archived_lists(page):
    return named_list(page, "Archived lists")


def not_available(page):
    return named_list(page, "Not available")


def recently_deleted(page):
    return named_list(page, "Recently deleted")


def templates_list(page):
    return named_list(page, "Templates")


def activity_list(page):
    return named_list(page, "Activity")


def page_text(page):
    return page.locator("body")


def selected_text(select):
    """The visible text of the selected option of a <select>."""
    return select.evaluate("s => s.options[s.selectedIndex].text")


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


def _my_lists_on_screen(page):
    """By count, not visibility: an empty list has no height, so Playwright never
    calls it visible. A list on a hidden screen has no role and is not counted."""
    try:
        expect(my_lists(page)).to_have_count(1, timeout=3000)
        return True
    except AssertionError:
        return False


def show_my_lists(page):
    """Get "My lists" on screen. Call it after the action is saved on the server.

    The stories do not say whether "My lists" stays next to the open list or is a
    screen of its own, nor which screen a reload leads to; any of these is fine.
    If "My lists" is on screen, the page stays as it is and must have updated itself.
    Otherwise open the app as on a first visit: only the token is kept.
    """
    if _my_lists_on_screen(page):
        return
    origin = page.evaluate("""() => {
        const token = localStorage.getItem('shopping_token');
        localStorage.clear();
        sessionStorage.clear();
        if (token) localStorage.setItem('shopping_token', token);
        return location.origin;
    }""")
    page.goto(origin)


def reload_list(page, title="Family"):
    """Reload the page and get to the open list: some UIs open it again themselves."""
    page.reload()
    if _my_lists_on_screen(page):
        open_list(page, title)
    else:
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()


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
