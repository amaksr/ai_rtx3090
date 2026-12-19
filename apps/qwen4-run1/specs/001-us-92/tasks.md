---

description: "Task list for Family Shopping List (US-01..US-20), branch 001-us-92"
---

# Tasks: Family Shopping List (US-01..US-20)

**Input**: Design documents from `specs/001-us-92/` — `plan.md`, `spec.md` (20 user stories with priorities and 120 acceptance criteria US-01.1…US-20.7), `research.md` (decisions R1–R14), `data-model.md` (entities + SQLite schema), `contracts/api.md` (31 endpoints), `contracts/ui.md` (labels, named lists, behavior), `quickstart.md` (validation scenarios)

**Prerequisites**: plan.md and spec.md (required), research.md, data-model.md, contracts/, quickstart.md — all present.

**Tests**: Included — explicitly required by the feature specification: SC-001 demands 100% of the acceptance criteria pass through the automated suite, and `quickstart.md` fixes validation as `python -m pytest tests/ -q` covering the API contract endpoint by endpoint and the UI contract by accessible name (pytest-playwright). Per story, the test tasks come first and must fail before that story's implementation.

**Organization**: Tasks are grouped by user story so each story is an independently testable increment. Story labels [US1]…[US20] map to the spec.md user stories US-01…US-20 (P1: US-01–US-05, P2: US-06–US-10, P3: US-11–US-20). This feature ships as one combined story (US-92): the phase order follows the priorities, which is also the dependency order — later stories build on earlier ones.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: [US1]…[US20] — user story phase tasks only
- Every task description includes exact file paths

## Path Conventions

Existing skeleton per plan.md and the constitution (Principle III: extend, never replace; there is no `src/` or `backend/` folder):

- Backend: `app/db.py` (existing `get_db()` + new `init_db()` schema), `app/routes.py` (ALL 31 `/api` endpoints + shared helpers), `app/main.py` (FastAPI instance `app`, startup schema init)
- Frontend: `static/index.html`, `static/app.js`, `static/style.css` (vanilla, no build step, served at `GET /`)
- Tests: `tests/` — pytest API tests via `fastapi.testclient.TestClient` (`tests/test_usNN_*.py`) and pytest-playwright UI tests (`tests/test_ui_usNN.py`)
- Source of truth: `stories/US-92.md` and `stories/CONTRACT.md` (read only)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: The project skeleton already exists (FastAPI app, SQLite helper, empty `/api` router, static page). This phase only verifies it runs before any feature work.

- [X] T001 [P] Verify skeleton and environment from the project root: `python -c "from app.main import app"` succeeds; `fastapi.testclient.TestClient(app).get("/")` returns 200 with the content of `static/index.html`; `python -c "import fastapi, pydantic, uvicorn, pytest, httpx, pytest_playwright"` succeeds; confirm nothing beyond `requirements.txt` is needed (constitution Principle II)

**Checkpoint**: Skeleton runs; no feature code written yet.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Schema, auth, access-control, serialization, activity helpers, test harness and the frontend skeleton that ALL 20 user stories build on. Shared helpers implement the error precedence 401 → 404 → 403 → 409 (research R11).

**⚠️ CRITICAL**: No user story work may begin until T002–T009 are complete.

- [X] T002 Add `init_db()` to `app/db.py`: execute the full SQLite DDL from `specs/001-us-92/data-model.md` → "SQLite schema" with `CREATE TABLE IF NOT EXISTS` for all 9 tables (`users`, `lists`, `members`, `items`, `comments`, `trips`, `trip_items`, `templates`, `activity`) plus the 7 indexes (`members(list_id)`, `items(list_id)`, `items(author_id)`, `comments(item_id)`, `trips(list_id)`, `trip_items(trip_id)`, `activity(list_id)`); keep the existing `get_db()` unchanged
- [X] T003 Wire startup schema initialization in `app/main.py`: call `init_db()` from `app.db` at startup (module level or lifespan) so all tables exist before the first request and data survives restarts (SC-003, research R13); keep the existing `GET /` route, `/static` mount and router include unchanged
- [X] T004 Add the current-user auth dependency to `app/routes.py` (research R1): a FastAPI dependency that reads `Authorization: Bearer <token>`, looks the token up in `users` and raises `401` when missing or unknown (FR-002, US-01.2); every endpoint from the stories on uses it; tokens are generated with `secrets.token_urlsafe(24)` (≥ 16 chars)
- [X] T005 Add shared access helpers to `app/routes.py` (research R11): `now_utc()` returning `datetime.now(timezone.utc).isoformat()` (ISO 8601 UTC, FR-004); list lookup raising `404` for unknown ids; membership check raising `403` when the caller is neither shopper nor member (FR-003); shopper-role check raising `403`; archived-list write guard raising `409` and changing nothing (FR-073) — helpers only; endpoints call them in the order 401 → 404 → 403 → 409
- [X] T006 Add serialization helpers to `app/routes.py` producing exactly the objects of `specs/001-us-92/contracts/api.md` → "Objects": `user`, `list` (with `owner_name`, `budget`, `archived`), list-with-`members` (shopper first, then `members.seq` ascending, each `{id, name, role}` per FR-014/FR-078), `item` (all fields incl. the `comments` count), `comment`, `trip` (with `total` and snapshot items), `template`; booleans as JSON booleans, timestamps as the stored ISO strings
- [X] T007 Add the activity logging helper to `app/routes.py` (research R9): `log_activity(conn, list_id, user_id, action, subject)` inserting into `activity` inside the caller's write transaction; the 17 action codes exactly per the FR-129 table; `subject` is `None` where the table says `null`; refused (401/403/404/409/422) and no-op requests never call it (FR-130/FR-131)
- [X] T008 [P] Create `tests/conftest.py`: pytest fixtures — (a) an isolated database per test by pointing `app.db.DB_PATH` at a unique file under `tmp_path` and running `init_db()`, (b) a `client` fixture returning `fastapi.testclient.TestClient` over `app.main.app`, (c) helper functions to register a user (`POST /api/users`) and to create/join a list for test setup; no assertions in conftest
- [X] T009 [P] Build the frontend skeleton in `static/app.js`, `static/index.html` and `static/style.css` (research R12): `static/index.html` keeps `<main id="app">` and links `style.css` and `app.js`; `static/app.js` gets the state object (`token`, `me`, `lists`, `openListId`, `openList`, UI state `showCategory`, `openCommentsItemId`), an `api(path, options)` fetch wrapper that attaches `Authorization: Bearer` from `localStorage.shopping_token`, JSON-encodes bodies, shows failed statuses (401/403/404/409/422) in a visible status line and never calls `location.reload()`, and a render dispatcher choosing the signed-out view or the signed-in home; `static/style.css` gets minimal layout rules

**Checkpoint**: Foundation ready — schema, auth, access helpers, activity helper, test harness and page skeleton exist; user story implementation can now begin.
---

## Phase 3: User Story 1 - Users and shared lists (US-01) (Priority: P1) 🎯 MVP

**Goal**: A shopper registers without a password, creates a shared list, and family members join it with its ID; only members see and access the list.

**Independent Test**: Register two users, create a list with one, join it with the other via its ID, and verify membership and list access through both the API and the page (criteria US-01.1–US-01.7).

### Tests for User Story 1 (write first; must fail)

- [X] T010 [P] [US1] Write API tests for US-01.1–US-01.5 in `tests/test_us01_users_lists.py`: `POST /api/users` → 201 with trimmed `name` and token ≥ 16 chars; missing/empty/>40-char name → 422; `GET /api/me` and `GET /api/lists` with no/wrong token → 401, with valid token `GET /api/me` → 200; `POST /api/lists` → 201 with string `id` ≥ 8 chars, different per list, trimmed title, current user as owner; empty/>60-char title → 422; `GET /api/lists` returns only owned/joined lists; join is idempotent (second join 200, unchanged, one membership); unknown list id on join → 404; `GET /api/lists/{id}` for a non-joined user → 403; after joining, `members` lists shopper first, then the member (US-01.1–US-01.5, FR-008–FR-014)
- [X] T011 [P] [US1] Write UI tests for US-01.6–US-01.7 in `tests/test_ui_us01.py` (pytest-playwright, elements found by accessible name per FR-007): a new visitor enters "Your name", clicks "Start", is signed in; creates a list via "List title" + "Create list" and sees it in `<ul aria-label="My lists">`; "Open" shows the title as heading and the list ID as text; after a page reload the user is still signed in and the list is still there; a second user enters the ID into "List ID", clicks "Join list" and sees the list in "My lists" (FR-015–FR-017)

### Implementation for User Story 1

