# Quickstart Validation Guide: Family Shopping List (US-01..US-20)

Runnable validation scenarios that prove the feature works end to end. Interfaces: [contracts/api.md](./contracts/api.md), [contracts/ui.md](./contracts/ui.md); entities and rules: [data-model.md](./data-model.md); verbatim acceptance criteria: [spec.md](./spec.md) (`US-XX.Y`). This is a validation guide, not implementation detail — tests themselves are written by `/speckit.implement`.

## Prerequisites

- Python 3.13 with `requirements.txt` installed (`fastapi`, `pydantic`, `uvicorn`, `pytest`, `httpx`; `playwright` optional for UI checks).
- Work from the project root; run Python as `python`.
- Never start a server in the foreground: use `fastapi.testclient.TestClient` in short scripts or pytest (constitution).

## Setup

```bash
# isolated database so validation never touches a real one
export SHOPPING_DB=/tmp/opencode/shopping-validate.db
rm -f "$SHOPPING_DB"
```

The app creates its tables at startup; no migrations.

## API smoke run (pytest + TestClient)

```bash
python - <<'EOF'
import os
os.environ["SHOPPING_DB"] = "/tmp/opencode/shopping-validate.db"
from fastapi.testclient import TestClient
from app.main import app

c = TestClient(app)
h = lambda t: {"Authorization": f"Bearer {t}"}

# US-01: register, create, join
a = c.post("/api/users", json={"name": " Anna "}).json()
assert a["name"] == "Anna" and len(a["token"]) >= 16
bob = c.post("/api/users", json={"name": "Bob"}).json()
lst = c.post("/api/lists", json={"title": "Week"}, headers=h(a["token"])).json()
assert len(lst["id"]) >= 8
lid = lst["id"]
assert c.post(f"/api/lists/{lid}/join", headers=h(bob["token"])).status_code == 200

# US-02/06: items and merging
i1 = c.post(f"/api/lists/{lid}/items", json={"name": "Milk", "quantity": 2}, headers=h(a["token"]))
assert i1.status_code == 201
i2 = c.post(f"/api/lists/{lid}/items", json={"name": " milk ", "quantity": 3}, headers=h(a["token"]))
assert i2.status_code == 200 and i2.json()["quantity"] == 5 and i2.json()["id"] == i1.json()["id"]

# US-04/05: shop and finish
c.put(f"/api/items/{i1.json()['id']}/bought", json={"bought": True}, headers=h(a["token"]))
trip = c.post(f"/api/lists/{lid}/trips", headers=h(a["token"]))
assert trip.status_code == 201 and trip.json()["items"][0]["name"] == "Milk"

# refusals
assert c.get("/api/me").status_code == 401                                   # missing token
assert c.post("/api/lists", json={"title": "  "}, headers=h(a["token"])).status_code == 422
assert c.get(f"/api/lists/{lid}").status_code == 401
assert c.post(f"/api/lists/{lid}/items", json={"name": "X"}, headers=h(bob["token"])).status_code == 201
print("API smoke OK")
EOF
```

Expected outcome: `API smoke OK`, and the SQLite file exists with data (SC-004: restart the process and re-read — data survives).

Then run the full test suite once it exists:

```bash
python -m pytest tests/ -q
```

## Acceptance-criteria validation map

Cover each API criterion below in `tests/test_api.py` (per story, criteria quoted verbatim in spec.md):

| Area | Criteria to verify (see spec.md / contracts/api.md) |
|---|---|
| Users, lists, join, access (US-01) | US-01.1–US-01.5 |
| Items, order, author names (US-02) | US-02.1–US-02.5 |
| Own-item edit/delete, 403 (US-03) | US-03.1–US-03.4 |
| Bought flag, shopper-only (US-04) | US-04.1–US-04.3 |
| Finish trip, 409, history (US-05) | US-05.1–US-05.4 |
| Merge rule, re-add (US-06) | US-06.1–US-06.4 |
| Rename, remove, leave (US-09) | US-09.1–US-09.4 |
| Handover (US-10) | US-10.1–US-10.3 |
| Archive read-only (US-12) | US-12.1–US-12.3 |
| Helper rights (US-13) | US-13.1–US-13.4 |
| Unavailable, flag exclusion, trip reset (US-15) | US-15.1–US-15.4 |
| Restore + restore-merge (US-17) | US-17.1–US-17.5 |
| Activity log, cap 50, no-op silence (US-20) | US-20.1–US-20.6 |
| Categories, merge keeps category (US-07) | US-07.1–US-07.3 |
| Prices, summary, budget, trip total (US-08) | US-08.1–US-08.4 |
| Often bought, ordering, cap 5 (US-11) | US-11.1–US-11.3 |
| Units, merge needs same unit (US-14) | US-14.1–US-14.4 |
| Comments, trip snapshot (US-16) | US-16.1–US-16.4 |
| Templates, privacy, merge on use (US-18) | US-18.1–US-18.4 |
| Urgent sort, merge OR-rule, summary count (US-19) | US-19.1–US-19.3 |

## UI validation (manual or playwright)

Start the server in the background (never foreground):

```bash
uvicorn app.main:app --port 8000 &
# open http://127.0.0.1:8000/ in a browser (or use pytest-playwright)
# afterwards: kill %1
```

Walk these scenarios and check the outcomes in [contracts/ui.md](./contracts/ui.md):

1. **Sign-in and lists (US-01.6, US-01.7)**: enter a name → "Start" → create list "Week" → see it under "My lists" with title and "Open"; open it: title as heading, ID as copyable text; reload: still signed in, list still there. Second browser/profile joins with the ID and sees it under "My lists".
2. **Add and manage (US-02.6, US-02.7, US-03.5–US-03.7)**: add `Milk` ×3 with a note → appears in "To buy" as `Milk (3)` with note and author, form reset; own item shows "Increase quantity" → `Milk (2)` … "Delete" removes it; other people's items show no buttons.
3. **Shop loop (US-04.4–US-04.6, US-05.5–US-05.6, US-15.5–US-15.6)**: shopper checks items → they move to "Bought"; marks one "Not available" → "Not available" section; "Finish shopping" (disabled while "Bought" is empty) → trip at top of "History" with date and "N items"; staying unavailable items are back in "To buy"; member sees no checkboxes and no "Finish shopping".
4. **Conveniences (US-06.5–US-06.6, US-07.4–US-07.5, US-08.5–US-08.6, US-11.4–US-11.6, US-14.5–US-14.6, US-16.5, US-18.5–US-18.6, US-19.4, US-20.7)**: merge shows one line; "Show category" filter; `@ 1.25` and `Total: 2.50`, "Over budget"; "Add all again", "Add to list"; `Flour (2 kg)` display; "Comments" panel with "Send"; "Save as template"/"Use"/"Delete template"; "Mark as urgent" reorders "To buy" and shows "Urgent"; "Activity" first line updates after actions — all without page reload.
5. **Administration (US-09.5–US-09.7, US-10.4–US-10.5, US-12.4–US-12.5)**: "Remove", "Leave list", "Rename"; "Make shopper" switches the view to member rights; "Archive list" moves the list to "Archived lists", the open archived list shows "This list is archived." with no write controls; "Restore list" moves it back.

## Success criteria checks

- **SC-001**: `python -m pytest tests/ -q` — all 120 criteria pass.
- **SC-004**: run the API smoke twice with the same `SHOPPING_DB`, restarting in between.
- **SC-005**: in the suite, every endpoint answers `403` for a non-joined user and `401` for missing/wrong tokens.
- **SC-002/003/006/007/008**: covered by the UI walk-through above.