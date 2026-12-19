import pytest
from playwright.sync_api import expect

from helpers import (add_item, add_via_form, button, eventually, field, finish_trip, items,
                     often_bought, open_as, readd, row, selected_text, set_bought, t, to_buy,
                     trips_count)


def flour_trip(family, *units, **fields):
    for unit in units:
        item = add_item(family.bob, family.list_id, "Flour", unit=unit, **fields)
        set_bought(family.anna, item["id"])
    return finish_trip(family.anna, family.list_id)


def quantities(user, list_id):
    return {(i["name"], i["unit"]): i["quantity"] for i in items(user, list_id)}


@pytest.mark.ac("US-14.1")
def test_unit(family):
    assert add_item(family.bob, family.list_id, "Milk")["unit"] == "pcs"
    flour = add_item(family.bob, family.list_id, "Flour", unit="kg")
    assert flour["unit"] == "kg"
    url = f"/api/items/{flour['id']}"
    r = family.bob.client.patch(url, json={"unit": "pack"})
    assert r.status_code == 200, r.text
    assert r.json()["unit"] == "pack"
    for wrong in ("g", "KG"):
        assert family.bob.client.patch(url, json={"unit": wrong}).status_code == 422
        r = family.bob.client.post(f"/api/lists/{family.list_id}/items", json={"name": "Salt", "unit": wrong})
        assert r.status_code == 422
    assert quantities(family.bob, family.list_id) == {("Milk", "pcs"): 1, ("Flour", "pack"): 1}


@pytest.mark.ac("US-14.2")
def test_merge_by_unit(family):
    litres = add_item(family.bob, family.list_id, "Milk", unit="l", quantity=2)
    assert add_item(family.bob, family.list_id, "Milk")["id"] != litres["id"]
    r = family.bob.client.post(f"/api/lists/{family.list_id}/items",
                               json={"name": "Milk", "unit": "l", "quantity": 3})
    assert r.status_code == 200, r.text
    assert (r.json()["id"], r.json()["quantity"]) == (litres["id"], 5)
    assert quantities(family.bob, family.list_id) == {("Milk", "l"): 5, ("Milk", "pcs"): 1}


@pytest.mark.ac("US-14.3")
def test_trip_keeps_unit(family):
    trip = flour_trip(family, "kg", quantity=2)
    assert [(i["name"], i["quantity"], i["unit"]) for i in trip["items"]] == [("Flour", 2, "kg")]
    add_item(family.bob, family.list_id, "Flour", unit="kg")
    add_item(family.bob, family.list_id, "Flour")
    readd(family.bob, trip["id"])
    assert quantities(family.bob, family.list_id) == {("Flour", "kg"): 3, ("Flour", "pcs"): 1}
    assert len(items(family.bob, family.list_id)) == 2


@pytest.mark.ac("US-14.4")
def test_frequent_by_unit(family):
    flour_trip(family, "kg")
    flour_trip(family, "kg", "pcs")
    r = family.bob.client.get(f"/api/lists/{family.list_id}/frequent")
    assert r.status_code == 200, r.text
    assert [(e["name"], e["unit"], e["trips"]) for e in r.json()] == [("Flour", "kg", 2), ("Flour", "pcs", 1)]


@pytest.mark.ac("US-14.5")
def test_unit_in_form(page, server, family):
    open_as(page, server, family.anna)
    field(page, "Unit").select_option(label=t("kg"))
    add_via_form(page, "Flour", quantity=2)
    expect(row(to_buy(page), "Flour")).to_contain_text(f"Flour (2 {t('kg')})")

    def reset():
        assert selected_text(field(page, "Unit")) == t("pcs")
    eventually(reset)


@pytest.mark.ac("US-14.6")
def test_unit_in_lines(page, server, family):
    flour_trip(family, "kg")
    add_item(family.anna, family.list_id, "Flour", unit="kg")
    open_as(page, server, family.anna)
    line = row(to_buy(page), "Flour")
    expect(line).to_contain_text(f"Flour (1 {t('kg')})")
    button(line, "Increase quantity").click()
    expect(line).to_contain_text(f"Flour (2 {t('kg')})")
    entry = row(often_bought(page), "Flour")
    expect(entry).to_contain_text(f"Flour, {t('kg')}: {trips_count(1)}")
    button(entry, "Add to list").click()
    expect(line).to_contain_text(f"Flour (3 {t('kg')})")
    expect(line).to_have_count(1)
