"""Shared helpers for the UI acceptance tests (pytest-playwright)."""

import uuid

# set by the base_url fixture in conftest.py so secondary browser contexts work too
BASE_URL = None


def unique(prefix="x"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def register(page, name):
    """Sign in from the signed-out view; lands on the home view."""
    page.goto((BASE_URL or "") + "/")
    page.get_by_label("Your name").fill(name)
    page.get_by_role("button", name="Start", exact=True).click()
    page.get_by_role("heading", name=name).wait_for()


def create_list(page, title):
    page.get_by_label("List title").fill(title)
    page.get_by_role("button", name="Create list").click()


def open_list(page, title):
    page.get_by_role("listitem").filter(has_text=title).get_by_role(
        "button", name="Open"
    ).click()
    page.get_by_role("heading", name=title).wait_for()


def list_id_of(page, title):
    """Open the list and return its ID text."""
    open_list(page, title)
    return page.locator(".list-id").inner_text()


def join_list(page, list_id):
    page.get_by_label("List ID").fill(list_id)
    page.get_by_role("button", name="Join list").click()


def add_item(page, name, quantity=None, note=None, category=None, unit=None, price=None):
    # a re-render from a previous action can replace the fields; re-fill if the
    # value was lost
    def fill(label, value, exact=False):
        field = page.get_by_label(label, exact=exact)
        field.fill(value)
        if field.input_value() != value:
            field.fill(value)

    fill("Item name", name)
    if quantity is not None:
        fill("Quantity", str(quantity))
    if note is not None:
        fill("Note", note)
    if category is not None:
        page.get_by_label("Category", exact=True).select_option(category)
    if unit is not None:
        page.get_by_label("Unit").select_option(unit)
    if price is not None:
        fill("Price", str(price))
    with page.expect_response(
        lambda r: r.url.rstrip("/").endswith("/items") and r.request.method == "POST"
    ):
        page.get_by_role("button", name="Add", exact=True).click()
    # let the in-place re-render finish before the next interaction
    page.wait_for_timeout(150)


def to_buy(page):
    return page.get_by_role("list", name="To buy")


def bought(page):
    return page.get_by_role("list", name="Bought", exact=True)


def list_named(page, name):
    return page.get_by_role("list", name=name)


def item_li(page, list_, text):
    return list_.get_by_role("listitem").filter(has_text=text)


def go_home(page):
    page.get_by_role("button", name="Back", exact=True).click()