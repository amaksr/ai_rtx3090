# Quickstart: Validating US-92 Family shopping list (US-01..US-20)

A run guide for proving the feature end-to-end after the implement stage. It references
[`contracts/api.md`](contracts/api.md) for endpoint behavior,
[`contracts/ui.md`](contracts/ui.md) for labels and rendering rules, and
[`data-model.md`](data-model.md) for entity rules — those documents, not this guide, are
the source of truth.

## Prerequisites

- Python 3.13 with `requirements.txt` installed (fastapi, pydantic, uvicorn, pytest,
  httpx, playwright, pytest-playwright). Nothing to install beyond that.
- Working directory = project root (where `app/` and `static/` live).
- A scratch database for validation runs, e.g. `SHOPPING_DB=/tmp/opencode/shopping-test.db`
  (default is `shopping.db`). Delete the file to reset state between runs.
- No build step exists; there is nothing to compile.

## Start the app

Never run the server in the foreground (constitution). Two supported ways:

**A. Background server** (for curl and browser checks):

```bash
SHOPPING_DB=/tmp/opencode/shopping-test.db python -m uvicorn app.main:app --port 8000 &
```

**B. In-process** (preferred for scripted checks, per the constitution): use
`fastapi.testclient.TestClient` in a short script:

```python
# check.py — short throwaway script, not part of the test suite
import os
os.environ["SHOPPING_DB"] = "/tmp/opencode/shopping-test.db"
from fastapi.testclient import TestClient
from app.main import app

c = TestClient(app)
r = c.post("/api/users", json={"name": " Anna "})
assert r.status_code == 201 and r.json()["name"] == "Anna" and len(r.json()["token"]) >= 16
print(r.json())
```

Run it with `python check.py` (delete the DB file first for a clean run).

## API validation scenarios

Walk these in order with method A (curl + `jq`) or in one TestClient script. Expected
statuses and bodies are defined in `contracts/api.md`; story references are to
`stories/US-92.md`.

1. **Register and sign in** (US-01.1–US-01.2): `POST /api/users` twice (Anna, Bob) →
   `201` with `id`, trimmed `name`, token ≥ 16 chars; `{"name": ""}` → `422`;
   `GET /api/me` without token → `401`, with token → `200`.
2. **Create and share a list** (US-01.3–US-01.7): Anna creates "Weekend" → `201` with
   string `id` ≥ 8 chars; Bob joins with that id → `200`; both see it in `GET /api/lists`;
   a third user gets `403` on `GET /api/lists/{id}`; unknown id → `404`.
3. **Items and merge** (US-02, US-06, US-14): Anna adds `Milk` quantity 2 (→ `201`); Bob
   adds `Milk` (→ `201`, different author — no merge); Anna adds `"  milk "` quantity 3 in
   `pcs` (→ `200`, same id, quantity 5); Anna adds `Flour` in `l` and `Flour` in `kg`
   (→ two items, `201` each); quantity 98 + 5 merge → 99; `quantity: 0`/`100`/`1.5` → `422`.
4. **Edit, delete, restore** (US-03, US-17): Bob tries to PATCH Anna's item → `403`;
   Anna deletes her item → `204`, it appears in `GET /api/lists/{id}/deleted`; a request to
   the deleted item → `404`; Anna restores → `200` with the same id; restoring into an
   existing same-name+unit item merges and empties the deleted list.
5. **Flags** (US-04, US-15): Anna (shopper) marks Bob's item bought → `200`; member Bob
   marks an item → `403`; marking bought clears unavailable and vice versa; re-sending the
   same value changes nothing and adds no activity entry.
6. **Trips** (US-05, US-06, US-11): with 2 bought + 1 not-bought item, `POST .../trips` →
   `201`; the list keeps only the unbought item and remaining items get `unavailable`
   `false`; with nothing bought → `409`; `POST /api/trips/{id}/readd` → `200` with all list
   items; `GET .../frequent` ranks by trips/quantity/name/unit; `GET .../trips` newest first.
7. **Budget and summary** (US-08, US-19): item prices set via POST/PATCH; shopper sets
   budget 400 → summary `over_budget` true when `to_buy + bought > 400`; `GET .../summary`
   figures match `data-model.md` (unavailable items excluded); member PATCHes budget → `403`.