- [X] T012 [P] [US1] Implement user endpoints in `app/routes.py`: pydantic 2 `UserCreate` with `name` trimmed before the 1–40 length check via `field_validator(mode="before")` (research R2); `POST /api/users` (no auth needed) → 201 `{id, name, token}` with `secrets.token_urlsafe(24)` (FR-008); `GET /api/me` → 200 `{id, name}` (FR-009)
- [X] T013 [US1] Implement list endpoints in `app/routes.py`: `ListCreate` (`title` trimmed 1–60); `POST /api/lists` → 201, random URL-safe `id` from `secrets.token_urlsafe(8)` (≥ 8 chars, FR-011), current user as owner with a `members` row of role `shopper`; `GET /api/lists` → owned + joined lists in creation order, archived included (FR-012, R14.9); `GET /api/lists/{id}` → 200 with `members` per FR-014, 404 unknown, 403 not joined (US-01.5); `POST /api/lists/{id}/join` → 200 inserting a `member` row with `seq = max+1`, second join or joining one's own list is 200 and changes nothing, unknown → 404; first join logs `member_joined` with subject `null` (FR-013, FR-129)
- [X] T014 [P] [US1] Implement the signed-out and home views in `static/app.js`: signed-out view with a labeled "Your name" field and "Start" button that registers via `POST /api/users` and stores the token under `shopping_token` (FR-015, FR-006); signed-in home shows the user's name, "List title" + "Create list", "List ID" + "Join list", and `<ul aria-label="My lists">` with one `<li>` per non-archived list (title + "Open" button) (FR-016); "Open" renders the open-list view: title as heading, list ID as plain text, and a visible way back to "My lists" (FR-017); all actions update without a full reload (FR-007)

**Checkpoint**: US-01 complete — MVP demoable: two users share a list. All of US-01.1–US-01.7 pass.

---

## Phase 4: User Story 2 - Items in a list (US-02) (Priority: P1)

**Goal**: Members add what they need to the shared list with quantity and note; the shopper sees everything in creation order with author names.

**Independent Test**: A member adds items with quantity and note via the API and via the form, and reads them back in creation order (criteria US-02.1–US-02.7).

### Tests for User Story 2 (write first; must fail)

- [X] T015 [P] [US2] Write API tests for US-02.1–US-02.5 in `tests/test_us02_items.py`: member adds an item → 201 with quantity 1, note `null`, the member as author; explicit quantity 3 + note returns them; name trimmed; missing/empty/>100-char name, quantity 0, 100, 1.5 or "abc", note > 200 chars → 422; `GET /api/lists/{id}/items` returns all authors' items in creation order with author names; non-member read/add → 403; unknown list → 404; items survive a restart (new `TestClient` against the same DB file) (FR-018–FR-022)
- [X] T016 [P] [US2] Write UI tests for US-02.6–US-02.7 in `tests/test_ui_us02.py`: an open list shows `<ul aria-label="To buy">` (fixed heading, not the list title) with rows like `Milk (3)` including note and author name; quantity 1 shows as `Milk` without `(1)`; adding via "Item name"/"Quantity"/"Note"/"Add" shows the item with the user's name without a reload and resets all fields (FR-023–FR-025)

### Implementation for User Story 2

- [X] T017 [P] [US2] Implement item endpoints in `app/routes.py`: `ItemCreate` (`name` trimmed 1–100; `quantity: int = Field(1, ge=1, le=99)`; `note: str | None` max 200, default `null` — pydantic 2 lax mode rejects 0, 100, 1.5, "abc" with 422, research R2); `GET /api/lists/{id}/items` → 200 active items in creation order (`ORDER BY id`) with author names (FR-018–FR-020); `POST /api/lists/{id}/items` → 201 new item (plain insert; merging arrives with US-06), logging `item_added` with subject = item name (FR-129)
- [X] T018 [P] [US2] Implement the add form and "To buy" in `static/app.js`: labeled "Item name" text, "Quantity" number default 1, "Note" text and "Add" button (FR-023); `<ul aria-label="To buy">` rendering the name as `Milk` / `Milk (3)` (quantity > 1), the author's name and the note if any (FR-024); after "Add", re-render without reload and clear the fields (FR-025)

**Checkpoint**: US-02 complete — lists hold items from every member.

---

## Phase 5: User Story 3 - Edit and delete your own items (US-03) (Priority: P1)

**Goal**: Authors change or remove their own requests; nobody else can touch them.

**Independent Test**: The author changes and deletes their items; another member and the shopper are refused; the UI buttons appear only on the author's items (criteria US-03.1–US-03.7).

### Tests for User Story 3 (write first; must fail)

- [X] T019 [P] [US3] Write API tests for US-03.1–US-03.4 in `tests/test_us03_edit_delete.py`: author `PATCH`es quantity to 5 → 200 with the name unchanged; a new name is trimmed; empty name or quantity 0 → 422; fields absent from the body stay unchanged and `"note": null` clears the note (R3 via `model_fields_set`); author `DELETE` → 204 and the item is gone from the list; shopper or another member changing/deleting someone else's item → 403 with the item unchanged; unknown item id on `PATCH`/`DELETE` → 404 (FR-026–FR-028)
- [X] T020 [P] [US3] Write UI tests for US-03.5–US-03.7 in `tests/test_ui_us03.py`: own item shows "Increase quantity" → `Milk (2)`; "Decrease quantity" returns `Milk` and is disabled at quantity 1; the change survives a page reload; "Delete" removes the item from "To buy" and it stays gone after a reload; items of other people have none of the three buttons (FR-029)

### Implementation for User Story 3

- [X] T021 [P] [US3] Implement item edit/delete in `app/routes.py`: `ItemPatch` with optional `name`, `quantity`, `note` and the same validation as on add; `PATCH /api/items/{id}` — author only (anyone else, shopper included → 403, FR-028), unknown → 404, apply only the keys present in the body via `model_fields_set` (R3) → 200 updated item; `DELETE /api/items/{id}` — author only → 204, soft delete by setting `deleted_at` (research R6; the restore endpoints arrive with US-17), logging `item_deleted` with subject = item name (FR-129)
- [X] T022 [P] [US3] Implement ownership controls in `static/app.js`: on the user's own "To buy" items render buttons "Increase quantity" (PATCH quantity+1), "Decrease quantity" (disabled when quantity is 1, PATCH quantity−1) and "Delete" (DELETE, then re-render); render none of them on other people's items; every action updates without a reload (FR-029, US-03.5–US-03.7)

**Checkpoint**: US-03 complete — item ownership enforced in API and UI.

---

## Phase 6: User Story 4 - The shopper marks items as bought (US-04) (Priority: P1)

**Goal**: The shopper ticks items off in the shop; the family sees what is already bought.

**Independent Test**: The shopper toggles the bought flag via the API and via checkboxes in the UI; a member is refused (criteria US-04.1–US-04.6).

### Tests for User Story 4 (write first; must fail)

- [X] T023 [P] [US4] Write API tests for US-04.1–US-04.3 in `tests/test_us04_bought.py`: a new item has `bought` `false`; the shopper `PUT {"bought": true}` on a member's item → 200 and the flag shows in the item list, `{"bought": false}` reverts it; a member → 403; `{"bought": "maybe"}` → 422; unknown item id → 404; repeating the current value → 200 unchanged and adds no activity entry (FR-131, R14.6, FR-030/FR-031)
- [X] T024 [P] [US4] Write UI tests for US-04.4–US-04.6 in `tests/test_ui_us04.py`: the shopper sees a checkbox per "To buy" item; checking moves the item to `<ul aria-label="Bought">` and unchecking moves it back; the state survives a page reload; a member sees the "Bought" list without checkboxes, including items the shopper bought

### Implementation for User Story 4

- [X] T025 [P] [US4] Implement the bought endpoint in `app/routes.py`: `BoughtFlag` with `bought: bool` (strict — `"maybe"` and `null` → 422); `PUT /api/items/{id}/bought` — shopper only for now (helpers are allowed from US-13 on, FR-080), unknown item → 404 → 200 item; log `item_bought` / `item_unbought` (subject = item name) only when the value actually changes (FR-031, FR-129)
- [X] T026 [P] [US4] Implement the bought UI in `static/app.js`: a checkbox on every "To buy" item for the shopper; `<ul aria-label="Bought">` listing the bought items; check/uncheck re-renders both lists without a reload (FR-032); members see "Bought" but no checkboxes (US-04.6)

**Checkpoint**: US-04 complete — the add → buy loop works.

---

## Phase 7: User Story 5 - Finish a shopping trip (US-05) (Priority: P1)

**Goal**: The shopper finishes the trip; bought items leave the list and become a frozen trip in "History".

**Independent Test**: With bought and unbought items, the shopper finishes a trip and verifies the trip contents, the remaining list and the "History" list (criteria US-05.1–US-05.6).

