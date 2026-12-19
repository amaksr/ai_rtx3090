# Quickstart & Validation Guide: Family Shopping List (US-01..US-20)

Branch `001-us-92`. How to run and validate the delivered feature end to end. This guide references the contracts rather than duplicating them: endpoints, statuses and fields in [`contracts/api.md`](./contracts/api.md), labels and page behavior in [`contracts/ui.md`](./contracts/ui.md), entities and state rules in [`data-model.md`](./data-model.md), design decisions in [`research.md`](./research.md).

## Prerequisites

- Python 3.13 with the packages from `requirements.txt` installed (`fastapi`, `uvicorn`, `pydantic`, `pytest`, `httpx`, `playwright`, `pytest-playwright`). Do not install anything else (constitution Principle II).
- Run everything from the project root; run Python as `python`.
- Never start the server in the foreground — it would block the session (constitution). Use `fastapi.testclient.TestClient` in short scripts or pytest for API checks; for UI checks use pytest-playwright (its `live_server` fixture starts uvicorn for the test) or a backgrounded `uvicorn app.main:app &`.

## Setup

```bash
# isolated database so validation never touches real data
export SHOPPING_DB=/tmp/opencode/shopping-validate.db
rm -f "$SHOPPING_DB"
```

The app creates all tables at startup ([`data-model.md`](./data-model.md) → SQLite schema), so no migration step exists.

## Run

```bash
# background server for browser checks (exits on kill; never run in the foreground)
uvicorn app.main:app --port 8000 &
# ... validate, then:
kill %1
```

The UI is at `http://127.0.0.1:8000/`; the API under `/api` ([`contracts/api.md`](./contracts/api.md)).

## Automated validation (written by /speckit.implement)

```bash
python -m pytest tests/ -q
```

Expected: all tests pass — 100% of the acceptance criteria US-01.1 … US-20.7 (120 criteria, SC-001), covering the API contract endpoint by endpoint and the UI contract by accessible name (playwright).

## Manual API validation scenarios (TestClient or curl against the running server)

Each scenario proves one story chain; expected statuses come from [`contracts/api.md`](./contracts/api.md).

1. **Register, list, join (US-01)** — `POST /api/users` twice (Anna, Bob) → `201` with `id`, trimmed `name`, `token`; empty name → `422`. `GET /api/me` with and without token → `200` / `401`. Anna `POST /api/lists` → `201` with string `id` ≥ 8 chars; Bob joins → `200`; Bob joins twice → `200`, unchanged; Bob `GET /api/lists/{id}` before joining would be `403`, after joining the list shows `members` = Anna (shopper), Bob.
2. **Items, merge, flags (US-02, US-03, US-06, US-07, US-08, US-14, US-19)** — Bob adds `Milk` quantity 2 price 125 unit `l` category `Dairy` → `201`; Bob adds `"  milk "` quantity 3 → `200` same id quantity 5; Anna adds `Milk` → `201` (different author); quantity `1.5` → `422`; `PATCH` by a non-author → `403`; author `PATCH` quantity 5 → `200`.
3. **Shopping trip (US-04, US-05, US-15)** — Anna marks Bob's item bought → `200`; Bob (member) marking → `403`; `POST /api/lists/{id}/trips` with nothing bought → `409`; with bought items → `201` trip with snapshot items incl. `total` and comment snapshots; remaining items get `unavailable = false`; `GET .../trips` newest first.
4. **Roles (US-09, US-10, US-13)** — Anna makes Bob a `helper` → `200`; helper marks bought and finishes a trip → allowed; demote to `member` → `403` for both; handover to Bob → `200`, `members` = Bob, then others, Anna is `member` and gets `403` on shopper actions; remove/leave → access lost (`403`), rejoin works as `member`.
5. **Archive, delete/restore, templates, activity (US-12, US-16, US-17, US-18, US-20)** — archive → writes `409`, reads `200`; save template in archived list → `201`; delete item → in `GET .../deleted`, restore → `200` (merge case: response is the surviving item); comment → `201`, archived write → `409`; `GET .../activity` newest first with exactly the FR-129 actions, last 50 only, no entries for refused or no-op requests.
6. **Persistence (SC-003)** — after any writes, stop and restart the app (new `TestClient` or new uvicorn) and re-read lists, items, trips, templates, budget and activity: everything is still there.

## Manual UI validation (browser or playwright)

Walk the scenarios of [`contracts/ui.md`](./contracts/ui.md) with exact labels:

1. **First run (SC-002)** — open `/` with no token: "Your name" + "Start" → registered; "List title" + "Create list" → list in "My lists"; "Open" → heading with title and the list ID as text; reload → still signed in, list still there.
2. **Second person** — another browser profile (or cleared `localStorage`): register Bob, enter the list ID, "Join list" → list in Bob's "My lists".
3. **Shopping cycle without reloads (SC-004)** — Bob adds `Milk` quantity 3 with a note → line shows `Milk (3)` with his name, fields reset; Anna sees checkboxes; she checks Milk → it moves to "Bought"; "Finish shopping" (enabled) → "Bought" empty, trip at top of "History" as today's date and `1 item`, "Often bought" updated — no manual reload at any step.
4. **Ownership and roles** — own items show "Increase quantity"/"Decrease quantity" (disabled at 1)/"Delete"/urgent buttons, others' items show none; "Make helper" shows `Bob (helper)`; helper gets checkboxes and "Finish shopping" but no "Budget"; "Make shopper" re-renders the page in member view.
5. **Money (US-08)** — add `Milk` quantity 2 price `1.25` → line shows `@ 1.25`, page shows `Total: 2.50`; shopper sets Budget `2.00` → "Over budget" appears and survives a reload; member sees no "Budget" field.
6. **Everything else** — category filter "Show category" filters only "To buy"; urgent items sort first; "Not available"/"Back to list" move items between lists; "Recently deleted" + "Restore"; "Comments" panel (one open at a time, `2 comments` count, no "Send" when archived); "Template name" + "Save as template" → `Weekly: 2 items`, "Use" fills "To buy"; "Rename", "Archive list"/"Restore list", "Leave list"; "Activity" lines like `Bob: added Milk` update after every action.
7. **Accessibility contract (FR-007)** — every field is findable by its label ("Item name", "Quantity", "Note", "Category", "Unit", "Price", "Budget", "New title", "Template name", "Comment", "List title", "List ID", "Your name") and every named list by its `aria-label` ("My lists", "Archived lists", "To buy", "Bought", "Not available", "Recently deleted", "Members", "History", "Often bought", "Templates", "Activity", "Comments").

## Done means

- All automated tests pass (SC-001).
- The manual scenarios above reproduce the expected statuses and page behavior with zero full page reloads (SC-004) and correct access control (SC-005).
- A restart keeps all data (SC-003).