8. **Members and roles** (US-09, US-10, US-13): rename → `200` + `list_renamed` in
   activity; remove Bob → `204`, Bob gets `403` and can rejoin as `member`; Bob leaves →
   `204`, shopper leaving → `409`; Anna makes Bob a `helper` → he can mark bought and
   finish trips but not rename; handover Anna → Bob → `owner_id` Bob, Anna last in
   `members`, Anna loses shopper rights (`403` on bought).
9. **Comments** (US-16): Bob comments on Anna's item → `201`; item's `comments` count
   updates; a finished trip's items carry the comment snapshot.
10. **Templates** (US-18): save to-buy items as "Weekly" → `201` snapshot; use it in
    another list → `200` with merged items; Anna's template id used by Bob → `404`;
    empty list save → `409`.
11. **Archive** (US-12): shopper archives → item add, join, bought, finish trip, re-add,
    comment write, restore all → `409`; reads (list, items, trips, summary, frequent,
    deleted, activity) still `200`; template save still `201`; `archived: false` restores
    everything.
12. **Activity** (US-20): perform the flows above and check `GET .../activity`: newest
    first, exact `action`/`subject` pairs per the US-20 table, no entries for refused or
    no-op requests, capped at 50.
13. **Persistence** (SC-003): stop the background server, start it again with the same
    `SHOPPING_DB` — lists, items, trips, templates, comments and activity are unchanged.

## UI validation scenarios

Start the server (method A) and open `http://localhost:8000/` in a browser, or drive it
with pytest-playwright (tests are written in the implement stage). Labels and the button
matrix are exactly as in `contracts/ui.md`; check by accessible name.

1. **First run** (US-01.6, US-01.7): as a new visitor enter a name, click **Start** →
   signed-in home; create a list → it appears in **My lists**; **Open** shows the title as
   heading and the ID as text; reload → still signed in, list still there; join with a
   second browser profile's ID → list appears there too.
2. **Shopping flow** (US-02.6–US-02.7, US-03.5–US-03.7, US-04.4–US-04.6): add `Milk`
   quantity 3 with a note → line shows `Milk (3)` with author and note, form resets;
   own item shows **Increase quantity**/**Decrease quantity** (disabled at 1)/**Delete**;
   others' items show none of these; as shopper, checking an item moves it **To buy** →
   **Bought** and survives reload; as member there are no checkboxes but **Bought** is visible.
3. **Trip and history** (US-05.5–US-05.6, US-06.5–US-06.6): **Finish shopping** disabled
   while **Bought** is empty; after finishing, **Bought** empties and **History** shows the
   trip's date and `N items` without reload; **Add all again** puts the items back.
4. **Filters and units** (US-07.4–US-07.5, US-14.5–US-14.6): **Show category** filters
   "To buy" only; a `kg` item shows `Flour (1 kg)`; **Often bought** shows
   `Flour, kg: 2 trips` and **Add to list** merges into the same line.
5. **Money** (US-08.5–US-08.6): priced item shows `@ 1.25`; page shows `Total: 2.50`;
   shopper's **Budget** field triggers **Over budget** when exceeded, also after reload;
   members see no budget field.
6. **Urgent and unavailable** (US-15.5–US-15.6, US-19.4–US-19.5): **Not available** moves
   the item to its own list, **Back to list** returns it; **Mark as urgent** moves the item
   to the front of **To buy** and shows **Urgent**; ordering is stable otherwise.
7. **Comments** (US-16.5): **Comments** opens the thread in place, **Send** appends and
   clears, the line shows the count.
8. **Recently deleted and templates** (US-17.6, US-18.5–US-18.6): **Delete** puts the item
   in **Recently deleted**, **Restore** brings it back; **Save as template** shows
   `Weekly: 2 items`, **Use** fills another list, **Delete template** removes it.
9. **Archive** (US-12.4–US-12.5): **Archive list** moves the list to **Archived lists**;
   opening it shows **This list is archived.**, no **Item name** field, no checkboxes, no
   item/History/Often bought buttons; **Restore list** moves it back.
10. **Activity** (US-20.7): after adding `Milk` the first **Activity** line is
    `Bob: added Milk`; after **Delete** it is `Bob: deleted Milk` — no reload.

## Done when

- Every scenario above passes against a fresh database.
- `GET /api/lists/{id}/activity` matches the US-20 table for the whole walkthrough.
- A server restart loses nothing (SC-003).