### Tests for User Story 5 (write first; must fail)

- [X] T027 [P] [US5] Write API tests for US-05.1–US-05.4 in `tests/test_us05_trips.py`: with two bought and one unbought item, `POST /api/lists/{id}/trips` → 201 with exactly the two bought items and the list keeps only the unbought one; with no bought items → 409, no trip, nothing changes; a member → 403 on finishing but 200 on reading trips; a non-joined user → 403 on both; trips come newest first; trip items keep quantity, note and author name; bought items are hard-deleted (they never appear under deleted items); remaining items get `unavailable` `false` (FR-096); the trip `total` equals Σ price×quantity; exactly one `trip_finished` activity entry with the item names joined `", "` (FR-033–FR-035, FR-129)
- [X] T028 [P] [US5] Write UI tests for US-05.5–US-05.6 in `tests/test_ui_us05.py`: "Finish shopping" is visible for the shopper, disabled while "Bought" is empty and enabled after an item is checked; members do not see it; after finishing, "Bought" is empty and `<ul aria-label="History">` shows the new trip first with the `YYYY-MM-DD` date and "2 items"; the result survives a page reload; no step performs a full reload (FR-036–FR-038)

### Implementation for User Story 5

- [X] T029 [P] [US5] Implement trip endpoints in `app/routes.py`: `POST /api/lists/{id}/trips` — shopper only (members → 403, FR-033); no bought items → 409 and zero changes; otherwise in one transaction: snapshot every bought item into `trips` + `trip_items` (all current item fields incl. category, unit, price, plus the `comments` JSON snapshot `[{text, author_name}]` oldest first per FR-102 — the comments table already exists), compute `total` = Σ price×quantity (FR-053), hard-delete the bought items and their comments (R6), set `unavailable = false` on all remaining items (FR-096), log one `trip_finished` with subject = item names joined `", "`; `GET /api/lists/{id}/trips` → 200 trips newest first (`ORDER BY id DESC`) readable by shopper and members (FR-034)
- [X] T030 [P] [US5] Implement the trip UI in `static/app.js`: "Finish shopping" button for the shopper only, `disabled` while "Bought" is empty (FR-036); `<ul aria-label="History">` with one `<li>` per trip newest first: the `finished_at` date part as `YYYY-MM-DD` and "1 item" / "N items" (FR-037); after finishing, re-render "Bought" and "History" without a reload (FR-038)

**Checkpoint**: US-05 complete — the core loop add → buy → finish trip → history works end to end. All P1 stories done.

---

## Phase 8: User Story 6 - Merge duplicates and re-add from history (US-06) (Priority: P2)

**Goal**: A repeated request by the same author becomes one line; a past trip goes back on the list in one click.

**Independent Test**: Add the same name twice as the same author and verify one merged line; re-add a trip and verify the merge behaviour (criteria US-06.1–US-06.6).

### Tests for User Story 6 (write first; must fail)

- [X] T031 [P] [US6] Write API tests for US-06.1–US-06.4 in `tests/test_us06_merge_readd.py`: "Milk" ×2 then "  milk " ×3 by the same user → second request 200 with the same id and quantity 5, one Milk line (US-06.1); merging 98+5 caps at 99 (US-06.2); onto a bought item or another author's item → 201 new item (US-06.3); `POST /api/trips/{id}/readd` of a trip with Milk ×2 + Eggs ×1 by a member who has Milk ×1 → 200 with all list items: Milk ×3 and Eggs ×1; unknown trip → 404; non-joined user → 403; the merged item's note stays unchanged (FR-039–FR-041)
- [X] T032 [P] [US6] Write UI tests for US-06.5–US-06.6 in `tests/test_ui_us06.py`: adding "milk" in the form while the user's "Milk" is in "To buy" updates the one line to `Milk (2)` instead of adding a second; "Add all again" on a "History" entry puts the trip's items into "To buy" without a page reload (FR-042, FR-043)

### Implementation for User Story 6

- [X] T033 [P] [US6] Implement the merge rule and trip re-add in `app/routes.py`: helper `merge_target(conn, list_id, author_id, name, unit)` per research R7 (same list, same author, active, not bought, not unavailable, same unit, `lower(trimmed name)` equal); refactor `POST /api/lists/{id}/items` to return 200 with the existing item on a hit — `quantity = min(existing + requested, 99)`, note/category/price unchanged, `urgent = existing OR incoming` (FR-039/FR-040, FR-123) — and to log `item_added` also when merged; `POST /api/trips/{id}/readd` — member of the trip's list required (403 otherwise), adds every trip item with its quantity, note, category, unit and price through the merge helper (trip items are never urgent on insert), returns 200 with all items of the list, unknown trip → 404, logs one `trip_readded` with subject = item names joined `", "` (FR-041, FR-046, FR-087)
- [X] T034 [P] [US6] Implement merge/re-add UI in `static/app.js`: after "Add", a merged 200 response updates the existing line in place instead of appending a duplicate (FR-042); "Add all again" button on every "History" `<li>` calling readd and re-rendering "To buy" and "History" without a reload (FR-043)

**Checkpoint**: US-06 complete — duplicate requests collapse; repeat shopping is quick.

---

## Phase 9: User Story 7 - Categories (US-07) (Priority: P2)

**Goal**: Every item has a category; the shopper views "To buy" one category at a time to walk the shop aisle by aisle.

**Independent Test**: Add items with different categories, filter "To buy" by category, and verify the add form's category select (criteria US-07.1–US-07.5).

### Tests for User Story 7 (write first; must fail)

- [X] T035 [P] [US7] Write API tests for US-07.1–US-07.3 in `tests/test_us07_categories.py`: a new item has category `Other`; an item added with `Dairy` returns it; `PATCH` changes it to `Bakery`; `Fish` or `dairy` → 422 on adding and on changing; trip items keep their category and re-adding a trip gives items the same category (FR-046); merging into an existing item keeps the existing item's category (FR-045, US-07.3)
- [X] T036 [P] [US7] Write UI tests for US-07.4–US-07.5 in `tests/test_ui_us07.py`: adding "Milk" with category "Dairy" shows "Dairy" in its "To buy" line and "Category" goes back to "Other" after "Add"; with Milk in Dairy and Bread in Bakery, choosing "Bakery" in "Show category" leaves only Bread in "To buy" and "All categories" shows both again; "Bought" always shows all bought items (FR-047–FR-049)

### Implementation for User Story 7

- [X] T037 [P] [US7] Implement category support in `app/routes.py`: `category: Literal["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"] = "Other"` on `ItemCreate` and `ItemPatch` (any other value or case → 422, FR-044); verify the trip snapshot stores category and `POST /api/trips/{id}/readd` passes the trip item's category through (both already wired in T029/T033 — adjust if a field is missing)
- [X] T038 [P] [US7] Implement category UI in `static/app.js`: "Category" select in the add form with the six categories in FR-044 order and "Other" selected by default, reset to "Other" after "Add" (FR-047); every item line in "To buy" and "Bought" shows its category (FR-048); select "Show category" above "To buy" with "All categories" first, then the six categories, filtering only "To buy" client-side (FR-049)

**Checkpoint**: US-07 complete — categories organise the shop visit.

---

## Phase 10: User Story 8 - Prices and budget (US-08) (Priority: P2)

**Goal**: Items carry an expected price and the list a budget; the page shows the total and an over-budget indicator.

**Independent Test**: Add priced items, read the summary, set a budget and verify "Over budget" in the UI (criteria US-08.1–US-08.6).

### Tests for User Story 8 (write first; must fail)

- [X] T039 [P] [US8] Write API tests for US-08.1–US-08.4 in `tests/test_us08_price_budget.py`: a new item has price `null`; added with 125 returns it; `PATCH` changes it; `"price": null` clears it; −1, 100001, 1.5 or "abc" → 422 (FR-050); summary with Milk ×2 @ 125 not bought, Bread @ 200 bought, Eggs unpriced → `to_buy` 250, `bought` 200, `unpriced` 1, `budget` `null`, `over_budget` `false` (US-08.2); shopper `PATCH`es budget 400 → the list returns it and the summary has `over_budget` `true`, `null` clears it, a member → 403, budget 0 → 422 (US-08.3); trip items keep their price and the trip `total` is Σ price×quantity (US-08.4, FR-053)
- [X] T040 [P] [US8] Write UI tests for US-08.5–US-08.6 in `tests/test_ui_us08.py`: adding "Milk" quantity 2 with price "1.25" shows `@ 1.25` in its line and `Total: 2.50` on the page; the shopper enters 2.00 in "Budget" and clicks "Save budget" → the page shows "Over budget", also after a reload; a member sees no "Budget" field (FR-054–FR-057)

### Implementation for User Story 8

