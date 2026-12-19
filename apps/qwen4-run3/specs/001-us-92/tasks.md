# Tasks: US-92 Family shopping list (US-01..US-20)

**Input**: Design documents from `specs/001-us-92/` — `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/api.md`, `contracts/ui.md`, `quickstart.md`

**Prerequisites**: plan.md, spec.md (required); research.md, data-model.md, contracts/ (present)

**Tests**: INCLUDED — `plan.md` (Testing) explicitly schedules pytest + httpx `TestClient` API tests and pytest-playwright UI acceptance tests, written in the implement stage. Per story, tests are written FIRST and must fail before that story's implementation tasks.

**Organization**: Tasks are grouped by user story (US-01..US-20 from `spec.md`, in priority order P1 → P2 → P3) so each story can be implemented, tested and delivered independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story this task belongs to (US1..US20); setup/foundational/polish tasks carry no story label
- Exact file paths are included in every task

## Path Conventions (constitution V tree — no `src/`, no `backend/`)

- Backend: `app/db.py`, `app/routes.py`, `app/main.py` (all handlers live in `app/routes.py`, per plan.md Structure Decision)
- Frontend: `static/app.js`, `static/style.css` (`static/index.html` stays unchanged)
- Tests: `tests/` (API, pytest + TestClient), `tests/ui/` (UI acceptance, pytest-playwright)

**Source of truth**: `stories/US-92.md` and `stories/CONTRACT.md`; every API path, status code, JSON field name and UI label is copied verbatim from `contracts/api.md` and `contracts/ui.md`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Prepare the test layout and confirm the fixed stack; the application scaffold already exists (constitution III — keep what works).

- [X] T001 [P] Create the test directory layout `tests/` (pytest + httpx TestClient API tests) and `tests/ui/` (pytest-playwright UI acceptance tests) per the plan.md Testing section; no application code outside those directories in this task
- [X] T002 [P] Verify the environment matches `requirements.txt` without installing anything (constitution II): from the project root run `python -c "import fastapi, pydantic, uvicorn, pytest, httpx, playwright, pytest_playwright"` and fix nothing unless an import fails

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Schema, auth, validation, shared helpers and the frontend skeleton that EVERY user story builds on.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 Implement `init_db()` in `app/db.py`: idempotent `CREATE TABLE IF NOT EXISTS` for every table in `data-model.md` — `users(id, name, token UNIQUE, created_at)`, `lists(id TEXT PK, title, owner_id, budget, archived, created_at)`, `memberships(list_id, user_id, role, joined_seq, PRIMARY KEY(list_id,user_id))`, `items` (all Item columns of data-model.md including `unit`, `category`, `price`, `urgent`, `bought`, `unavailable`, `deleted_at`), `comments`, `trips(id, list_id, finished_at, total)`, `trip_items` (snapshot columns incl. `unit`, `note`, `category`, `price`, `author_name`, `comments_json`), `templates`, `template_items`, `activity(id, list_id, user_id, action, subject, at)`; keep the existing `get_db()` unchanged; booleans stored `0`/`1`, money integer cents, timestamps ISO 8601 UTC text
- [X] T004 Wire `init_db()` into `app/main.py` via the FastAPI lifespan so tables exist at startup (research.md R4); keep the existing `app` instance, the `/api` router include and the static mount unchanged (constitution III)
- [X] T005 Add the shared bearer-token auth dependency and the access helpers in `app/routes.py`: resolve `Authorization: Bearer <token>` to a user or raise `401` before any other check (research.md R1); a helper returning the caller's role in a list (`shopper`/`helper`/`member`) and enforcing `404` unknown list/item/trip/template → `403` exists-but-not-accessible, with the status precedence `401` → `422` → `404` → `403` → `409` (research.md R16)
- [X] T006 Add the pydantic v2 request models in `app/routes.py` for every body in `contracts/api.md` (research.md R2): trim-then-length validators (empty after trim → `422`), extra fields ignored, `quantity` int 1–99, `price` int 0–100000 or null, `budget` int 1–10000000 or null, enums for `category` (exact case), `unit`, `role`, bools for `bought`/`unavailable`/`urgent`/`archived` — every violation yields FastAPI's default `422`
- [X] T007 Add the `log_activity(conn, list_id, user_id, action, subject)` helper in `app/routes.py` (research.md R9): inserts one `activity` row inside the same transaction as the change it records; it is called ONLY on the successful-change path — never for refused (`401`/`403`/`404`/`409`/`422`) or no-op requests; the 17 action codes and subjects are exactly the US-20 table in `contracts/api.md`
- [X] T008 Add the shared merge helper `merge_or_create(conn, list_id, author_id, name, quantity, unit, *, note, category, price, urgent)` in `app/routes.py` per research.md R11: match an existing item with the same list and author, `deleted_at IS NULL`, `bought = 0`, `unavailable = 0`, equal `LOWER(name)` (trimmed) and equal `unit`; on a match set `quantity = min(existing + requested, 99)` and `urgent = existing OR new`, keep note and category unchanged (returns "merged"); on a miss insert the new item (returns "created"); used later by US-06 add, US-14 units, US-17 restore-merge and US-18 template use
- [X] T009 [P] Write `tests/conftest.py` with a TestClient fixture on an isolated temp `SHOPPING_DB` (fresh database per test, per quickstart.md Prerequisites) and `tests/ui/conftest.py` with a pytest-playwright fixture that starts `uvicorn app.main:app` on a background port with a temp `SHOPPING_DB` and sets `base_url` — never a foreground server (constitution)
- [X] T010 [P] Create the frontend skeleton in `static/app.js`: state object (`token`, `user`, `lists`, `openListId`, `list`, …), an `api(path, opts)` wrapper attaching `Authorization: Bearer` from `localStorage.shopping_token` and clearing the token on `401`, session restore via `GET /api/me` on load, and a `render()` skeleton for the signed-out / home / open-list views writing into `<main id="app">`; add base page styles in `static/style.css` (research.md R12)
- [X] T011 Write foundational smoke tests in `tests/test_foundation.py`: all tables exist at startup and data survives a simulated app restart on the same `SHOPPING_DB` (SC-003); a protected route without or with an unknown token returns `401` before any other check; extra body fields are ignored