- [X] T041 [P] [US8] Implement price, budget and summary in `app/routes.py`: `price: int | None` bounded 0–100000 on `ItemCreate` and `ItemPatch` (`"price": null` clears, FR-050); new endpoint `PATCH /api/lists/{id}` accepting `"budget": int | null` (1–10000000 or null, `null` clears) — shopper only (member/helper → 403), unknown → 404, no activity entry for budget (FR-051); `GET /api/lists/{id}/summary` → 200 `{to_buy, bought, unpriced, budget, over_budget}` as one SQL aggregate over active items per FR-052 and research R10 (`over_budget` true when a budget is set and `to_buy + bought` exceeds it); trip items already carry price from T029 — verify
- [X] T042 [P] [US8] Implement money UI in `static/app.js`: "Price" number field in the add form in currency units with two decimals (empty = no price; convert `1.25` → 125 cents client-side, R14.10), cleared after "Add" (FR-054); priced items show `@ 1.25` (FR-055); the open list shows the text `Total: 2.50` — `to_buy + bought` with two decimals and a dot (FR-056); shopper-only "Budget" number field + "Save budget" button (empty field clears) and the text "Over budget" when the summary says so (FR-057); members see none of these controls

**Checkpoint**: US-08 complete — money planning works in API and UI.

---

## Phase 11: User Story 9 - Members and list title (US-09) (Priority: P2)

**Goal**: The shopper renames the list and removes people; a member can leave, so the list stays with the people who use it.

**Independent Test**: Rename the list, remove a member, let a member leave, and verify access changes and UI updates (criteria US-09.1–US-09.7).

### Tests for User Story 9 (write first; must fail)

- [X] T043 [P] [US9] Write API tests for US-09.1–US-09.4 in `tests/test_us09_members_title.py`: shopper `PATCH {"title": ...}` → 200 with the trimmed title, also in `GET /api/lists/{id}`; member → 403; empty title → 422 (US-09.1); shopper removes Bob → 204, Bob then gets 403 on the list and its items, the list leaves Bob's `GET /api/lists`, and Bob's items stay in the list with Bob's name (US-09.2, FR-059/FR-061); Bob leaves → 204 and he is no longer in `members`; the shopper leaving → 409; removing a non-member → 404; a member removing someone → 403 (US-09.3, FR-060); removing the shopper as target → 409 (R14.1); a removed user joins again with the list ID and reads the items (US-09.4); activity entries `list_renamed` (subject = new title), `member_removed` (subject = removed person), `member_left` (subject `null`) per FR-129
- [X] T044 [P] [US9] Write UI tests for US-09.5–US-09.7 in `tests/test_ui_us09.py`: the shopper sees Anna and Bob in `<ul aria-label="Members">` and clicks "Remove" next to Bob → he disappears without a reload; Bob clicks "Leave list" → the list is gone from Bob's "My lists", also after a reload; the shopper enters "Weekend" in "New title" + "Rename" → heading and "My lists" show "Weekend" (FR-062–FR-064)

### Implementation for User Story 9

- [X] T045 [P] [US9] Implement member/title endpoints in `app/routes.py`: extend `PATCH /api/lists/{id}` with `"title"` (trim 1–60, shopper only, member → 403, FR-058; log `list_renamed` with subject = new title only when the title changes); `DELETE /api/lists/{id}/members/{user_id}` — shopper only (others → 403), removes the member row → 204, target not a member → 404, target is the shopper → 409 (R14.1), log `member_removed` with subject = removed person's name; `POST /api/lists/{id}/leave` — member → 204 removing their row, shopper → 409 (FR-060), non-member → 403 (R14.2), log `member_left` with subject `null`; removed/left users lose access everywhere (the T005 membership check covers it) and the list leaves their `GET /api/lists` (FR-061)
- [X] T046 [P] [US9] Implement member management UI in `static/app.js`: `<ul aria-label="Members">` with one `<li>` per person in `members` order (FR-062); for the shopper, "Remove" next to every member except the shopper (FR-063); for non-shoppers, "Leave list" — after it the list closes and leaves "My lists" without a reload (FR-063); shopper-only "New title" field + "Rename" button, afterwards heading and "My lists" update (FR-064)

**Checkpoint**: US-09 complete — membership and the title are manageable.

---

## Phase 12: User Story 10 - Hand over the shopper role (US-10) (Priority: P2)

**Goal**: The shopper hands the list to a family member; all shopper powers move cleanly.

**Independent Test**: Hand the list to another member and verify the new shopper can buy and finish, the former shopper cannot, and the members order changes (criteria US-10.1–US-10.5).

### Tests for User Story 10 (write first; must fail)

- [X] T047 [P] [US10] Write API tests for US-10.1–US-10.3 in `tests/test_us10_handover.py`: Anna hands over to Bob → 200 with `owner_id` of Bob and `members` = Bob, then Carl, then Anna (former shopper last, as if just joined, US-10.1, FR-065); after the handover Anna gets 403 marking an item bought and finishing a trip while Bob can do both, and Anna's items keep their author (US-10.2, FR-066); handing over to a non-member → 422; a member doing it → 403; unknown list → 404 (US-10.3); one `shopper_changed` activity entry with subject = new shopper's name
- [X] T048 [P] [US10] Write UI tests for US-10.4–US-10.5 in `tests/test_ui_us10.py`: "Members" shows `Anna (shopper)` first and Bob without "(shopper)"; Anna clicks "Make shopper" next to Bob → her page shows no checkboxes and no "Finish shopping" but shows "Leave list"; Bob, opening the list, sees "Finish shopping" (FR-067, FR-068)

### Implementation for User Story 10

- [X] T049 [P] [US10] Implement handover in `app/routes.py`: `PUT /api/lists/{id}/owner` with `{"user_id": int}` — shopper only (others → 403); in one transaction: target's `members` row becomes `shopper`, former shopper's row becomes `member` with a fresh `seq = max+1` so it comes last (R5), sync `lists.owner_id`, items keep authors and `bought` flags (FR-066); target not a member → 422; unknown list → 404; → 200 list with `members`; log one `shopper_changed` with subject = new shopper's name (FR-065, FR-129)
- [X] T050 [P] [US10] Implement handover UI in `static/app.js`: the shopper's own entry in "Members" renders as `Anna (shopper)` (FR-067); for the shopper, "Make shopper" next to every other member — after it, re-render the whole open list from the fresh state so the former shopper sees the member view: no checkboxes, no "Finish shopping", "Leave list" present (FR-068); no full reload

**Checkpoint**: US-10 complete — shopper powers transfer cleanly.

---

## Phase 13: User Story 11 - Often bought (US-11) (Priority: P3)

**Goal**: Members see what the list buys most often and put it back on with one click.

**Independent Test**: Finish trips containing repeated items and verify the "Often bought" entries, their order and the "Add to list" button (criteria US-11.1–US-11.6).

### Tests for User Story 11 (write first; must fail)

- [X] T051 [P] [US11] Write API tests for US-11.1–US-11.3 in `tests/test_us11_frequent.py`: with Milk in three trips (once spelled "milk"), Bread in two and Eggs in one, `GET /api/lists/{id}/frequent` returns Milk, Bread, Eggs with their trip counts and total quantities, Milk spelled as in the newest trip (US-11.1); at most 5 entries; equal trips → larger quantity first; equal quantities → name decides (US-11.2, FR-069); a list without trips → `[]`; a non-joined user → 403 (US-11.3)
- [X] T052 [P] [US11] Write UI tests for US-11.4–US-11.6 in `tests/test_ui_us11.py`: after two trips with Milk and one with Bread, `<ul aria-label="Often bought">` shows `Milk: 2 trips` first and `Bread: 1 trip` second; "Add to list" next to Milk adds it to "To buy", a second click shows one merged `Milk (2)` line (US-11.5, FR-071); after the shopper finishes a trip with Eggs, "Often bought" shows Eggs without a page reload (US-11.6)

### Implementation for User Story 11

- [X] T053 [P] [US11] Implement the frequent endpoint in `app/routes.py`: `GET /api/lists/{id}/frequent` — member required (outsider → 403); one SQL aggregate over `trip_items` joined to `trips` per research R10: group by `lower(name)`, `trips` = COUNT(DISTINCT trip_id), `quantity` = SUM(quantity), `name` spelled as in the newest trip containing the group, `ORDER BY trips DESC, quantity DESC, lower(name) ASC LIMIT 5` (FR-069; the `unit` refinement arrives with US-14/FR-088)
- [X] T054 [P] [US11] Implement the often-bought UI in `static/app.js`: `<ul aria-label="Often bought">` with one `<li>` per entry in API order as `Milk: 3 trips` / `Milk: 1 trip` and a button "Add to list" (FR-070); the button adds the item with quantity 1 for the current user through the merge rule and re-renders without a reload; "Often bought" refreshes after "Finish shopping" (FR-071, US-11.6)