**Checkpoint**: Foundation ready — user story implementation can now begin, in priority order.
---

## Phase 3: User Story 1 - Users and shared lists (Priority: P1) 🎯 MVP

**Goal**: Register without a password, create an ID-addressed shared list, join it by its ID — the foundation of the whole feature.

**Independent Test**: Register two users, create a list, join it with the second user, and verify both see it and its members. Deliverable on its own: a shared, ID-addressed list.

- [X] T012 [P] [US1] Write API acceptance tests for US-01.1–US-01.5 in `tests/test_us01.py`: `POST /api/users` (`201`, trimmed name 1–40, token ≥ 16 chars; empty/missing/41+ chars → `422`); `GET /api/me` (`401` without/unknown token, `200` with); `POST /api/lists` (`201`, string id ≥ 8 chars, unique, trimmed title 1–60 else `422`); `GET /api/lists` shows only own-or-joined lists in creation order; `POST /api/lists/{id}/join` (`200`, idempotent, own list `200` no-op, unknown `404`, non-member `GET /api/lists/{id}` → `403`); members = shopper first then joining order
- [X] T013 [P] [US1] Write UI acceptance tests for US-01.6–US-01.7 in `tests/ui/test_us01.py`: text field "Your name" + button "Start" registers and saves `localStorage.shopping_token`; "List title" + "Create list"; "List ID" + "Join list"; list "My lists" with per-list title + "Open"; "Open" shows the title as heading and the ID as text; a reload stays signed in
- [X] T014 [US1] Implement `POST /api/users`, `GET /api/me`, `POST /api/lists`, `GET /api/lists`, `POST /api/lists/{id}/join`, `GET /api/lists/{id}` in `app/routes.py` per `contracts/api.md`: token via `secrets.token_urlsafe(12)`, list id via `secrets.token_urlsafe(8)` (research.md R3); joining inserts a `memberships` row with role `member` and `joined_seq = max+1`, is a `200` no-op when already in the list or it is your own (research.md R7); no activity entries except `member_joined` (subject `null`) on a real join
- [X] T015 [US1] Implement the US1 UI in `static/app.js` and `static/style.css` per `contracts/ui.md`: signed-out view ("Your name", "Start"), home view (user's name, "List title"/"Create list", "List ID"/"Join list", list "My lists" with "Open" per list), open-list header (title heading, copyable ID text); every label and list name verbatim, every field labelled, no full page reloads

**Checkpoint**: User Story 1 fully functional — a new family can share a list. MVP.

---

## Phase 4: User Story 2 - Items in a list (Priority: P1)

**Goal**: Members add requests with quantity and note; everyone in the list sees all items in creation order with author names.

**Independent Test**: Two members add items; both see every item in creation order with author names and their note; non-members are refused.

- [X] T016 [P] [US2] Write API acceptance tests for US-02.1–US-02.5 in `tests/test_us02.py`: `POST /api/lists/{id}/items` (`201`, quantity default 1, note default `null`, name trimmed 1–100; invalid name/quantity 0/100/1.5/"abc"/note > 200 → `422`); `GET /api/lists/{id}/items` in creation order with `author_name`; non-member `403`, unknown list `404`; items survive an app restart
- [X] T017 [P] [US2] Write UI acceptance tests for US-02.6–US-02.7 in `tests/ui/test_us02.py`: add form ("Item name", number "Quantity" default 1, "Note", "Add"); list "To buy" with accessible name "To buy"; line shows `Milk (3)` for quantity > 1 and `Milk` for 1, plus author name and note; after "Add" the item appears without reload and the fields reset
- [X] T018 [US2] Implement `GET /api/lists/{id}/items` and `POST /api/lists/{id}/items` in `app/routes.py` per `contracts/api.md`: plain creation (merge arrives with US-06), Item JSON exactly as in `contracts/api.md` (unit/category/price/urgent/bought/unavailable present with their defaults), shopper and members may read/add, log `item_added` (subject = item name) via `log_activity`
- [X] T019 [US2] Implement the US2 UI in `static/app.js` and `static/style.css`: add form and the "To buy" list inside an open list, quantity display rule (`Milk (3)` / `Milk`), author and note rendering, form reset and in-place refresh after "Add"

**Checkpoint**: User Stories 1 and 2 work independently — a usable shared shopping list.

---

## Phase 5: User Story 3 - Edit and delete your own items (Priority: P1)

**Goal**: Only the author may change or delete their items; the shopper included gets `403` otherwise.

**Independent Test**: The author changes quantity and deletes; the shopper and another member are refused with `403` and the item is unchanged.

- [X] T020 [P] [US3] Write API acceptance tests for US-03.1–US-03.4 in `tests/test_us03.py`: `PATCH /api/items/{id}` partial update (`200`, absent fields unchanged, `"note": null` clears, trimmed name, empty name/quantity 0 → `422`); `DELETE /api/items/{id}` → `204` and the item is gone from the list; non-author (shopper included) → `403` with the item unchanged; unknown id → `404`
- [X] T021 [P] [US3] Write UI acceptance tests for US-03.5–US-03.7 in `tests/ui/test_us03.py`: own items show "Increase quantity", "Decrease quantity" (disabled at quantity 1) and "Delete"; changes and deletion survive a reload; other people's items show none of these buttons
- [X] T022 [US3] Implement `PATCH /api/items/{id}` and `DELETE /api/items/{id}` in `app/routes.py` per `contracts/api.md`: author-only (`403` for everyone else, shopper included); DELETE is a soft delete — set `deleted_at` (data-model.md, research.md R5) so the item vanishes from items, summary and merges; every later request to the item `404`s; log `item_deleted` (item name); `404` for unknown or already-deleted items
- [X] T023 [US3] Implement the US3 UI in `static/app.js` and `static/style.css`: "Increase quantity"/"Decrease quantity"/"Delete" buttons on own items in "To buy" only, "Decrease quantity" disabled at 1, in-place refresh after each action

**Checkpoint**: P1 items are ownership-protected — the list stays orderly.

---

## Phase 6: User Story 4 - The shopper marks items as bought (Priority: P1)

**Goal**: The shopper ticks items off in the shop; the family sees what is bought.

**Independent Test**: The shopper toggles a member's item between "To buy" and "Bought"; a member is refused and sees no checkboxes.

- [X] T024 [P] [US4] Write API acceptance tests for US-04.1–US-04.3 in `tests/test_us04.py`: new item has `bought` `false`; `PUT /api/items/{id}/bought` with `{"bought": true}` → `200` (shopper, any item of the list), `{"bought": false}` reverts; member → `403`; `{"bought": "maybe"}` → `422`; unknown item id → `404`
- [X] T025 [P] [US4] Write UI acceptance tests for US-04.4–US-04.6 in `tests/ui/test_us04.py`: shopper's checkbox moves an item "To buy" → "Bought" and back, surviving a reload; members see the "Bought" list but no checkboxes
- [X] T026 [US4] Implement `PUT /api/items/{id}/bought` in `app/routes.py` per `contracts/api.md`: only the shopper of the item's list (helpers come with US-13); `404` unknown or deleted item; log `item_bought`/`item_unbought` (item name) only when the flag actually flips — repeating the same value adds no entry
- [X] T027 [US4] Implement the US4 UI in `static/app.js` and `static/style.css`: checkbox per item for the shopper in "To buy" and "Bought"; checking moves the item between the lists without reload; members see "Bought" without checkboxes

**Checkpoint**: All P1 stories done — register, share, add, edit, delete, buy.

---

## Phase 7: User Story 5 - Finish a shopping trip (Priority: P2)

**Goal**: Bought items leave the list into a stored trip; the family sees the history.

**Independent Test**: Finish a trip with a mix of bought and unbought items; the trip contains the bought ones, the list keeps the rest, "History" shows the trip.

- [X] T028 [P] [US5] Write API acceptance tests for US-05.1–US-05.4 in `tests/test_us05.py`: `POST /api/lists/{id}/trips` with 2 bought + 1 not-bought item → `201` with the two bought items as trip items (`name`, `quantity`, `note`, `author_name`) and the list keeps only the unbought one; nothing bought → `409` and no trip; member → `403` but may read; non-member → `403` for both; `GET /api/lists/{id}/trips` newest first
- [X] T029 [P] [US5] Write UI acceptance tests for US-05.5–US-05.6 in `tests/ui/test_us05.py`: "Finish shopping" visible to the shopper only, disabled while "Bought" is empty; after finishing, "Bought" empties and list "History" shows the trip's `YYYY-MM-DD` date and `1 item`/`N items` without reload, surviving a reload
- [X] T030 [US5] Implement `POST /api/lists/{id}/trips` and `GET /api/lists/{id}/trips` in `app/routes.py` per `contracts/api.md`: bought items become `trip_items` snapshot rows (fill `unit`/`category`/`price`/`comments_json` with their defaults at this stage; later stories make them meaningful) and are removed from the list; no bought items → `409`, nothing changes; trips newest first (`id DESC`, research.md R6); log `trip_finished` (item names joined with `, `)
- [X] T031 [US5] Implement the US5 UI in `static/app.js` and `static/style.css`: "Finish shopping" button (shopper only, disabled while "Bought" empty) and list "History" with date prefix and item count, refreshed in place

**Checkpoint**: The trip loop closes — list stays short, history stays visible.

---

## Phase 8: User Story 6 - Merge duplicates and re-add from history (Priority: P2)

**Goal**: A repeated request becomes one line; a past trip goes back on the list in one click.

**Independent Test**: Add the same name twice by the same user and check the merge; re-add a finished trip and check the resulting items.

- [X] T032 [P] [US6] Write API acceptance tests for US-06.1–US-06.4 in `tests/test_us06.py`: same user adds `"  milk "` ×3 onto "Milk" ×2 → `200`, same id, quantity 5, one line, note unchanged; 98 + 5 → 99 (cap); bought items and other authors' items never merge → `201`; `POST /api/trips/{id}/readd` → `200` with all list items, added as items of the current user with the trip's quantity and note, merge rule applied; unknown trip → `404`; non-member → `403`
- [X] T033 [P] [US6] Write UI acceptance tests for US-06.5–US-06.6 in `tests/ui/test_us06.py`: adding "milk" onto the user's "Milk" updates the single line (`Milk (2)`); each trip in "History" has "Add all again", which puts the items into "To buy" without reload
- [X] T034 [US6] Implement the merge rule in `POST /api/lists/{id}/items` using `merge_or_create` (T008) in `app/routes.py` (`200` + existing item on merge, `201` + new item otherwise; `item_added` logged in both cases) and `POST /api/trips/{id}/readd` per `contracts/api.md` (adds every trip item as an item of the current user through the merge rule; log `trip_readded` with the names joined with `, `)
- [X] T035 [US6] Implement the US6 UI in `static/app.js` and `static/style.css`: the add form reflects merges (line updates instead of a second line) and "Add all again" buttons in "History" refresh "To buy" in place

**Checkpoint**: Weekly shopping is quick — no duplicate lines, one-click re-add.

---

## Phase 9: User Story 7 - Categories (Priority: P2)

**Goal**: Every item has a category; the shopper sees one category at a time and walks aisle by aisle.

**Independent Test**: Add items in different categories, filter "To buy" by one category, and check the trip round trip keeps categories.

- [X] T036 [P] [US7] Write API acceptance tests for US-07.1–US-07.3 in `tests/test_us07.py`: new item defaults `category` `Other`; `POST`/`PATCH` accept the six exact-case values, `Fish`/`dairy` → `422`; merge keeps the existing item's category; trip items carry their category and re-add restores it
- [X] T037 [P] [US7] Write UI acceptance tests for US-07.4–US-07.5 in `tests/ui/test_us07.py`: select "Category" (Produce, Dairy, Bakery, Meat, Household, Other in that order, "Other" default, back to "Other" after "Add"); every item line shows its category; select "Show category" above "To buy" with "All categories" first — filtering hides other categories in "To buy" only, "Bought" always shows all
- [X] T038 [US7] Implement the `category` field in `POST /api/lists/{id}/items`, `PATCH /api/items/{id}` and the trip snapshot / re-add path in `app/routes.py` per `contracts/api.md` (default `Other`, case-sensitive enum, merge keeps existing category)
- [X] T039 [US7] Implement the US7 UI in `static/app.js` and `static/style.css`: "Category" select in the add form, category on every "To buy"/"Bought" line, "Show category" filter applied client-side to "To buy" only

**Checkpoint**: Categories give the shopper an aisle-by-aisle route.

---

## Phase 10: User Story 8 - Prices and budget (Priority: P2)

**Goal**: Note expected prices, set the list budget, see the total and "Over budget" before the shop.

**Independent Test**: Set prices on items, read the summary, set a budget and check "Over budget".

- [X] T040 [P] [US8] Write API acceptance tests for US-08.1–US-08.4 in `tests/test_us08.py`: price default `null`, `PATCH` sets/clears with `null`, `-1`/`100001`/`1.5`/"abc" → `422`; `GET /api/lists/{id}/summary` → `200` `{to_buy, bought, unpriced, budget, over_budget}` per the US-08.2 figures; `PATCH /api/lists/{id}` `{"budget": 400}` → `200` (shopper only, member `403`, `0` → `422`, `null` clears) and `over_budget` flips; trip items carry `price` and the trip carries `total` = Σ price × quantity
- [X] T041 [P] [US8] Write UI acceptance tests for US-08.5–US-08.6 in `tests/ui/test_us08.py`: number field "Price" (currency units, empty = none, cleared after "Add"); priced line shows `@ 1.25`; page shows `Total: 2.50` (two decimals, dot); shopper's "Budget" field + "Save budget" (empty clears) and the text "Over budget" when exceeded, also after reload; members see no budget controls
- [X] T042 [US8] Implement the `price` field, `PATCH /api/lists/{id}` (budget only — `title` arrives with US-09) and `GET /api/lists/{id}/summary` in `app/routes.py` per `contracts/api.md` and research.md R15; trip JSON gains `price` per item and `total`; budget changes log no activity
- [X] T043 [US8] Implement the US8 UI in `static/app.js` and `static/style.css`: cents↔currency formatting (two decimals, dot), "Price" field, `@ 1.25` on lines, `Total:` text, shopper-only "Budget"/"Save budget" and "Over budget"

**Checkpoint**: Money is visible before and during the shop.

---

## Phase 11: User Story 9 - Members and list title (Priority: P2)

**Goal**: Rename the list, remove people, leave a list — access follows membership.

**Independent Test**: Rename, remove a member and let a member leave; check access and "My lists" after each change.

- [X] T044 [P] [US9] Write API acceptance tests for US-09.1–US-09.4 in `tests/test_us09.py`: `PATCH /api/lists/{id}` `{"title": "Weekend"}` → `200` trimmed (shopper only, member `403`, empty → `422`); `DELETE /api/lists/{id}/members/{user_id}` → `204`, then the removed user gets `403` and the list leaves their `GET /api/lists` while their items stay with their name; `POST /api/lists/{id}/leave` → `204`, shopper → `409`; removing a non-member → `404`, member actor → `403`; the removed user may rejoin
- [X] T045 [P] [US9] Write UI acceptance tests for US-09.5–US-09.7 in `tests/ui/test_us09.py`: list "Members" with each person's name; "Remove" next to every member but the shopper (shopper view); "Leave list" for members, after which the list closes and leaves "My lists" (survives reload); "New title" + "Rename" updates heading and "My lists"
- [X] T046 [US9] Implement `title` in `PATCH /api/lists/{id}`, `DELETE /api/lists/{id}/members/{user_id}` and `POST /api/lists/{id}/leave` in `app/routes.py` per `contracts/api.md`: the shopper cannot be removed → `409` (research.md R13); membership rows are deleted on remove/leave; log `member_removed` (removed person's name), `member_left` (`null`) and `list_renamed` (new title)
- [X] T047 [US9] Implement the US9 UI in `static/app.js` and `static/style.css`: "Members" list, "Remove" buttons, "Leave list" (closes the list, refreshes "My lists" in place), "New title"/"Rename"

**Checkpoint**: Lists stay controllable as people come and go.

---

## Phase 12: User Story 10 - Hand over the shopper role (Priority: P2)

**Goal**: The shopper passes the list to a member; all shopper rights move.

**Independent Test**: Hand the list over, check `owner_id`, member order and that shopper-only rights moved.

- [X] T048 [P] [US10] Write API acceptance tests for US-10.1–US-10.3 in `tests/test_us10.py`: `PUT /api/lists/{id}/owner` `{"user_id": <member>}` → `200` with the new `owner_id`, `members` = new shopper, then old members, then the former shopper last; Anna then gets `403` marking bought and finishing trips while Bob can do both and items keep their authors; non-member user id → `422`; member actor → `403`; unknown list → `404`
- [X] T049 [P] [US10] Write UI acceptance tests for US-10.4–US-10.5 in `tests/ui/test_us10.py`: "Members" shows `Anna (shopper)`; "Make shopper" button per other member; after clicking it the page shows the member view (no checkboxes, no "Finish shopping", "Leave list" appears); the new shopper opening the list sees "Finish shopping"
- [X] T050 [US10] Implement `PUT /api/lists/{id}/owner` in `app/routes.py` per `contracts/api.md`: target must be a current member (`422` otherwise), shopper only (`403` otherwise); swap roles — target `shopper`, former shopper `member` with a fresh last `joined_seq` ("as if they had just joined", research.md R7); rights follow the role; log `shopper_changed` (new shopper's name)
- [X] T051 [US10] Implement the US10 UI in `static/app.js` and `static/style.css`: `(shopper)` suffix in "Members", "Make shopper" buttons, role-dependent re-render after handover

**Checkpoint**: P2 complete — trips, merge, categories, budget, membership and handover all work.

---

## Phase 13: User Story 11 - Often bought (Priority: P3)

**Goal**: See what the list buys most often and put it back on the list in one click.

**Independent Test**: Create trips with repeated items and check the "Often bought" ranking, its updates and one-click adding.

- [X] T052 [P] [US11] Write API acceptance tests for US-11.1–US-11.3 in `tests/test_us11.py`: `GET /api/lists/{id}/frequent` → at most 5 entries `{name, trips, quantity}` grouped case-insensitively by name, `name` spelled as in the newest trip containing it, sorted by trips desc then quantity desc then name (case-insensitive) asc; no trips → `[]`; non-member → `403`
- [X] T053 [P] [US11] Write UI acceptance tests for US-11.4–US-11.6 in `tests/ui/test_us11.py`: list "Often bought" showing `Milk: 3 trips` / `Milk: 1 trip` with "Add to list" per entry (adds quantity 1 for the current user, merging per US-06 — two clicks give one `Milk (2)` line); after "Finish shopping" the list refreshes without reload
- [X] T054 [US11] Implement `GET /api/lists/{id}/frequent` in `app/routes.py` per `contracts/api.md` (grouping by name only at this stage — US-14 adds units): aggregate over all `trip_items` of the list, cap 5, shopper and members may read
- [X] T055 [US11] Implement the US11 UI in `static/app.js` and `static/style.css`: "Often bought" list with trip/quantity labels and "Add to list" buttons, refreshed in place after finishing a trip

**Checkpoint**: Convenience layer on top of trip history works.

---

## Phase 14: User Story 12 - Archive a list (Priority: P3)

**Goal**: Archive an unused list; it leaves "My lists", becomes read-only, keeps its history.

**Independent Test**: Archive a list, verify it is read-only, read its data, restore it and verify everything works again.

- [X] T056 [P] [US12] Write API acceptance tests for US-12.1–US-12.3 in `tests/test_us12.py`: new list `archived` `false`; `PATCH /api/lists/{id}` `{"archived": true}` → `200` (shopper only, member `403`, `"yes"` → `422`); on an archived list adding/changing/deleting items, marking bought, finishing a trip, re-adding a trip and joining all return `409` and change nothing, while reads (list, items, trips, summary, frequent) stay `200`; `{"archived": false}` restores everything
- [X] T057 [P] [US12] Write UI acceptance tests for US-12.4–US-12.5 in `tests/ui/test_us12.py`: "My lists" shows only non-archived lists, archived ones in "Archived lists" (each with "Open"); shopper's "Archive list"/"Restore list" toggles and moves the list between the two lists without reload; an open archived list shows "This list is archived." and no "Item name" field, no checkboxes, no item/History/Often bought buttons, no "Finish shopping"
- [X] T058 [US12] Implement the `archived` flag in `app/routes.py` per `contracts/api.md`: `PATCH /api/lists/{id}` accepts `{"archived": bool}` (shopper only); every existing write endpoint returns `409` and changes nothing on an archived list (item add/PATCH/DELETE, bought, finish trip, trip re-add, join; title/budget PATCH → `409` per research.md R14) while all reads keep working; log `list_archived`/`list_restored` (`null`) on real changes; later stories (US-16 comments write, US-17 restore, US-18 template use, US-15 unavailable) must respect the same rule
- [X] T059 [US12] Implement the US12 UI in `static/app.js` and `static/style.css`: "Archived lists" on home, "Archive list"/"Restore list" button, "This list is archived." text and hiding of all write controls when archived

**Checkpoint**: Archiving keeps "My lists" uncluttered without data loss.

---

## Phase 15: User Story 13 - Helpers (Priority: P3)

**Goal**: Make a member a helper so two people can tick items off and finish trips together.

**Independent Test**: Promote a member to helper, verify they can mark items bought and finish trips, demote them and verify the rights are gone.

- [X] T060 [P] [US13] Write API acceptance tests for US-13.1–US-13.4 in `tests/test_us13.py`: every `members` entry carries `role`; `PUT /api/lists/{id}/members/{user_id}/role` with `{"role": "helper"}`/`{"role": "member"}` → `200` with the new role (shopper only; `"shopper"` → `422`; user not in list or the shopper → `404`; member actor → `403`); a helper may mark bought and finish trips (and gets `403` on budget/rename/archive/remove/handover/other-people's items); after a handover the new shopper is `shopper` and the former is `member`; a removed/left helper who rejoins is a `member`
- [X] T061 [P] [US13] Write UI acceptance tests for US-13.5–US-13.6 in `tests/ui/test_us13.py`: "Members" shows `Bob (helper)`; "Make helper"/"Make member" buttons toggle the suffix; helpers see checkboxes and "Finish shopping" but no "Budget" field, and see "Leave list" like members
- [X] T062 [US13] Implement the `role` lifecycle in `app/routes.py` per `contracts/api.md`: `PUT /api/lists/{id}/members/{user_id}/role` (shopper only); extend `PUT /api/items/{id}/bought` and `POST /api/lists/{id}/trips` to shoppers AND helpers; rejoining always inserts role `member` (research.md R7); no activity entries for role changes
- [X] T063 [US13] Implement the US13 UI in `static/app.js` and `static/style.css`: `(helper)` suffix, "Make helper"/"Make member" buttons, role-dependent visibility of checkboxes and "Finish shopping" for helpers

**Checkpoint**: Two shoppers at once — duties split cleanly.

---

## Phase 16: User Story 14 - Units (Priority: P3)

**Goal**: Quantities carry a unit (`pcs`, `kg`, `l`, `pack`) so `2` of flour means something.

**Independent Test**: Add items with different units, check merging respects units and the display format.

- [X] T064 [P] [US14] Write API acceptance tests for US-14.1–US-14.4 in `tests/test_us14.py`: unit default `pcs`, `g`/`KG` → `422` on add and PATCH; merge only within the same unit (`Milk` in `l` + `Milk` in `pcs` → two items `201`; same unit merges `200`); trip items carry `unit` and re-add uses it (US-14.3); `GET /api/lists/{id}/frequent` groups by name AND unit, entries include `unit`, ties on trips and quantity sorted by unit asc (US-14.4)
- [X] T065 [P] [US14] Write UI acceptance tests for US-14.5–US-14.6 in `tests/ui/test_us14.py`: select "Unit" (pcs, kg, l, pack in order; "pcs" default; back to "pcs" after "Add"); `pcs` items display as before (`Milk`, `Milk (3)`), other units always show quantity + unit (`Flour (1 kg)`, `Flour (2 kg)`) everywhere including "Often bought" (`Flour, kg: 2 trips`); "Add to list" adds in the entry's unit and merges into the same line
- [X] T066 [US14] Implement the `unit` field in `app/routes.py` per `contracts/api.md`: `POST`/`PATCH` items (default `pcs`, enum), merge key includes unit (via `merge_or_create` T008), trip snapshot and re-add carry it, `frequent` groups by name + unit with the unit tie-break
- [X] T067 [US14] Implement the US14 UI in `static/app.js` and `static/style.css`: "Unit" select, the unit-aware quantity display rule everywhere an item shows a quantity, unit-aware "Often bought" labels

**Checkpoint**: Quantities are unambiguous; merging stays correct across units.

---

## Phase 17: User Story 15 - Not available (Priority: P3)

**Goal**: Note out-of-stock items; they leave "To buy", stay visible, and come back after a trip.

**Independent Test**: Mark items unavailable, check they leave "To buy", are excluded from the summary and come back after finishing a trip.

- [X] T068 [P] [US15] Write API acceptance tests for US-15.1–US-15.4 in `tests/test_us15.py`: `PUT /api/items/{id}/unavailable` → `200` for shopper and helpers, `403` for members, `"maybe"` → `422`, unknown id → `404`, archived list → `409`; marking unavailable clears `bought` and vice versa; summary excludes unavailable items from `to_buy`, `bought` and `unpriced` (US-15.3); unavailable items are never merged into (`201`); finishing a trip sets `unavailable = false` on all items that stay (a refused `409` trip changes nothing)
- [X] T069 [P] [US15] Write UI acceptance tests for US-15.5–US-15.6 in `tests/ui/test_us15.py`: list "Not available" visible to everyone; "Not available" button on every "To buy" item and "Back to list" on "Not available" items (shopper/helpers only, no checkbox there); after "Finish shopping" a previously unavailable item is back in "To buy" without reload
- [X] T070 [US15] Implement the `unavailable` flag in `app/routes.py` per `contracts/api.md`: `PUT /api/items/{id}/unavailable` (shopper + helpers), mutual exclusion with `bought` in both directions, summary exclusions (research.md R15), merge exclusion, trip-finish reset of remaining items; log `item_unavailable`/`item_available` only on real flips
- [X] T071 [US15] Implement the US15 UI in `static/app.js` and `static/style.css`: "Not available" list, "Not available"/"Back to list" buttons with role-dependent visibility, in-place refresh

**Checkpoint**: Out-of-stock items are tracked without polluting the money figures.

---

## Phase 18: User Story 16 - Comments on items (Priority: P3)

**Goal**: Discuss items right in the list; finished trips keep the discussion.

**Independent Test**: Comment on an item, read the thread, verify counts and that finished trips keep the comments.

- [X] T072 [P] [US16] Write API acceptance tests for US-16.1–US-16.4 in `tests/test_us16.py`: `POST /api/items/{id}/comments` → `201` with trimmed text 1–300 (empty/301+ → `422`), `403` for non-members, `404` unknown/deleted item, `409` when archived; `GET /api/items/{id}/comments` oldest first; item JSON `comments` count updates; a finished trip's items carry `comments: [{text, author_name}]` snapshot, oldest first
- [X] T073 [P] [US16] Write UI acceptance tests for US-16.5 in `tests/ui/test_us16.py`: "Comments" button on every "To buy"/"Bought" item opens list "Comments" in place (only one at a time) with "Comment" field + "Send"; after "Send" the comment appears, the field clears and the line shows `2 comments`; in an archived list the button stays but there is no field and no "Send"
- [X] T074 [US16] Implement `POST /api/items/{id}/comments` and `GET /api/items/{id}/comments` in `app/routes.py` per `contracts/api.md`: anyone in the list may read/write (writing `409` when archived); `comments` count derived by join (data-model.md); the trip-finish snapshot stores `comments_json` (research.md R10); no activity entries for comments
- [X] T075 [US16] Implement the US16 UI in `static/app.js` and `static/style.css`: "Comments" buttons, the in-place "Comments" panel (single open item), "Send" refresh, comment counts on item lines

**Checkpoint**: In-list discussion works and survives trips.

---

## Phase 19: User Story 17 - Restore deleted items (Priority: P3)

**Goal**: An author gets a mistakenly deleted item back, with its comments — or merged into a same-name line.

**Independent Test**: Delete and restore an item, check the deleted list, the merge-on-restore case and the permission rules.

- [X] T076 [P] [US17] Write API acceptance tests for US-17.1–US-17.5 in `tests/test_us17.py`: `GET /api/lists/{id}/deleted` → deleted items last-deleted-first with `deleted_at`, absent from items/summary/trips; every request to a deleted item except restore → `404`; `POST /api/items/{id}/restore` → `200` with the same id, all fields and comments, `bought`/`unavailable` `false`; restore onto an existing same-author+name+unit to-buy item merges by the merge rule (cap 99, urgent-OR) and destroys the deleted row and its comments; non-author → `403`, not-deleted/unknown → `404`, archived → `409`
- [X] T077 [P] [US17] Write UI acceptance tests for US-17.6 in `tests/ui/test_us17.py`: list "Recently deleted" (last deleted first, name with quantity + author name, everyone sees it); own items have "Restore" (hidden when archived), moving the item back to "To buy" without reload; other people's items have no "Restore"
- [X] T078 [US17] Implement `GET /api/lists/{id}/deleted` and `POST /api/items/{id}/restore` in `app/routes.py` per `contracts/api.md` (DELETE has been a soft delete since US-03/T022): restore clears `deleted_at` with flags reset, or merges via `merge_or_create` and hard-deletes the deleted row and its comments (research.md R5); log `item_restored` (item name)
- [X] T079 [US17] Implement the US17 UI in `static/app.js` and `static/style.css`: "Recently deleted" list with role- and archive-aware "Restore" buttons and in-place refresh

**Checkpoint**: Accidental deletions are recoverable.

---

## Phase 20: User Story 18 - Templates (Priority: P3)

**Goal**: Save a list's to-buy items as a private template and fill any of your lists from it in one click.

**Independent Test**: Save a template from a list, use it in another list, check the merge rule and privacy.

- [X] T080 [P] [US18] Write API acceptance tests for US-18.1–US-18.4 in `tests/test_us18.py`: `POST /api/lists/{id}/templates` → `201` snapshot of the not-bought, not-unavailable items of all authors in list order (name trimmed 1–60 else `422`; nothing to buy → `409`; works when archived; non-member → `403`); `GET /api/templates` returns only the caller's, creation order; `POST /api/lists/{id}/templates/{template_id}/use` → `200` with all list items, added as items of the current user with the merge rule, never urgent on their own, `409` when archived; `DELETE /api/templates/{id}` → `204`; another user's template id → `404`
- [X] T081 [P] [US18] Write UI acceptance tests for US-18.5–US-18.6 in `tests/ui/test_us18.py`: "Template name" + "Save as template"; list "Templates" with `Weekly: 2 items`/`Weekly: 1 item`, "Use" (hidden when archived) and "Delete template"; "Use" fills "To buy" without reload
- [X] T082 [US18] Implement the four template endpoints in `app/routes.py` per `contracts/api.md`: `templates`/`template_items` snapshot tables, privacy by owner, use applies `merge_or_create` with `urgent = false`; log `template_used` (template name) — no `item_added` entries
- [X] T083 [US18] Implement the US18 UI in `static/app.js` and `static/style.css`: "Template name"/"Save as template" (visible when archived), "Templates" list with "Use"/"Delete template", in-place refresh

**Checkpoint**: Repeat shopping across lists is one click away.

---

## Phase 21: User Story 19 - Urgent items (Priority: P3)

**Goal**: Mark what is needed today; urgent items lead "To buy".

**Independent Test**: Mark items urgent, check summary count, merge/restore urgency rules and display order.

- [X] T084 [P] [US19] Write API acceptance tests for US-19.1–US-19.3 in `tests/test_us19.py`: `urgent` default `false`, `POST`/`PATCH` accept bools (`"maybe"`/`null` → `422`, non-author → `403`); merging ORs urgency (new urgent into not-urgent, not-urgent into urgent keeps it; restore-merge too); trip re-adds and template uses are never urgent on their own but make an urgent merge target stay urgent; summary `urgent` counts not-bought, not-unavailable urgent items
- [X] T085 [P] [US19] Write UI acceptance tests for US-19.4–US-19.5 in `tests/ui/test_us19.py`: urgent lines show "Urgent" and come first in "To buy" (stable otherwise, also under a category filter); "Mark as urgent"/"Not urgent" buttons on own "To buy" items only; other people's urgent items have neither button
- [X] T086 [US19] Implement the `urgent` field in `app/routes.py` per `contracts/api.md`: `POST`/`PATCH` items, the urgent-OR rule inside `merge_or_create` (T008) for all callers, trip/template items inserted with `urgent = false`, and `urgent` in the summary (research.md R15)
- [X] T087 [US19] Implement the US19 UI in `static/app.js` and `static/style.css`: urgent-first stable sort of "To buy" (respecting the category filter), "Urgent" text on lines, "Mark as urgent"/"Not urgent" toggle buttons

**Checkpoint**: Prioritisation works on top of the finished item model.

---

## Phase 22: User Story 20 - Activity (Priority: P3)

**Goal**: See who did what in the list — the last 50 changes, newest first.

**Independent Test**: Perform actions, read the activity log, verify order, subjects, the 50-entry cap and that refused requests add nothing.

**Depends on**: every preceding story (its actions are the logged events).

- [X] T088 [P] [US20] Write API acceptance tests for US-20.1–US-20.6 in `tests/test_us20.py`: `GET /api/lists/{id}/activity` → last 50 entries newest first (`{id, at, user_name, action, subject}`); exact `action`/`subject` pairs for the whole US-20 table (add/merge, delete, restore, bought/unbought, unavailable/available, trip finished/re-added, template used, joined/left/removed, shopper changed, renamed, archived, restored); one entry per successful change only — repeated flags, joining twice and every refused (`401`/`403`/`404`/`409`/`422`) request add nothing; cap at 50 (US-20.6)
- [X] T089 [P] [US20] Write UI acceptance tests for US-20.7 in `tests/ui/test_us20.py`: list "Activity" newest first as `Bob: added Milk`, with the exact action texts from `contracts/ui.md` ("added", "deleted", … "restored the list"); after "Delete" the first line becomes `Bob: deleted Milk` without reload
- [X] T090 [US20] Implement `GET /api/lists/{id}/activity` in `app/routes.py` per `contracts/api.md` (`ORDER BY id DESC LIMIT 50`, readable by shopper/members including archived, `403` for non-members) and audit every existing `log_activity` call site in `app/routes.py` against the US-20 table: correct action, correct subject, exactly one entry per successful change, nothing for refused or no-op requests (research.md R9)
- [X] T091 [US20] Implement the US20 UI in `static/app.js` and `static/style.css`: "Activity" list with the action-code → text mapping and in-place refresh after any action

**Checkpoint**: Transparency log complete — all 20 stories functional.

---

## Phase 23: Polish & Cross-Cutting Concerns

**Purpose**: Verify the whole feature against the contracts and success criteria.

- [X] T092 [P] Audit `static/app.js`, `static/style.css` and `static/index.html` against the FR-023 label checklist in `spec.md` and `contracts/ui.md`: every label, button text and list name verbatim; every field has a `<label>`/`aria-label`; every named list has an `aria-label`; fix any drift in `static/app.js`
- [X] T093 [P] Review `app/routes.py` against the Invariants in `data-model.md`: merge never crosses authors/units/bought/unavailable/deleted state and caps at 99; `NOT (bought AND unavailable)`; exactly one shopper per list; trip/template snapshots immutable; nothing in-memory-only (SC-003)
- [X] T094 Run the full API validation from `quickstart.md` (scenarios 1–13) against a fresh temp `SHOPPING_DB` with a `TestClient` script; fix any discrepancy in `app/routes.py`
- [X] T095 Run the full UI validation from `quickstart.md` (scenarios 1–10) with the pytest-playwright suite (or a background server); fix any discrepancy in `static/app.js`
- [X] T096 Run the whole suite `python -m pytest tests/` and confirm SC-001..SC-008 and the Edge Cases list in `spec.md` are covered; add missing cases to the story test files
- [X] T097 Persistence check (SC-003): restart the app on the same `SHOPPING_DB` and verify lists, items, trips, templates, comments and activity are unchanged

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies — start immediately
- **Foundational (Phase 2)**: depends on Setup — BLOCKS all user stories
- **User Stories (Phases 3–22)**: depend on Foundational; executed in priority order P1 (US1–US4) → P2 (US5–US10) → P3 (US11–US20). They run sequentially, not in parallel: every story extends the same two files, `app/routes.py` and `static/app.js`.
- **Polish (Phase 23)**: after all story phases

### User Story Dependencies (cumulative by design)

- **US1**: Foundational only
- **US2**: US1 (lists) · **US3**: US2 · **US4**: US2
- **US5**: US4 (bought items) · **US6**: US2 + US5 (merge + trips) · **US7**: US2/US5/US6 (items, trips, merge)
- **US8**: US2 (prices) + US5 (trip total) · **US9**: US1 (memberships) · **US10**: US9 (Members list UI)
- **US11**: US5 (trips) · **US12**: US2–US6 (guards existing writes) · **US13**: US9 + US4/US5 (roles extend bought/trip rights)
- **US14**: US2/US6/US11 (units extend items, merge, frequent) · **US15**: US4/US5/US8 (flags, trips, summary)
- **US16**: US2/US5/US12 (items, trip snapshots, archive rule) · **US17**: US3 (soft delete) + US6 (merge)
- **US18**: US2/US6/US12 (items, merge, archive rule) · **US19**: US2/US6/US8/US17 (items, merge, summary, restore-merge)
- **US20**: all stories before it — its events are produced by every earlier action

### Within Each User Story

1. Test tasks (API + UI) are written FIRST and must fail — they define the acceptance criteria
2. Then backend (`app/routes.py`) and frontend (`static/app.js`/`style.css`) — different files, can run in parallel
3. Story checkpoint: run the story's two test files green before the next phase

### Parallel Opportunities

- **T001/T002** (Setup) and **T009/T010** (test fixtures ∥ frontend skeleton) run in parallel
- **T011** foundational smoke tests run in parallel with T009/T010
- Within every story phase: the API test task ∥ the UI test task ∥ (backend task ∥ frontend task) — four different files
- Across phases: never — `app/routes.py` and `static/app.js` are shared by all stories

### Parallel Example: User Story 2

```text
# Written together (both must fail first):
Task: "API acceptance tests US-02.1–US-02.5 in tests/test_us02.py"
Task: "UI acceptance tests US-02.6–US-02.7 in tests/ui/test_us02.py"

# Then implemented together (different files):
Task: "GET/POST /api/lists/{id}/items in app/routes.py"
Task: "Add form + To buy list in static/app.js, static/style.css"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 (Setup) and Phase 2 (Foundational — CRITICAL, blocks everything)
2. Complete Phase 3 (US1) → **STOP and VALIDATE**: register, create, share, join a list via API and UI
3. Demo-ready increment: a shared, ID-addressed family list

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. P1 group (US1→US4): shared lists with owned, buyable items — the core product
3. P2 group (US5→US10): trips, merge, categories, budget, membership, handover — a complete shop
4. P3 group (US11→US20): frequent items, archive, helpers, units, unavailable, comments, restore, templates, urgent, activity — the full story bundle
5. Polish (Phase 23): contract audits + quickstart validation

Each story adds value without breaking previous stories; every phase ends with its test files green.

---

## Notes

- [P] tasks = different files, no dependencies on incomplete tasks
- [Story] labels map tasks to US-01..US-20 for traceability (spec.md acceptance scenarios US-NN.x)
- Tests first: write the story's test files, watch them fail, then implement (plan.md Testing)
- Every API path, status code, JSON field and UI label comes from `contracts/api.md` / `contracts/ui.md`, which copy `stories/US-92.md` and `stories/CONTRACT.md` verbatim — never paraphrase them
- Never run a server in the foreground; use `TestClient` or the background pytest-playwright fixture (constitution)
- Commit after each task or logical group; stop at any checkpoint to validate the story independently