**Checkpoint**: US-11 complete — repeat shopping is one click per entry.

---

## Phase 14: User Story 12 - Archive a list (US-12) (Priority: P3)

**Goal**: The shopper archives a list no longer in use; it leaves "My lists" read-only, history is kept, and restore brings it back.

**Independent Test**: Archive a list, verify all write requests are refused with 409 while reads keep working, then restore it and add an item again (criteria US-12.1–US-12.5).

### Tests for User Story 12 (write first; must fail)

- [X] T055 [P] [US12] Write API tests for US-12.1–US-12.3 in `tests/test_us12_archive.py`: a new list has `archived` `false`; the shopper `PATCH {"archived": true}` → 200 with `archived` `true`; a member → 403; `"archived": "yes"` → 422 (US-12.1); in the archived list, adding/changing/deleting an item, marking bought or unavailable, finishing a trip, re-adding a trip, joining, using a template, restoring an item and writing a comment all → 409 and change nothing, while reading the list, items, trips, summary, frequent, deleted, comments and activity works (US-12.2, FR-073, edge cases); saving a template still works (FR-114); `PATCH /api/lists/{id}` itself never 409s — that is the restore path (R14.5); after restore, adding an item → 201 (US-12.3); `GET /api/lists` still returns archived lists (FR-074); activity entries `list_archived` / `list_restored` with subject `null`
- [X] T056 [P] [US12] Write UI tests for US-12.4–US-12.5 in `tests/test_ui_us12.py`: "Archive list" moves the list from `<ul aria-label="My lists">` to `<ul aria-label="Archived lists">` without a reload; the archived list shows "This list is archived.", no "Item name" field, no checkboxes, no buttons on items, no "Finish shopping", no "Add all again", no "Add to list", no "Restore", no "Use"; the "Comments" button stays but there is no "Comment" field and no "Send"; "Restore list" moves it back to "My lists" (FR-075–FR-077, FR-106, FR-113, FR-121)

### Implementation for User Story 12

- [X] T057 [P] [US12] Implement archiving in `app/routes.py`: extend `PATCH /api/lists/{id}` with `"archived": bool` (strict, shopper only, FR-072); log `list_archived` / `list_restored` only when the value actually changes (FR-131); apply the T005 archived-write guard (409, change nothing) to every write endpoint: item add/patch/delete, `PUT .../bought`, `PUT .../unavailable`, trip finish, trip readd, join, template use, item restore, comment write — reads, `PATCH /api/lists/{id}`, leave, remove-member, role and owner are NOT guarded (R14.5, FR-073, edge cases list)
- [X] T058 [P] [US12] Implement archive UI in `static/app.js`: split home lists into `<ul aria-label="My lists">` (non-archived only) and `<ul aria-label="Archived lists">`, both with title + "Open" (FR-075); shopper sees "Archive list" or "Restore list" in the open list; after it, the lists re-render without a reload (FR-076); archived open view is read-only per FR-077 and contracts/ui.md → "Global rules": text "This list is archived.", add form hidden, no checkboxes or item/History/Often bought/Recently deleted/Templates buttons, "Comments" panel without "Comment"/"Send"

**Checkpoint**: US-12 complete — archived lists are read-only with working restore.

---

## Phase 15: User Story 13 - Helpers (US-13) (Priority: P3)

**Goal**: The shopper makes a member a helper so both can tick items off in the shop; everything else stays with the shopper.

**Independent Test**: Make a member a helper, verify they can mark items bought and finish trips but not change the budget or rename the list, then demote them back (criteria US-13.1–US-13.6).

### Tests for User Story 13 (write first; must fail)

- [X] T059 [P] [US13] Write API tests for US-13.1–US-13.4 in `tests/test_us13_helpers.py`: `PUT /api/lists/{id}/members/{user_id}/role` with `{"role": "helper"}` then `{"role": "member"}` → 200 with the new role in `members`; role `shopper` → 422; user not in the list or the shopper as target → 404; a member acting → 403 (US-13.1, FR-079); a helper marks someone else's item bought and finishes a trip, and once a `member` again gets 403 for both (US-13.2, FR-080); a helper gets 403 on budget, rename, archive, remove member, handover, and changing/deleting someone else's item (US-13.3); after handover to helper Bob: Bob is `shopper`, Anna is `member` and gets 403 marking bought; a removed helper who joins again is a `member` (US-13.4, FR-081)
- [X] T060 [P] [US13] Write UI tests for US-13.5–US-13.6 in `tests/test_ui_us13.py`: "Make helper" next to Bob → "Members" shows `Bob (helper)` and the button becomes "Make member"; clicking it shows Bob without "(helper)"; a helper sees checkboxes and "Finish shopping" (a checked item moves to "Bought", finishing puts the trip in "History") but no "Budget" field, and sees "Leave list" (FR-082–FR-084)

### Implementation for User Story 13

- [X] T061 [P] [US13] Implement roles in `app/routes.py`: `RoleChange` model accepting only `"helper"` or `"member"` (anything else incl. `shopper` → 422); `PUT /api/lists/{id}/members/{user_id}/role` — shopper only (others → 403), target not in the list or is the shopper → 404, → 200 list with `members`; no activity entry (not in the FR-129 table); relax `PUT /api/items/{id}/bought`, `PUT /api/items/{id}/unavailable` and `POST /api/lists/{id}/trips` from shopper-only to shopper-or-helper (FR-080); handover sets the new shopper's role to `shopper` and the former shopper's to `member` (already per R5 — verify); joining always creates `member` (FR-078/FR-081)
- [X] T062 [P] [US13] Implement helper UI in `static/app.js`: members render with their role — `Bob (helper)`, `Anna (shopper)` (FR-082, FR-067); for the shopper, "Make helper" next to every member, or "Make member" next to a helper (FR-083); helpers get the checkboxes and "Finish shopping" exactly like the shopper but no shopper-only controls (no "Budget", no rename/archive/remove/role/handover buttons) and they see "Leave list" (FR-084); all re-renders without a reload

**Checkpoint**: US-13 complete — the helper role splits shopping duties.

---

## Phase 16: User Story 14 - Units (US-14) (Priority: P3)

**Goal**: Quantities carry units (kg, l, pack); merging only happens within the same unit and units show everywhere an item appears.

**Independent Test**: Add items in different units, verify merging only within the same unit, and check unit display everywhere an item is shown (criteria US-14.1–US-14.6).

### Tests for User Story 14 (write first; must fail)

- [X] T063 [P] [US14] Write API tests for US-14.1–US-14.4 in `tests/test_us14_units.py`: a new item has unit `pcs`; added with `kg` returns it; `PATCH` changes it to `pack`; `g` or `KG` → 422 on adding and on changing (FR-085); with Milk ×2 in `l`, adding Milk in `pcs` → 201 second item, adding Milk ×3 in `l` → 200 quantity 5 of the first (US-14.2, FR-086); trip items keep their unit and re-adding Flour ×2 `kg` onto Flour ×1 `kg` + Flour ×1 `pcs` gives Flour ×3 `kg` and leaves the `pcs` item at 1 (US-14.3, FR-087); after two trips with Flour `kg` and one with Flour `pcs`, frequent has two Flour entries — `kg` with 2 trips first, then `pcs` with 1 trip (US-14.4, FR-088)
- [X] T064 [P] [US14] Write UI tests for US-14.5–US-14.6 in `tests/test_ui_us14.py`: adding "Flour" quantity 2 unit "kg" shows `Flour (2 kg)` and "Unit" goes back to "pcs"; a 1 kg item shows `Flour (1 kg)` and "Increase quantity" makes it `Flour (2 kg)`; "Often bought" shows `Flour, kg: 1 trip` and "Add to list" adds into the same line, which then shows `Flour (3 kg)` (FR-089–FR-091)

### Implementation for User Story 14

- [X] T065 [P] [US14] Implement units in `app/routes.py`: `unit: Literal["pcs", "kg", "l", "pack"] = "pcs"` on `ItemCreate` and `ItemPatch` (wrong value or case → 422, FR-085); add the same-unit condition to the `merge_target` helper (FR-086 — same list, same author, active, not bought, not unavailable, same unit, name match); `POST /api/trips/{id}/readd` passes the trip item's unit (FR-087); extend `GET /api/lists/{id}/frequent` to group by `(lower(name), unit)`, include `unit` in every entry and sort ties by `unit` alphabetically (FR-088); trip snapshots already store unit — verify
- [X] T066 [P] [US14] Implement unit UI in `static/app.js`: "Unit" select in the add form with "pcs", "kg", "l", "pack" in this order and "pcs" default, reset after "Add" (FR-089); wherever an item shows a quantity — "To buy", "Bought", "Not available", "Recently deleted" — `pcs` renders as before (`Milk`, `Milk (3)`) and any other unit always renders quantity + unit (`Flour (1 kg)`, `Flour (2 kg)`) (FR-090); "Often bought" entries in a non-`pcs` unit render as `Flour, kg: 2 trips` and "Add to list" adds in the entry's unit (FR-091)

**Checkpoint**: US-14 complete — units make quantities meaningful everywhere.

---

## Phase 17: User Story 15 - Not available (US-15) (Priority: P3)

**Goal**: The shopper notes when the shop has no item; it leaves its own list, stays out of the money summary, and is retried on the next trip.

**Independent Test**: Mark items unavailable, verify the "Not available" list, the summary exclusions, no merging into them, and the reset when a trip is finished (criteria US-15.1–US-15.6).

### Tests for User Story 15 (write first; must fail)

- [X] T067 [P] [US15] Write API tests for US-15.1–US-15.4 in `tests/test_us15_unavailable.py`: a new item has `unavailable` `false`; the shopper sets it and a helper clears it → 200 each; a member → 403; `{"unavailable": "maybe"}` → 422; unknown item → 404 (US-15.1, FR-092); marking a bought item unavailable sets `bought` `false`, and marking an unavailable item bought sets `unavailable` `false` (US-15.2, FR-093); with Milk ×2 @ 125 to buy, Bread @ 200 unavailable and unpriced Eggs unavailable, the summary is `to_buy` 250, `bought` 0, `unpriced` 0 (US-15.3, FR-094); while Bob's Milk is unavailable his new Milk request → 201 (no merge, FR-095); after finishing a trip with another item, every remaining item has `unavailable` `false` (US-15.4, FR-096); activity entries `item_unavailable` / `item_available` and only their own entry per request (FR-130)
- [X] T068 [P] [US15] Write UI tests for US-15.5–US-15.6 in `tests/test_ui_us15.py`: "Not available" on Milk moves it from "To buy" to `<ul aria-label="Not available">`; "Back to list" moves it back; a member sees the item there without a "Back to list" button; items in "Not available" have no checkbox and no other buttons; after "Finish shopping" an unavailable Milk is in "To buy" again without a page reload (FR-097, FR-098)

### Implementation for User Story 15

- [X] T069 [P] [US15] Implement the unavailable flag in `app/routes.py`: `UnavailableFlag` model (`unavailable: bool` strict); `PUT /api/items/{id}/unavailable` — shopper or helper (member → 403), unknown → 404, archived → 409 → 200 item; enforce mutual exclusion in both flag endpoints: setting `unavailable` clears `bought`, setting `bought` clears `unavailable` (FR-093); log `item_unavailable` / `item_available` (subject = item name), only the request's own entry (FR-130); exclude unavailable items from `to_buy`, `bought` and `unpriced` in `GET /api/lists/{id}/summary` (FR-094); exclude unavailable items as merge targets in `merge_target` (FR-095); verify trip finish resets `unavailable` on remaining items (FR-096, wired in T029)
- [X] T070 [P] [US15] Implement the unavailable UI in `static/app.js`: `<ul aria-label="Not available">` listing items with `unavailable = true` (visible to everyone in the list, FR-097); "Not available" button on every "To buy" item and "Back to list" on every "Not available" item for the shopper and helpers only (FR-098); no checkbox or other buttons on "Not available" rows; members see the list without buttons; after "Finish shopping" re-render so reset flags show without a reload (US-15.6)

**Checkpoint**: US-15 complete — shop reality is represented and the summary stays honest.

---

## Phase 18: User Story 16 - Comments on items (US-16) (Priority: P3)

**Goal**: Family members discuss an item right in the list; the shopper asks "which one?" and gets answers; comments travel into finished trips.

**Independent Test**: Comment on an item, verify ordering, the comment count on the item line, the comments panel in the UI and the snapshot in a finished trip (criteria US-16.1–US-16.5).

### Tests for User Story 16 (write first; must fail)

- [X] T071 [P] [US16] Write API tests for US-16.1–US-16.4 in `tests/test_us16_comments.py`: Bob comments on Anna's item → 201 with the trimmed text and Bob as author; empty or >300-char text → 422 (US-16.1, FR-099); `GET /api/items/{id}/comments` returns comments oldest first and the item carries `comments` 2 after two comments, a new item 0 (US-16.2, FR-100/FR-102); a non-joined user → 403 on read and write; unknown or deleted item → 404 (US-16.3, R14.4); in an archived list writing → 409 and reading works (FR-101); after a trip is finished its item contains both comments with text and author name, oldest first (US-16.4, FR-102)
- [X] T072 [P] [US16] Write UI tests for US-16.5 in `tests/test_ui_us16.py`: "Comments" on Milk shows Bob's comment in `<ul aria-label="Comments">`; entering an answer and clicking "Send" shows both comments, empties "Comment", and Milk's line shows `2 comments`; only one item's comments are open at a time; in an archived list the panel shows comments but has no "Comment" field and no "Send" (FR-103–FR-106)

### Implementation for User Story 16

- [X] T073 [P] [US16] Implement comments in `app/routes.py`: `CommentCreate` (`text` trimmed 1–300); `POST /api/items/{id}/comments` — member of the item's list required (outsider → 403), deleted item → 404, archived → 409 → 201 `{id, text, author_id, author_name, created_at}` (FR-099); `GET /api/items/{id}/comments` — member required, oldest first (`ORDER BY id`), deleted item → 404 (FR-100); add the `comments` count to item serialization (FR-102); verify the trip snapshot written in T029 stores `[{text, author_name}]` oldest first (US-16.4); no activity entries for comments (not in the FR-129 table)
- [X] T074 [P] [US16] Implement the comments UI in `static/app.js`: "Comments" button on every item of "To buy" and "Bought" for everyone in the list (FR-103); opening an item shows `<ul aria-label="Comments">` with one `<li>` per comment oldest first (text + author name), a "Comment" text field and a "Send" button; only one item's comments open at a time (edge cases); after "Send" the comment appears and the field clears (FR-104); item lines show `1 comment` / `2 comments`, nothing at 0 (FR-105); archived lists keep the button but hide field and "Send" (FR-106)

**Checkpoint**: US-16 complete — discussion happens on the item itself.

---

## Phase 19: User Story 17 - Restore deleted items (US-17) (Priority: P3)

**Goal**: A member gets back an item deleted by mistake — unchanged, or merged into the matching item they already re-added.

**Independent Test**: Delete items, verify they appear in "Recently deleted" and nowhere else, then restore and verify the item or the merge result (criteria US-17.1–US-17.6).

### Tests for User Story 17 (write first; must fail)

- [X] T075 [P] [US17] Write API tests for US-17.1–US-17.5 in `tests/test_us17_restore.py`: Bob deletes Milk then Bread — both in `GET /api/lists/{id}/deleted` last-deleted first, neither in the items nor in the summary (US-17.1, FR-107/FR-108); changing, marking bought, commenting on or re-deleting a deleted item → 404 (US-17.2); Bob restores Milk → 200 with the same id, quantity, unit, category, price and comment count, back in the items and out of `deleted` (US-17.3, FR-109); Bob deletes Milk ×2, adds Milk ×3, restores the first → response is the second item with quantity 5, one Milk in the list, `deleted` empty (US-17.4, FR-110); shopper restoring Bob's item → 403; restoring a non-deleted or unknown id → 404; archived list → 409 (US-17.5, FR-111); activity `item_restored` also when merged
- [X] T076 [P] [US17] Write UI tests for US-17.6 in `tests/test_ui_us17.py`: "Delete" on Milk puts it in `<ul aria-label="Recently deleted">`; "Restore" on the user's own entry moves it back to "To buy" without a reload; items of other people in "Recently deleted" have no "Restore" button; an archived list has no "Restore" buttons (FR-112, FR-113)

### Implementation for User Story 17

- [X] T077 [P] [US17] Implement deleted list and restore in `app/routes.py`: `GET /api/lists/{id}/deleted` — member required → 200 deleted items (item fields + `deleted_at`) `ORDER BY deleted_at DESC, id DESC` (FR-108); `POST /api/items/{id}/restore` — author only (others → 403), unknown or not-deleted id → 404, archived → 409 (FR-111); restore path: if the author has a to-buy item with the same name and unit, merge per `merge_target` (quantity cap 99, `urgent = a OR b`) and hard-delete the restored row and its comments for good, responding 200 with the surviving item (FR-110, US-17.4); otherwise clear `deleted_at`, set `bought`/`unavailable` `false`, keep id, fields and comments, → 200 item (FR-109); log `item_restored` in both paths; verify deleted items are excluded from items, summary, merging and every non-restore request (FR-107 — guards from T021/T069/T073 cover this, adjust if a path leaks)
- [X] T078 [P] [US17] Implement the restore UI in `static/app.js`: `<ul aria-label="Recently deleted">` with one `<li>` per deleted item last-deleted first — name with quantity and the author's name (FR-112); "Restore" button only on the user's own entries, calling restore and re-rendering without a reload (FR-113); no "Restore" buttons in an archived list

**Checkpoint**: US-17 complete — accidental deletion is undone, merge case included.

---

## Phase 20: User Story 18 - Templates (US-18) (Priority: P3)

**Goal**: A member saves the to-buy items of a list as a private template and fills any of their lists from it in one click.

**Independent Test**: Save the items of a list as a template, use it in another list, and verify merge behaviour, privacy and deletion (criteria US-18.1–US-18.6).

### Tests for User Story 18 (write first; must fail)

- [X] T079 [P] [US18] Write API tests for US-18.1–US-18.4 in `tests/test_us18_templates.py`: in a list with Milk ×2 `l` @ 125 `Dairy`, bought Bread and unavailable Eggs, Bob saves template "Weekly" → 201 with the trimmed name and only Milk with all its fields (name, quantity, unit, note, category, price); empty name → 422 (US-18.1, FR-114/FR-115); saving from a list with nothing to buy → 409; a non-joined user → 403; `GET /api/templates` returns Bob's templates to Bob and none to Anna (US-18.2, FR-116/FR-119); Bob uses it in another list → items appear with Bob as author and the template's quantity/unit/category/price/note (US-18.3); using it where the user has Milk ×1 in the same unit merges to Milk ×3; using or deleting Anna's template → 404 for Bob; archived list → 409 on use; deleted template is gone (US-18.4, FR-117/FR-118); saving works in an archived list (FR-114); activity: one `template_used` with subject = template name and no `item_added` entries (FR-130)
- [X] T080 [P] [US18] Write UI tests for US-18.5–US-18.6 in `tests/test_ui_us18.py`: with Milk and Bread in "To buy", "Weekly" in "Template name" + "Save as template" → `<ul aria-label="Templates">` shows `Weekly: 2 items`; "Delete template" removes it; "Use" adds the template's items to "To buy" without a page reload; an archived list has no "Use" buttons (FR-120, FR-121)

### Implementation for User Story 18

- [X] T081 [P] [US18] Implement templates in `app/routes.py`: `TemplateCreate` (`name` trimmed 1–60); `POST /api/lists/{id}/templates` — member required (outsider → 403), saves the items not bought and not unavailable of the list from all authors in list order as a JSON snapshot `{name, quantity, unit, note, category, price}` → 201 template; nothing to buy → 409; works in archived lists; no activity entry (FR-114/FR-115); `GET /api/templates` → 200 the current user's templates in creation order (FR-116); `POST /api/lists/{id}/templates/{template_id}/use` — member of the list required, adds every template item as an item of the current user through `merge_target` (template items are never urgent on insert; merged into an urgent item it stays urgent), → 200 all items of the list, unknown or another user's template → 404 (privacy), archived → 409, logs one `template_used` with subject = template name (FR-117, FR-119, FR-123); `DELETE /api/templates/{id}` — owner only, another user's or unknown → 404, → 204 (FR-118)
- [X] T082 [P] [US18] Implement the templates UI in `static/app.js`: "Template name" text field + "Save as template" button in the open list (FR-120); `<ul aria-label="Templates">` with one `<li>` per template of the current user as `Weekly: 2 items` / `Weekly: 1 item` (FR-120); per template a "Use" button (hidden when archived) adding its items to "To buy" and a "Delete template" button, both re-rendering without a reload (FR-121)

**Checkpoint**: US-18 complete — weekly lists are rebuildable in one click.

---

## Phase 21: User Story 19 - Urgent items (US-19) (Priority: P3)

**Goal**: Members mark what is needed today; urgent items sort first and the summary counts them.

**Independent Test**: Mark items urgent, verify they sort first in "To buy", the summary count, and the merge behaviour for trips and templates (criteria US-19.1–US-19.5).

### Tests for User Story 19 (write first; must fail)

- [X] T083 [P] [US19] Write API tests for US-19.1–US-19.3 in `tests/test_us19_urgent.py`: a new item has `urgent` `false`; an item added with `true` returns it; the author changes it with `PATCH`; `"maybe"` or `null` → 422; someone else → 403 (US-19.1, FR-122); adding an urgent Milk onto the user's Milk makes it urgent; adding a non-urgent Milk onto it leaves it urgent; restoring an urgent Bread into a non-urgent Bread makes that one urgent (US-19.2, FR-123); with one urgent to-buy item, one bought, one unavailable and one non-urgent item, the summary has `urgent` 1 (FR-124); re-adding a trip with an urgent item gives an item that is not urgent (US-19.3); template use never inserts urgent items
- [X] T084 [P] [US19] Write UI tests for US-19.4–US-19.5 in `tests/test_ui_us19.py`: with Milk, Bread and Eggs in "To buy", "Mark as urgent" on Eggs orders Eggs, Milk, Bread and shows "Urgent" on it; "Not urgent" restores Milk, Bread, Eggs; the urgent-first order also holds when one category is shown; another person's urgent item is first and shows "Urgent" but has neither button (FR-125–FR-127)

### Implementation for User Story 19

- [X] T085 [P] [US19] Implement the urgent flag in `app/routes.py`: `urgent: bool = False` on `ItemCreate` and `ItemPatch` (strict — `"maybe"`/`null` → 422; only the author may PATCH it, FR-122); `merge_target` already ORs urgency (FR-123 — verify); trip readd and template use insert `urgent = false` but keep an existing urgent item urgent on merge (FR-123); add `"urgent": int` to `GET /api/lists/{id}/summary` — count of items urgent, not bought, not unavailable (FR-124)
- [X] T086 [P] [US19] Implement the urgent UI in `static/app.js`: urgent item lines show the text "Urgent" (FR-125); "To buy" renders urgent items first, keeping the previous order within urgent and within non-urgent items — a stable sort that also applies while one category is shown (FR-126); "Mark as urgent" / "Not urgent" button on the user's own "To buy" items only, calling PATCH and re-rendering without a reload (FR-127)

**Checkpoint**: US-19 complete — short trips start with the urgent things.

---

## Phase 22: User Story 20 - Activity (US-20) (Priority: P3)

**Goal**: Every list action is logged and readable newest first, so nobody has to ask who removed the milk.

**Independent Test**: Perform the actions from the FR-129 table and verify the activity entries, their order, subjects, the 50-entry limit, and that refused or no-op requests add nothing (criteria US-20.1–US-20.7).

### Tests for User Story 20 (write first; must fail)

- [X] T087 [P] [US20] Write API tests for US-20.1–US-20.6 in `tests/test_us20_activity.py`: Bob adds Milk, adds it again, deletes and restores it → `GET /api/lists/{id}/activity` newest first shows `item_restored`, `item_deleted`, `item_added`, `item_added`, each with Bob and subject Milk (US-20.1); marking bought, unavailable, available again, bought, not bought adds one entry each and repeating the last request adds nothing (US-20.2, FR-131); Carl joins twice and leaves, Anna removes Bob and (after Bob rejoins) hands over to Bob → `member_joined` once per joining, `member_left` by Carl, `member_removed` by Anna with subject Bob, `shopper_changed` by Anna with subject Bob (US-20.3); finishing a trip, re-adding it, using a template, renaming, archiving and restoring add exactly one entry each with the FR-129 subjects (US-20.4); refused (403/409/422) requests add nothing, a non-joined user gets 403 from the endpoint, an archived list is readable (US-20.5); after 55 added items exactly 50 entries remain, last added first (US-20.6, FR-128)
- [X] T088 [P] [US20] Write UI test for US-20.7 in `tests/test_ui_us20.py`: Bob adds Milk in the form → first line of `<ul aria-label="Activity">` is `Bob: added Milk`; after "Delete" it is `Bob: deleted Milk` — both without a page reload; the list updates after actions from other stories too (FR-132–FR-134)

### Implementation for User Story 20

- [X] T089 [P] [US20] Implement the activity endpoint and audit the log in `app/routes.py`: `GET /api/lists/{id}/activity` — member required (outsider → 403), readable in an archived list → 200 the last 50 entries newest first (`ORDER BY id DESC LIMIT 50`) as `{id, at, user_name, action, subject}` (FR-128); then audit every endpoint against the FR-129 table: exactly one entry per successful change-making request with the right action code and subject, none for refused/no-op requests, compound requests log only their own entry (FR-130/FR-131) — fix any missing or extra `log_activity` call from US-01…US-18
- [X] T090 [P] [US20] Implement the activity UI in `static/app.js`: `<ul aria-label="Activity">` with one `<li>` per entry newest first, formatted `Bob: added Milk` — person, colon, action text, subject if any (FR-132); action texts exactly per FR-133: `added`, `deleted`, `restored`, `bought`, `not bought`, `not available`, `available again`, `finished a trip`, `added a trip again`, `used template`, `joined`, `left`, `removed`, `made shopper`, `renamed the list to`, `archived the list`, `restored the list`; "Activity" re-renders after any action on the page without a reload (FR-134)

**Checkpoint**: US-20 complete — the log answers "who did what". All 20 stories implemented.

---

## Phase 23: Polish & Cross-Cutting Concerns

**Purpose**: End-to-end validation of the combined feature (SC-001…SC-008) and cross-story quality passes.

- [X] T091 Run the automated suite and the manual API validation scenarios 1–6 of `specs/001-us-92/quickstart.md` through `fastapi.testclient.TestClient` scripts (never a foreground server): all 120 acceptance criteria US-01.1…US-20.7 pass (SC-001); verify persistence across a restart (SC-003) by re-reading lists, items, trips, templates, budget and activity from a fresh app instance against the same `SHOPPING_DB`; fix defects found in `app/routes.py`
- [X] T092 Run the manual UI validation scenarios 1–7 of `specs/001-us-92/quickstart.md` with pytest-playwright (backgrounded `uvicorn app.main:app &` or the `live_server` fixture) against `static/app.js`: first-run flow (SC-002), second person joining, the full shopping cycle with 0 manual reloads (SC-004), ownership/role visibility, money display, all remaining sections, and the accessibility walk; fix defects found in `static/app.js`, `static/index.html`, `static/style.css`
- [X] T093 [P] Accessibility and label audit per FR-006/FR-007 across `static/app.js` and `static/index.html`: every input findable by its exact label ("Your name", "List title", "List ID", "Item name", "Quantity", "Note", "Category", "Unit", "Price", "Budget", "New title", "Template name", "Comment"); all 12 named lists present as elements with the exact `aria-label` ("My lists", "Archived lists", "To buy", "Bought", "Not available", "Recently deleted", "Members", "History", "Often bought", "Templates", "Activity", "Comments"); every button carries its exact story text; token only under `localStorage` key `shopping_token`
- [X] T094 [P] Error-handling and no-reload audit per contracts/ui.md → "Error handling" across `static/app.js`: failed requests (401/403/404/409/422) change nothing, are shown visibly in the status line, keep the user's input where possible, and never trigger a full reload; no `location.reload()` anywhere in `static/app.js`
- [X] T095 Final verification: run `python -m pytest tests/ -q` from the project root — all API and UI tests pass (SC-001); confirm no imports beyond `requirements.txt` in `app/` and no build artifacts in `static/`; clean up dead code left by refactors (e.g. superseded merge or guard code paths) in `app/routes.py`

**Checkpoint**: Feature complete and validated against every success criterion SC-001…SC-008.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none — the skeleton already exists; verify only
- **Foundational (Phase 2)**: depends on Setup; **BLOCKS all user stories** (schema, auth, access helpers, activity helper, test harness, page skeleton)
- **User Stories (Phases 3–22)**: all depend on Foundational; within the set, the phase order is the dependency order (see below)
- **Polish (Phase 23)**: depends on all user story phases

### User Story Dependencies

Because all backend code lives in `app/routes.py` and all frontend code in `static/app.js` (plan.md structure decision), stories share files; implement them in this order:

| Story | Depends on | Why |
|-------|-----------|-----|
| US-01 (P1) | Foundational | users, lists, membership — everything rests on it |
| US-02 (P1) | US-01 | items need lists and members |
| US-03 (P1) | US-02 | edit/delete act on items |
| US-04 (P1) | US-02 | bought flag acts on items |
| US-05 (P1) | US-04 | finishing a trip consumes bought items |
| US-06 (P2) | US-02, US-05 | merge rule extends add; re-add needs trips |
| US-07 (P2) | US-02 | category extends items |
| US-08 (P2) | US-02, US-05 | price extends items; trip `total` |
| US-09 (P2) | US-01 | rename/remove/leave act on membership |
| US-10 (P2) | US-09 | handover interacts with membership changes |
| US-11 (P3) | US-05 | often bought aggregates trip history |
| US-12 (P3) | US-01 + all write endpoints | archive guards every write route |
| US-13 (P3) | US-04, US-05 | helper powers cover bought/finish |
| US-14 (P3) | US-06, US-11 | unit refines merge and often-bought |
| US-15 (P3) | US-04, US-06, US-08 | flag interacts with bought, merge, summary |
| US-16 (P3) | US-02, US-05 | comments attach to items and trips |
| US-17 (P3) | US-03, US-06 | restore extends delete and the merge rule |
| US-18 (P3) | US-06, US-15 | template use merges; save filters unavailable |
| US-19 (P3) | US-06, US-08, US-17 | urgent touches merge, summary, restore |
| US-20 (P3) | US-01…US-18 | the log endpoint reads everything; audit fixes earlier gaps |

### Within Each User Story

- Test tasks (API + UI) are written first and must fail; they are independent of the implementation tasks and of each other
- Backend implementation (in `app/routes.py`) before the matching UI tasks where the UI consumes new fields — the UI task is written against the contract and can be built in parallel with the backend task (different files)
- Story complete (its tests green) before moving to the next story

### Parallel Opportunities

- **Setup/Foundational**: T008 (`tests/conftest.py`) and T009 (frontend skeleton) touch different files from the backend tasks T002–T007 and can run alongside them
- **Within every story phase**: the API-test task and the UI-test task run in parallel (different files); the backend track (`app/routes.py`) and the frontend track (`static/app.js`, `static/index.html`, `static/style.css`) run in parallel — the frontend is written against `contracts/api.md`, not against the backend code
- **Across stories**: US-02/US-07/US-08/US-09 touch disjoint feature areas but the same files — sequence them rather than parallelize; only stories whose tasks land in different files (e.g. a UI-only fix vs. an API-only fix) can overlap safely
- **Polish**: T093 and T094 are read/audit tasks on different concerns and can run in parallel

---

## Parallel Example: User Story 1

```bash
# Launch both test tasks together (different files):
Task: "Write API tests for US-01.1-US-01.5 in tests/test_us01_users_lists.py"
Task: "Write UI tests for US-01.6-US-01.7 in tests/test_ui_us01.py"

# Then run the two implementation tracks in parallel:
Backend track (app/routes.py):  T012 user endpoints  ->  T013 list endpoints
Frontend track (static/app.js): T014 signed-out view, home and open-list view
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (verify skeleton)
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1 — register, create list, join, open
4. **STOP and VALIDATE**: `tests/test_us01_users_lists.py` and `tests/test_ui_us01.py` pass; demo: two users share a list
5. Recommended MVP scope for a first demo: US-01; the first *useful* shopping demo is US-01 → US-05 (add → buy → finish trip → history), the complete P1 core loop

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. + US-01 → shared lists (MVP demo)
3. + US-02…US-05 → the full shopping loop (P1 complete)
4. + US-06…US-10 → merge/re-add, categories, money, membership, handover (P2 complete)
5. + US-11…US-20 → convenience, archive, roles, units, unavailable, comments, restore, templates, urgent, activity (P3 complete)
6. + Polish → validated against SC-001…SC-008
Each step adds value without breaking earlier stories; every phase ends with its story's tests green.

### Parallel Team Strategy

With multiple developers: one owns the backend track in `app/routes.py`, one owns the frontend track in `static/app.js`, and tests are written against the contracts by whoever is free — the contract documents (`contracts/api.md`, `contracts/ui.md`) are the coordination point, so no developer waits on another's code, only on the shared files' turn.

---

## Notes

- [P] tasks = different files, no dependencies on incomplete tasks
- [Story] labels map tasks to spec.md user stories US-01…US-20 for traceability
- Every endpoint path, status code, JSON field name, UI label and list name comes from `stories/US-92.md` / `stories/CONTRACT.md` via `contracts/` — when a task text and a story disagree, the story wins (constitution Principle I)
- Error precedence everywhere: 401 → 404 → 403 → 409 → success; validation 422 via pydantic before the handler runs (research R2/R11)
- Every write runs in one transaction including its activity insert; refused or no-op requests change nothing and log nothing (research R9/R11)
- Never start a server in the foreground; use `TestClient` or backgrounded uvicorn (constitution)
- Run Python as `python`; only `requirements.txt` packages; no build step
- Commit after each task or logical group; stop at any checkpoint to validate the story independently
