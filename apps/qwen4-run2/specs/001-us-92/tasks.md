---
description: "Task list for Family Shopping List (US-01..US-20)"
---

# Tasks: Family Shopping List (US-01..US-20)

**Input**: Design documents from `specs/001-us-92/` — spec.md, plan.md, research.md, data-model.md, quickstart.md, contracts/api.md, contracts/ui.md

**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/ — all present.

**Tests**: Included. The spec fixes the testing approach (research.md D11: `tests/test_api.py` with `fastapi.testclient.TestClient`, quickstart.md validation map; SC-001 requires all 120 acceptance criteria to pass), so each story phase carries an API-criteria test task. UI criteria (page-behavior scenarios) are verified by the quickstart.md walkthrough in the Polish phase.

**Organization**: Tasks are grouped by the 20 user stories of spec.md, in priority order (P1: US-01..US-05; P2: US-06, US-09, US-10, US-12, US-13, US-15, US-17, US-20; P3: US-07, US-08, US-11, US-14, US-16, US-18, US-19). Story labels `[US1]`..`[US20]` map to the spec's "User Story N" headings, which keep the original story IDs (User Story 1 = US-01, ..., User Story 13 = US-20, User Story 20 = US-19). US-92 asks for all parts in one delivery; the tiers order the work and keep each story independently testable.

**Source of truth**: `stories/US-92.md` and `stories/CONTRACT.md` (constitution I). Every API path, status code, JSON field name and UI label refers to the verbatim texts in spec.md and contracts/.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on incomplete tasks)
- **[Story]**: Which user story phase the task belongs to
- Exact file paths in every description

**File layout constraint** (research.md D6, constitution IV/V): all backend code goes into `app/routes.py`; all frontend code into `static/app.js` (+ `static/style.css`); all API tests into `tests/test_api.py`. These files are shared across stories, so tasks touching the same file run sequentially between phases; within a story phase the test task and the frontend task are on different files and run in parallel after the backend task.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm the existing skeleton is intact and the fixed stack is ready (constitution II/III: extend, do not rewrite).

- [X] T001 Verify the project skeleton per plan.md is present and unchanged (`app/main.py`, `app/db.py`, `app/routes.py`, `static/index.html`, `static/app.js`, `static/style.css`) and the fixed stack imports cleanly: run `python -c "import fastapi, pydantic, uvicorn, pytest"` from the project root; install nothing, add no package to `requirements.txt`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented — the SQLite schema, auth/access helpers, and the frontend scaffold.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 Create the full SQLite schema helper `init_db()` in `app/routes.py` — every `CREATE TABLE IF NOT EXISTS` statement and index from data-model.md (`users`, `lists`, `list_members`, `items`, `comments`, `trips`, `trip_items`, `templates`, `template_items`, `activity`), and call it once at startup by adding a FastAPI `lifespan` handler in `app/main.py` that calls `init_db()` (keep `app/main.py`'s existing routes and static mount exactly as they are; keep `app/db.py` untouched)
- [X] T003 Add the shared request helpers to `app/routes.py` per research.md D1–D5, D9: the `current_user` dependency (reads `Authorization: Bearer <token>`, looks the token up in `users`, raises `HTTPException(401)` when missing or unknown — used by every route except `POST /api/users`); `require_member(conn, list_id, user)` and `require_shopper(...)` access guards (non-member → `403`, unknown list → `404`); `ensure_not_archived(conn, list_id)` raising `409`; `log_activity(conn, list_id, user_id, action, subject)` inserting into `activity`; a `utc_now()` timestamp helper (`datetime.now(timezone.utc).isoformat(timespec="seconds")`); `secrets`-based id helpers (user token `token_urlsafe(16)`, list id `token_urlsafe(8)` with uniqueness check); pydantic 2 request-model/validation helpers that raise `422` exactly per spec.md Edge Cases; and the `list_payload`/`item_payload` row-to-dict helpers producing the exact JSON field names of contracts/api.md (item payload includes `created_at` ISO string and the `comments` count)
- [X] T004 [P] Scaffold the frontend in `static/app.js` and `static/style.css` per research.md D10 and contracts/ui.md: the state object (`{token, me, lists, openListId, list, items, ...}`), the `api(path, opts)` helper that adds the `Bearer` header from `localStorage.shopping_token`, token load/save under the key `shopping_token`, a render dispatch into `<main id="app">` that chooses between the sign-in view and the signed-in view, and the minimal base styles; no story-specific views yet

**Checkpoint**: Foundation ready — schema creates at startup, every authenticated route can reuse `current_user` and the guards, the page renders its two top-level views. User story implementation can now begin.

---
## Phase 3: User Story 1 - Users and shared lists (US-01) (Priority: P1) 🎯 MVP

**Goal**: Visitors register without a password, create shared lists with unguessable IDs, join lists by ID, and see the right lists and members — in the API and on the page.

**Independent Test**: Register a user, create a list, join it with a second user and verify both users see the list with the correct members; the sign-in flow works end to end in the page (quickstart.md scenario 1).

### Implementation for User Story 1

- [X] T005 [US1] Implement in `app/routes.py` per spec.md US-01 and contracts/api.md: `POST /api/users` (no auth; trimmed name 1–40 → `201` `{"id","name","token"}`, else `422`), `GET /api/me` (`200` `{"id","name"}`), `POST /api/lists` (trimmed title 1–60, creator is shopper, random id ≥8 chars → `201` list `{"id","title","owner_id","owner_name","budget":null,"archived":false}`), `GET /api/lists` (owned or joined, creation order), `POST /api/lists/{id}/join` (idempotent `200`; unknown `404`; inserts `list_members` row role `member`, `seq = max(seq)+1`) and `GET /api/lists/{id}` (`200` list plus `members`: shopper first with role `shopper`, then members in `seq` order with `id`, `name`, `role`; non-member `403`) — acceptance criteria US-01.1–US-01.5

### Tests and UI for User Story 1

- [X] T006 [P] [US1] Write API tests for criteria US-01.1–US-01.5 in `tests/test_api.py` using `fastapi.testclient.TestClient` with a temp `SHOPPING_DB` (env `SHOPPING_DB` set before importing `app.main`): registration trimming and `422` cases, `401` without/wrong token, list creation and id length/uniqueness, `GET /api/lists` visibility, join idempotence, member order, `404` unknown list, `403` non-member
- [X] T007 [P] [US1] Implement the US-01 views in `static/app.js` per contracts/ui.md: sign-in view (text field "Your name" + button "Start" → `POST /api/users`, save token); signed-in view (user's name, "List title"+"Create list", "List ID"+"Join list", list "My lists" with one item per list showing its title and an "Open" button); the open-list view showing the title as heading and the list ID as copyable text; every field with a `<label>`, every named list with `aria-label`; no page reload after any action — acceptance criteria US-01.6–US-01.7

**Checkpoint**: User Story 1 fully functional — register, create, join, browse; independently testable via T006 and quickstart.md scenario 1.

---

## Phase 4: User Story 2 - Items in a list (US-02) (Priority: P1)

**Goal**: Members add item requests with quantity and note to a shared list and read them back with author names.

**Independent Test**: Two users add items to one list with quantities and notes, read the list back in creation order with author names; the add form resets after adding.

### Implementation for User Story 2

- [X] T008 [US2] Implement in `app/routes.py` per spec.md US-02: `POST /api/lists/{id}/items` (`{"name","quantity"?,"note"?}`; name trimmed 1–100, quantity int 1–99 default 1, note ≤200 default `null`; member-or-shopper only, non-member `403`, unknown list `404`; plain create for now — merging arrives with US-06) and `GET /api/lists/{id}/items` (all live items of every author in creation order, each with `id`, `name`, `quantity`, `note`, `author_id`, `author_name`, `created_at`) — acceptance criteria US-02.1–US-02.5

### Tests and UI for User Story 2

- [X] T009 [P] [US2] Write API tests for criteria US-02.1–US-02.5 in `tests/test_api.py`: defaults on add, quantity/note round-trip, all `422` validation cases from US-02.2, creation order with author names, `403` for non-member reads and adds, `404` unknown list
- [X] T010 [P] [US2] Implement the US-02 views in `static/app.js`: the add form ("Item name", "Quantity" number default 1, "Note") with button "Add"; the fixed heading "To buy" plus a list element with `aria-label="To buy"` showing one item per line with name, author's name and note (name as `Milk (3)` when quantity > 1, `Milk` when 1); after "Add" the new item appears and the fields reset without a page reload — acceptance criteria US-02.6–US-02.7

**Checkpoint**: Items can be requested and read; the shared list has content.

---

## Phase 5: User Story 3 - Edit and delete your own items (US-03) (Priority: P1)

**Goal**: The author of an item can change its quantity or remove it; nobody else can.

**Independent Test**: The author changes and deletes their own item; the shopper and another member are refused with `403` and the item stays unchanged.

### Implementation for User Story 3

- [X] T011 [US3] Implement in `app/routes.py` per spec.md US-03: `PATCH /api/items/{id}` (author only — anyone else incl. the shopper gets `403`; accepts any of `"name"`, `"quantity"`, `"note"`, fields absent stay unchanged, `"note": null` clears, same validation as US-02; returns `200` and the updated item) and `DELETE /api/items/{id}` (author only, `204`; plain delete for now — US-17 turns it into a soft delete); unknown item `404` — acceptance criteria US-03.1–US-03.4

### Tests and UI for User Story 3

- [X] T012 [P] [US3] Write API tests for criteria US-03.1–US-03.4 in `tests/test_api.py`: author edits (trimming, `422` on empty name/quantity 0), author delete `204` and item gone, `403` for shopper and other members with the item unchanged, `404` unknown ids
- [X] T013 [P] [US3] Implement the US-03 controls in `static/app.js`: on the viewer's own items in "To buy" add buttons "Increase quantity", "Decrease quantity" (disabled when quantity is 1) and "Delete"; items of other people show none of these buttons; changes re-render without reload — acceptance criteria US-03.5–US-03.7

**Checkpoint**: Ownership protection works; the core request lifecycle (add → edit → delete) is complete.

---

## Phase 6: User Story 4 - The shopper marks items as bought (US-04) (Priority: P1)

**Goal**: The shopper ticks items off in the shop; bought items move to "Bought" and the family sees what is bought.

**Independent Test**: The shopper marks a member's item as bought and unmarks it again; the item moves between "To buy" and "Bought"; a member is refused with `403` and sees no checkboxes.

### Implementation for User Story 4

- [X] T014 [US4] Implement in `app/routes.py` per spec.md US-04: the `bought` column (already in the T002 schema; `false` for new items) included in every item payload, and `PUT /api/items/{id}/bought` with `{"bought": bool}` — shopper of the item's list only, for any item in it (member `403`, unknown item `404`, non-bool `422`); returns `200` and the item — acceptance criteria US-04.1–US-04.3

### Tests and UI for User Story 4

- [X] T015 [P] [US4] Write API tests for criteria US-04.1–US-04.3 in `tests/test_api.py`: new item `bought` false, shopper toggles bought true/false on a member's item, `403` for a member, `422` for `{"bought": "maybe"}`, `404` unknown item
- [X] T016 [P] [US4] Implement the US-04 views in `static/app.js`: for the shopper, a checkbox on each item in "To buy" — checking moves the item to a second list named "Bought", unchecking moves it back; members see the "Bought" list but no checkboxes; changes re-render without reload — acceptance criteria US-04.4–US-04.6

**Checkpoint**: The tick-off half of the shopping loop works.

---

## Phase 7: User Story 5 - Finish a shopping trip (US-05) (Priority: P1)

**Goal**: The shopper closes the trip: bought items leave the list into a recorded trip, and everyone sees the history.

**Independent Test**: With bought and unbought items, finish the trip and verify bought items are gone, the trip is recorded and shown in "History", and an empty "Bought" list refuses with `409`.

### Implementation for User Story 5

- [X] T017 [US5] Implement in `app/routes.py` per spec.md US-05 and data-model.md Trip/TripItem: `POST /api/lists/{id}/trips` (shopper only for now — helpers extend it in US-13; inside one `BEGIN IMMEDIATE` transaction: with no bought items return `409` and change nothing, else snapshot every bought item into `trip_items` (name, quantity, note, author_name; category/unit/price/comment columns added by later phases), delete those items from the list, insert the `trips` row with `finished_at`; returns `201` and the trip `{"id","finished_at","items":[{"name","quantity","note","author_name"}]}`) and `GET /api/lists/{id}/trips` (shopper and members, newest first) — acceptance criteria US-05.1–US-05.4

### Tests and UI for User Story 5

- [X] T018 [P] [US5] Write API tests for criteria US-05.1–US-05.4 in `tests/test_api.py`: finish with two bought + one unbought item (items of the trip returned, list keeps the unbought one), `409` with nothing bought and no trip created, `403` for a member finishing but reading allowed, `403` for non-joined users, newest-first ordering, trip items keep quantity/note/author name
- [X] T019 [P] [US5] Implement the US-05 views in `static/app.js`: the shopper sees button "Finish shopping" (disabled while "Bought" is empty; members do not see it); everyone sees list "History" with one item per trip newest first showing the UTC date `YYYY-MM-DD` of `finished_at` and "1 item"/"N items"; after finishing, "Bought" is empty and the new trip is on top, without reload — acceptance criteria US-05.5–US-05.6

**Checkpoint**: The full P1 core loop works: create → request → tick → finish → history. MVP is demonstrable.

---

## Phase 8: User Story 6 - Merge duplicates and re-add from history (US-06) (Priority: P2)

**Goal**: A repeated request of the same author becomes one line with the summed quantity, and a past trip can be put back on the list in one click.

**Independent Test**: Add the same name twice as the same author and verify one line with the summed quantity (cap 99), that other authors' and bought items never merge, and that a trip can be re-added with the merge rule.

### Implementation for User Story 6

- [X] T020 [US6] Implement the merge rule and re-add in `app/routes.py` per spec.md US-06 and data-model.md: the `merge_or_create_item` helper (same author, same list, live, not bought, not unavailable, `name.lower()` after trim equal → sum quantities capped at 99, keep the existing item's note, return `200` and it; otherwise create and return `201`), route `POST /api/lists/{id}/items` through it, and add `POST /api/trips/{id}/readd` (shopper and members; adds every trip item to its list as an item of the current user with the trip item's quantity and note under the merge rule; returns `200` and all items of the list as `GET /api/lists/{id}/items` does; unknown trip `404`, non-member `403`) — acceptance criteria US-06.1–US-06.4

### Tests and UI for User Story 6

- [X] T021 [P] [US6] Write API tests for criteria US-06.1–US-06.4 in `tests/test_api.py`: case-insensitive same-author merge (`200`, same id, summed quantity), cap 99 (98+5), no merge across authors or into bought items (`201` new), re-add of a trip into a list where the user already has the item (merged quantity), `404` unknown trip, `403` non-joined user
- [X] T022 [P] [US6] Implement the US-06 views in `static/app.js`: adding a name the user already has in "To buy" updates that line instead of adding a second one; every trip in "History" gets a button "Add all again" that re-adds the trip's items into "To buy" without reload — acceptance criteria US-06.5–US-06.6

**Checkpoint**: Weekly reuse is quick; the shared merge rule exists for US-14/US-17/US-18 to extend.

---

## Phase 9: User Story 7 - Members and list title (US-09) (Priority: P2)

**Goal**: The shopper renames the list and removes people; members can leave; removed users keep their items on the list and may rejoin.

**Independent Test**: Rename the list, remove a member and verify the removed user loses access but keeps their items with their name; let a member leave and verify they can join again.

### Implementation for User Story 7

- [X] T023 [US9] Implement in `app/routes.py` per spec.md US-09: extend `PATCH /api/lists/{id}` to accept `"title"` (same rules as creation; shopper only, member `403`, empty `422`), add `DELETE /api/lists/{id}/members/{user_id}` (shopper removes a member → `204`; not a member `404`; shopper cannot be removed; member actor `403`) and `POST /api/lists/{id}/leave` (member leaves → `204`; shopper gets `409`); removed/left users lose access (`403`) and the list leaves their `GET /api/lists`, their items stay with their name, rejoining works via join — acceptance criteria US-09.1–US-09.4

### Tests and UI for User Story 7

- [X] T024 [P] [US9] Write API tests for criteria US-09.1–US-09.4 in `tests/test_api.py`: rename (trim, `200`, reflected in `GET /api/lists/{id}`), `403` member rename, `422` empty title, remove member (`204`, access gone, items remain with the name), leave (`204`, gone from members and lists), `409` shopper leave, `404` removing a non-member, `403` member removing, re-join works
- [X] T025 [P] [US9] Implement the US-09 views in `static/app.js`: list "Members" (one item per person in `members` order, showing the name); for the shopper a "Remove" button next to every member except themselves; "Leave list" for members (after it the list closes and leaves "My lists"); for the shopper a "New title" field + "Rename" button (heading and "My lists" update without reload) — acceptance criteria US-09.5–US-09.7

**Checkpoint**: List membership administration works; trust model complete for P2 basics.

---

## Phase 10: User Story 8 - Hand over the shopper role (US-10) (Priority: P2)

**Goal**: The shopper hands the list to a member; all shopper rights move and the former shopper becomes the last member.

**Independent Test**: Hand the list over and verify the new owner's rights (bought, finish trip, rename, remove) and that the former shopper becomes a member placed last, keeping their items and `bought` flags.

### Implementation for User Story 8

- [X] T026 [US10] Implement in `app/routes.py` per spec.md US-10: `PUT /api/lists/{id}/owner` with `{"user_id": int}` — shopper only (member `403`, unknown list `404`); target must be a member (`422` otherwise); new owner becomes `lists.owner_id`, the former shopper becomes a `list_members` row with role `member` and `seq = max(seq)+1` (last in `members`); returns `200` and the list; items keep authors and `bought` flags — acceptance criteria US-10.1–US-10.3

### Tests and UI for User Story 8

- [X] T027 [P] [US10] Write API tests for criteria US-10.1–US-10.3 in `tests/test_api.py`: handover (`200`, new `owner_id`, members order new-shop-then-others-with-former-last), former shopper now gets `403` on bought/finish-trip while the new shopper succeeds and items keep their author, `422` handing to a non-member, `403` for a member actor, `404` unknown list
- [X] T028 [P] [US10] Implement the US-10 views in `static/app.js`: in "Members" show the shopper as `Anna (shopper)`; for the shopper a "Make shopper" button next to every member; after it the page re-renders as the member view of the former shopper (no checkboxes, no "Finish shopping", "Leave list" shown) without reload — acceptance criteria US-10.4–US-10.5

**Checkpoint**: Shopping duty can rotate; US-13 helpers build on this flow.

---

## Phase 11: User Story 9 - Archive a list (US-12) (Priority: P2)

**Goal**: The shopper archives a list so it leaves "My lists" while its history stays readable; archived lists are read-only for everyone.

**Independent Test**: Archive a list and verify every write is refused with `409` while all reads still work; restore it and verify writes work again; check the list moves between "My lists" and "Archived lists".

### Implementation for User Story 9

- [X] T029 [US12] Implement in `app/routes.py` per spec.md US-12, data-model.md archive rules and research.md D9: extend `PATCH /api/lists/{id}` to accept `"archived": bool` (shopper only, member `403`, non-bool `422`; the archive/restore field itself is exempt from the read-only gate so restore works); call `ensure_not_archived` at the top of every write path on a list's data (add/change/delete item, bought, unavailable, finish trip, re-add, restore, use template, comment, join) so archived lists return `409` and change nothing; reading list, items, trips keeps working; `GET /api/lists` still returns archived lists — acceptance criteria US-12.1–US-12.3

### Tests and UI for User Story 9

- [X] T030 [P] [US12] Write API tests for criteria US-12.1–US-12.3 in `tests/test_api.py`: new list `archived` false, archive `200` with true, `403` member, `422` `{"archived": "yes"}`; in an archived list every write (item add/change/delete, bought, finish trip, re-add, join) returns `409` and changes nothing while reads work; restore `archived: false` and adding an item returns `201` again
- [X] T031 [P] [US12] Implement the US-12 views in `static/app.js`: "My lists" shows only non-archived lists, archived lists appear in list "Archived lists" (same item shape with "Open"); the shopper of an open list sees "Archive list" (or "Restore list" when archived) and the list moves between the two lists without reload; an open archived list shows the text "This list is archived.", hides the "Item name" field, checkboxes and all item/History/Often-bought write buttons — acceptance criteria US-12.4–US-12.5

**Checkpoint**: Read-only mode is defined and enforced; later write endpoints reuse `ensure_not_archived`.

---

## Phase 12: User Story 10 - Helpers (US-13) (Priority: P2)

**Goal**: The shopper makes a member a helper so they can mark items bought and finish trips too, without getting administration rights.

**Independent Test**: Make a member a helper and verify they can mark any item bought and finish trips but get `403` for every shopper-only action; demote them and verify the rights are gone; check roles after a handover and after re-joining.

### Implementation for User Story 10

- [X] T032 [US13] Implement in `app/routes.py` per spec.md US-13: `members` entries carry `"role"` (`"shopper"`, `"helper"`, `"member"` — joiners are `member`); `PUT /api/lists/{id}/members/{user_id}/role` with `{"role": "helper"|"member"}` (any other role `422`; shopper only, everyone else `403`; user not in the list or the shopper himself `404`; returns `200` and the list with members); extend the bought-marking and trip-finishing rights from shopper-only to shopper-or-helper (`require_shopper` sites become "shopper or helper"); handover already sets the new owner to `shopper` and the former to `member` — acceptance criteria US-13.1–US-13.4

### Tests and UI for User Story 10

- [X] T033 [P] [US13] Write API tests for criteria US-13.1–US-13.4 in `tests/test_api.py`: roles in `members`, promote/demote (`200` with new role), `422` role `shopper`, `404` non-member target, `403` member actor; a helper can mark bought and finish trips, once demoted gets `403` for both; helper gets `403` for budget/rename/archive/remove/handover and for someone else's item; after handover the new shopper is `shopper` and the former a `member`; a removed-then-rejoined helper is a `member`
- [X] T034 [P] [US13] Implement the US-13 views in `static/app.js`: helpers shown as `Bob (helper)` in "Members"; for the shopper a "Make helper" / "Make member" button per member; helpers see checkboxes and "Finish shopping" like the shopper but no other shopper controls, and see "Leave list" — acceptance criteria US-13.5–US-13.6

**Checkpoint**: Two people can shop a list at once; rights matrix is complete for administration.

---

## Phase 13: User Story 11 - Not available (US-15) (Priority: P2)

**Goal**: The shopper notes when the shop lacks an item: it moves to "Not available", is never merged into, and is back in "To buy" after the next trip.

**Independent Test**: Mark an item unavailable and verify it leaves "To buy" for "Not available", is never merged into; verify the bought/unavailable mutual exclusion and that finishing a trip resets `unavailable` for items that stay.

### Implementation for User Story 11

- [X] T035 [US15] Implement in `app/routes.py` per spec.md US-15: the `unavailable` column (schema from T002) in every item payload (`false` for new items); `PUT /api/items/{id}/unavailable` with `{"unavailable": bool}` — shopper and helpers (member `403`, unknown item `404`, non-bool `422`, archived list `409`); mutual exclusion: marking unavailable sets `bought=false`, marking bought sets `unavailable=false` (retrofit US-04's endpoint); merging (US-06) never matches an unavailable item; finishing a trip sets `unavailable=false` for all items that stay (a `409`-refused finish changes nothing) — acceptance criteria US-15.1–US-15.2, US-15.4

### Tests and UI for User Story 11

- [X] T036 [P] [US15] Write API tests for criteria US-15.1–US-15.4 in `tests/test_api.py`: new item `unavailable` false; shopper sets / helper clears (`200`); `403` member, `422` `{"unavailable": "maybe"}`, `404` unknown; bought↔unavailable mutual exclusion both directions; a new request while the user's item is unavailable creates `201`; after finishing a trip all staying items have `unavailable` false; summary exclusion (US-15.3) is asserted again in the US-08 phase once `GET /api/lists/{id}/summary` exists
- [X] T037 [P] [US15] Implement the US-15 views in `static/app.js`: list "Not available" with the unavailable items (visible to everyone); for shopper/helper a "Not available" button on every "To buy" item and "Back to list" on every "Not available" item (those items have no checkbox and no other buttons); updates without reload — acceptance criteria US-15.5–US-15.6

**Checkpoint**: Shop surprises are recorded; the flag invariants hold.

---

## Phase 14: User Story 12 - Restore deleted items (US-17) (Priority: P2)

**Goal**: A mistakenly deleted item can be restored by its author, or merged into an identical open item.

**Independent Test**: Delete an item, find it in "Recently deleted", restore it (or merge it into an identical open item) and verify its fields, comments and the list state; verify only the author can restore.

### Implementation for User Story 12

- [X] T038 [US17] Implement in `app/routes.py` per spec.md US-17 and data-model.md DeletedItem: change `DELETE /api/items/{id}` to a soft delete (author-only `204`; sets `deleted_at` to the UTC timestamp; deleted items are excluded from items lists, merges and trips and every request to them except restore returns `404`); `GET /api/lists/{id}/deleted` (shopper and everyone in the list; item fields plus `"deleted_at"`, `ORDER BY deleted_at DESC, id DESC`); `POST /api/items/{id}/restore` (author only, else `403`; unknown or not-deleted `404`; archived list `409`; restore with everything it had — comments included — but `bought`/`unavailable` false; if the author has a live to-buy item with the same name and unit, merge the quantity per US-06's rule (cap 99) and return that item, deleting the deleted row and its comments for good) — acceptance criteria US-17.1–US-17.5

### Tests and UI for User Story 12

- [X] T039 [P] [US17] Write API tests for criteria US-17.1–US-17.5 in `tests/test_api.py`: two deletes appear last-deleted-first and are absent from items/summary; changing/bought/commenting/deleting a deleted item returns `404`; restore returns the item with all fields and it is out of `deleted`; restore-merge into an identical open item (summed quantity, `deleted` empty afterwards); `403` restoring someone else's item, `404` not-deleted id, `409` in an archived list
- [X] T040 [P] [US17] Implement the US-17 views in `static/app.js`: list "Recently deleted" with one item per deleted item (last deleted first: name with quantity + author's name), a "Restore" button only on the viewer's own items (no "Restore" in an archived list); restore updates the page without reload — acceptance criteria US-17.6

**Checkpoint**: Deletion is no longer destructive.

---

## Phase 15: User Story 13 - Activity (US-20) (Priority: P2)

**Goal**: Everyone in the list can see who did what: the last 50 events, newest first, updated live.

**Independent Test**: Perform each logged action and verify exactly one entry with the right actor, action and subject; refused and no-change requests add nothing; the log is capped at the last 50 entries.

### Implementation for User Story 13

- [X] T041 [US20] Implement in `app/routes.py` per spec.md US-20 table and data-model.md ActivityEntry: wire `log_activity` from T003 into every change-making success path — exactly the 17 action codes (`item_added` incl. merge, `item_deleted`, `item_restored` incl. merge, `item_bought`, `item_unbought`, `item_unavailable`, `item_available`, `trip_finished`, `trip_readded`, `template_used`, `member_joined`, `member_left`, `member_removed`, `shopper_changed`, `list_renamed`, `list_archived`, `list_restored`) with the table's subjects; composite actions log only their own entry (marking a bought item unavailable logs only `item_unavailable`; using a template logs only `template_used`); refused (`403`/`409`/`422`) or no-change requests log nothing (join twice, re-marking the same flag); `GET /api/lists/{id}/activity` returns the last 50 newest first (`ORDER BY id DESC LIMIT 50`) as `{"id","at","user_name","action","subject"}` for shopper and members, also in archived lists — acceptance criteria US-20.1–US-20.6

### Tests and UI for User Story 13

- [X] T042 [P] [US20] Write API tests for criteria US-20.1–US-20.6 in `tests/test_api.py`: the add/delete/restore sequence yields the four entries newest first; bought/unavailable/available transitions log exactly one entry each and a repeated no-op logs none; join-twice logs once, leave/remove/handover entries with the right actors and subjects; trip finish/re-add subjects are item names joined with `, `; refused requests add nothing; after 55 added items the log has 50 entries; non-member `403`, archived list readable
- [X] T043 [P] [US20] Implement the US-20 view in `static/app.js`: list "Activity" with one item per entry newest first, rendered as `Bob: added Milk` using the action texts in table order ("added", "deleted", "restored", "bought", "not bought", "not available", "available again", "finished a trip", "added a trip again", "used template", "joined", "left", "removed", "made shopper", "renamed the list to", "archived the list", "restored the list"); after any action on the page "Activity" is up to date without reload — acceptance criterion US-20.7

**Checkpoint**: Transparency is in place; every later feature reuses `log_activity` automatically.

---

## Phase 16: User Story 14 - Categories (US-07) (Priority: P3)

**Goal**: Every item has a category, and the shopper can walk "To buy" one category at a time.

**Independent Test**: Add items with different categories, filter "To buy" by category, and verify the defaults (`Other`), the validation (`422` for wrong case or unknown values) and that a merge keeps the existing category.

### Implementation for User Story 14

- [X] T044 [US7] Implement in `app/routes.py` per spec.md US-07: accept and return `"category"` on item create/patch/read (enum `Produce`, `Dairy`, `Bakery`, `Meat`, `Household`, `Other`; default `Other`; any other value incl. wrong case `422`); merging keeps the existing item's category; trip items store and return `category`, and re-adding uses the trip item's category — acceptance criteria US-07.1–US-07.3

### Tests and UI for User Story 14

- [X] T045 [P] [US7] Write API tests for criteria US-07.1–US-07.3 in `tests/test_api.py`: default `Other`, explicit `Dairy` round-trip, `PATCH` to `Bakery`, `Fish`/`dairy` → `422` on add and patch; trip items keep category and re-add restores it; merge of `Dairy` request into `Other` item keeps `Other`
- [X] T046 [P] [US7] Implement the US-07 views in `static/app.js`: the add form gets a select "Category" with the six categories in order, default `Other`, reset to `Other` after "Add"; every item in "To buy" and "Bought" shows its category; above "To buy" a select "Show category" ("All categories" first, then the six) filtering only "To buy" — acceptance criteria US-07.4–US-07.5

**Checkpoint**: Aisle-by-aisle shopping works on the page and in the data.

---

## Phase 17: User Story 15 - Prices and budget (US-08) (Priority: P3)

**Goal**: Items carry an expected price, lists carry a budget, and the shopper sees totals and whether the money is enough.

**Independent Test**: Add priced items, check the summary numbers (including unpriced items), set a budget and verify `over_budget`; check the trip total keeps prices and the page shows `@ 1.25`, `Total: 2.50` and "Over budget".

### Implementation for User Story 15

- [X] T047 [US8] Implement in `app/routes.py` per spec.md US-08: `"price": int|null` (cents 0–100000; default `null`; `"price": null` in `PATCH` clears; invalid values incl. `1.5`/`"abc"` → `422`) on items; `"budget": int|null` on lists with `PATCH /api/lists/{id}` accepting it (1–10000000 when set, `0` → `422`, `null` clears; shopper only, member `403`); `GET /api/lists/{id}/summary` returning `{"to_buy","bought","unpriced","budget","over_budget"}` — sums of `price × quantity` of not-bought/bought items (unpriced count 0, unavailable items excluded per US-15), `unpriced` = count of list items without a price (unavailable excluded), `over_budget` when a budget is set and `to_buy + bought` exceeds it; trip items store and return `price` and the trip returns `"total"` (sum of `price × quantity`) — acceptance criteria US-08.1–US-08.4, plus the unavailable exclusion of US-15.3

### Tests and UI for User Story 15

- [X] T048 [P] [US8] Write API tests for criteria US-08.1–US-08.4 and US-15.3 in `tests/test_api.py`: price defaults/round-trip/clear and all `422` cases; the summary matrix (Milk ×2 at 125 unbought, Bread at 200 bought, Eggs unpriced → `to_buy` 250, `bought` 200, `unpriced` 1, `over_budget` false; plus the US-15.3 case with an unavailable Bread → `unpriced` 0); budget set/clear/`403`/`0 → 422` and `over_budget` flipping; trip items keep price and `total` is the sum
- [X] T049 [P] [US8] Implement the US-08 views in `static/app.js`: the add form gets a number field "Price" (currency units, two decimals; empty = no price; cleared after "Add"); an item with a price shows `@ 1.25`; the open list shows `Total: 2.50` (sum of `to_buy` + `bought`, always two decimals with a dot); the shopper sees a number field "Budget" + "Save budget" (empty clears; members/helpers see neither); the text "Over budget" when the summary says so — acceptance criteria US-08.5–US-08.6

**Checkpoint**: Budget awareness (SC-007) works; the summary endpoint now exists for US-19's `urgent` count.

---

## Phase 18: User Story 16 - Often bought (US-11) (Priority: P3)

**Goal**: The family sees what it buys most often and can put it on the list in one click.

**Independent Test**: Create trips with repeated items and verify the entries, their order, the 5-entry cap, the newest spelling, and that "Add to list" uses the merge rule; verify "Often bought" updates after finishing a trip.

### Implementation for User Story 16

- [X] T050 [US11] Implement in `app/routes.py` per spec.md US-11 and research.md D8: `GET /api/lists/{id}/frequent` — compute in Python from the list's `trip_items`: group by name case-insensitively, `name` spelled as in the newest trip containing it, `trips` = distinct trips with the name, `quantity` = total quantity; sort by `trips` desc, then `quantity` desc, then name case-insensitively asc; at most 5 entries `{"name","trips","quantity"}`; shopper and members only — acceptance criteria US-11.1–US-11.3

### Tests and UI for User Story 16

- [X] T051 [P] [US11] Write API tests for criteria US-11.1–US-11.3 in `tests/test_api.py`: Milk in three trips (one spelled "milk") ranks first with the newest spelling and correct totals; the 5-entry cap; tie-breaks by quantity then name; a list without trips returns `[]`; non-joined user `403`
- [X] T052 [P] [US11] Implement the US-11 view in `static/app.js`: list "Often bought" with one item per entry as `Milk: 3 trips` / `Milk: 1 trip` and a button "Add to list" that adds the item with quantity 1 for the current user via the merge rule; after "Finish shopping" the list updates without reload — acceptance criteria US-11.4–US-11.6

**Checkpoint**: History turns into a planning aid.

---

## Phase 19: User Story 17 - Units (US-14) (Priority: P3)

**Goal**: Items can be requested in `kg`, `l` or `pack`; merging requires the same unit and displays stay unambiguous.

**Independent Test**: Add items in different units, verify a new item defaults to `pcs`, that merging requires the same unit, that trip items keep their unit, and the display rules (`Flour (1 kg)` vs `Milk (3)`).

### Implementation for User Story 17

- [X] T053 [US14] Implement in `app/routes.py` per spec.md US-14: `"unit"` on items (`pcs`, `kg`, `l`, `pack`; default `pcs`; any other value/case `422`) on create/patch/read; the merge rule (T020) additionally requires the same unit — a different unit creates `201`; trip items store and return `unit`, re-add uses the trip item's unit; often-bought (T050) groups by name AND unit, entries also contain `"unit"`, ties sorted by unit alphabetically — acceptance criteria US-14.1–US-14.4

### Tests and UI for User Story 17

- [X] T054 [P] [US14] Write API tests for criteria US-14.1–US-14.4 in `tests/test_api.py`: default `pcs`, `kg` round-trip, `PATCH` to `pack`, `g`/`KG` → `422` on add and patch; same name different unit does not merge; same unit merges; trip items keep unit and re-add merges per unit (Flour ×2 `kg` into ×1 `kg` → ×3, `pcs` item untouched); often bought yields one entry per name+unit in the right order
- [X] T055 [P] [US14] Implement the US-14 views in `static/app.js`: the add form gets a select "Unit" (`pcs`, `kg`, `l`, `pack`, default `pcs`, reset after "Add"); wherever an item shows its quantity, `pcs` items render as before (`Milk`, `Milk (3)`) and any other unit always renders quantity and unit (`Flour (1 kg)`, `Flour (2 kg)`); "Often bought" shows non-`pcs` entries as `Flour, kg: 2 trips` and "Add to list" adds in the entry's unit — acceptance criteria US-14.5–US-14.6

**Checkpoint**: Measured goods are unambiguous; the merge rule is at its final form.

---

## Phase 20: User Story 18 - Comments on items (US-16) (Priority: P3)

**Goal**: Family members discuss an item right in the list, and finished trips keep the discussion.

**Independent Test**: Comment on someone else's item, verify the comment count on the item, oldest-first ordering, the archived-list write refusal (`409`) and that finished trips keep the item's comments.

### Implementation for User Story 18

- [X] T056 [US16] Implement in `app/routes.py` per spec.md US-16: `POST /api/items/{id}/comments` with `{"text": string}` (trimmed 1–300; member-or-shopper of the item's list, others `403`; unknown item `404`; archived list `409`) returning `201` and `{"id","text","author_id","author_name","created_at"}`; `GET /api/items/{id}/comments` oldest first (reading works in archived lists); every item payload gains `"comments": int` (count of its live comments); the trip-finish snapshot (T017) also writes `comments_json` (`[{"text","author_name"}]` oldest first) and trip items return it as `"comments"` — acceptance criteria US-16.1–US-16.4

### Tests and UI for User Story 18

- [X] T057 [P] [US16] Write API tests for criteria US-16.1–US-16.4 in `tests/test_api.py`: comment on another's item (trim, `201`, author), empty/>300 → `422`; oldest-first ordering and the item's `comments` count (new item 0); `403` for non-joined, `404` unknown item, `409` write in an archived list while read works; after finishing a trip the trip item contains both comments with text and author name oldest first
- [X] T058 [P] [US16] Implement the US-16 views in `static/app.js`: every item in "To buy"/"Bought" has a "Comments" button for everyone; it opens a list named "Comments" on the same page (only one open at a time) with the comments oldest first (text + author name), a text field "Comment" and button "Send" (both hidden in an archived list); after "Send" the comment appears and the field clears; item lines show `1 comment`/`2 comments` when they have comments — acceptance criterion US-16.5

**Checkpoint**: Clarification happens in the list; trip records are self-contained.

---

## Phase 21: User Story 19 - Templates (US-18) (Priority: P3)

**Goal**: A set of items can be saved as a private template and used to fill any of the user's lists in one click.

**Independent Test**: Save the to-buy items of one list as a template, use it in another list, verify merging, privacy (`404` for another user's template), the archived-list refusal (`409`) and deletion.

### Implementation for User Story 19

- [X] T059 [US18] Implement in `app/routes.py` per spec.md US-18 and data-model.md Template/TemplateItem: `POST /api/lists/{id}/templates` with `{"name": string}` (trimmed 1–60, else `422`; shopper and members, others `403`; snapshots the list's still-to-buy items — not bought, not unavailable, all authors, list order — into `template_items`; nothing to buy → `409`; works in an archived list; returns `201` and the template `{"id","name","items":[{"name","quantity","unit","note","category","price"}]}`); `GET /api/templates` (current user's, creation order); `POST /api/lists/{id}/templates/{template_id}/use` (shopper/members of the list; adds all template items as items of the current user via the merge rule, never urgent; archived list `409`; unknown or another user's template `404`; returns `200` and all items of the list; logs only `template_used`); `DELETE /api/templates/{id}` (own template `204`, another's or unknown `404`) — acceptance criteria US-18.1–US-18.4

### Tests and UI for User Story 19

- [X] T060 [P] [US18] Write API tests for criteria US-18.1–US-18.4 in `tests/test_api.py`: save snapshots only the to-buy items with all fields and the trimmed name (empty name `422`); nothing to buy → `409`; non-joined `403`; templates are private per user (`GET /api/templates` isolation, use/delete of another's → `404`); use in another list creates items with the current user as author and the template's quantity/unit/category/price/note; use merges (Milk ×2 into ×1 → ×3); archived list → `409` on use; deleted template is gone
- [X] T061 [P] [US18] Implement the US-18 views in `static/app.js`: the open list shows a text field "Template name" + "Save as template" (visible in any state, incl. archived) and a list named "Templates" with one item per own template as `Weekly: 2 items` / `Weekly: 1 item`, each with "Use" (adds to the open list, no reload; hidden in an archived list) and "Delete template" — acceptance criteria US-18.5–US-18.6

**Checkpoint**: Repeated shopping across lists is one click.

---

## Phase 22: User Story 20 - Urgent items (US-19) (Priority: P3)

**Goal**: What is needed today can be marked urgent: it sorts first in "To buy", shows "Urgent", and survives merges with an OR-rule.

**Independent Test**: Mark an item urgent, verify it sorts first in "To buy" (also under a category filter), shows "Urgent", that merging keeps urgency if either side had it, that trip/template items are not urgent, and the summary `urgent` count.

### Implementation for User Story 20

- [X] T062 [US19] Implement in `app/routes.py` per spec.md US-19: `"urgent": bool` (default `false`; `"maybe"`/`null` → `422`) accepted on item create and author-only `PATCH`; the merge rule becomes: the result is urgent if either side was urgent (new requests and restores); trip items and template items are never urgent on their own but merging into an urgent item keeps it urgent; `GET /api/lists/{id}/summary` gains `"urgent": int` (urgent items still to buy: not bought, not unavailable) — acceptance criteria US-19.1–US-19.3

### Tests and UI for User Story 20

- [X] T063 [P] [US19] Write API tests for criteria US-19.1–US-19.3 in `tests/test_api.py`: default false, add with true, author `PATCH` toggles, `"maybe"`/`null` → `422`, someone else `403`; merge OR-rule in both directions (urgent into plain stays urgent, plain into urgent stays urgent); restoring an urgent Bread into a plain Bread makes it urgent; re-adding a trip with an urgent item yields a non-urgent item; summary `urgent` counts only urgent to-buy items
- [X] T064 [P] [US19] Implement the US-19 views in `static/app.js`: an urgent item shows the text "Urgent"; "To buy" renders urgent items first keeping the previous order within urgent and non-urgent items, also under the "Show category" filter; the viewer's own "To buy" items get "Mark as urgent" / "Not urgent" (others' items have neither) — acceptance criteria US-19.4–US-19.5

**Checkpoint**: All 20 user stories are implemented; the feature is complete.

---

## Phase 23: Polish & Cross-Cutting Concerns

**Purpose**: Verify the whole feature against the stories and the quickstart; fix inconsistencies.

- [X] T065 Run the full API test suite and the quickstart.md API smoke from the project root with an isolated database (`SHOPPING_DB=/tmp/opencode/shopping-validate.db`): `python -m pytest tests/ -q` and the smoke script; fix any failing criterion (SC-001) — never start a server in the foreground
- [X] T066 Walk the quickstart.md UI scenarios 1–5 against the running page (server started in the background, then killed) and fix label, aria-label, control-visibility and no-reload discrepancies in `static/app.js` / `static/style.css` (SC-002, SC-003, SC-006, SC-007, SC-008)
- [X] T067 Audit `app/routes.py` and `static/app.js` against contracts/api.md and contracts/ui.md: every path, status code, JSON field name and label exactly as in `stories/US-92.md`/`stories/CONTRACT.md`; the access matrix (SC-005: non-joined `403`, missing/wrong token `401` on every endpoint); the archived read-only gate on every write and its exemptions (restore, template saving)
- [X] T068 Verify persistence (SC-004): run the API smoke twice with the same `SHOPPING_DB`, restarting between runs, and confirm lists, memberships, roles, items, comments, deleted items, trips, templates and activity are unchanged; final review that `app/main.py`, `app/db.py` and the static skeleton were only extended, not rewritten

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Setup — **BLOCKS all user stories**
- **User Story phases (Phases 3–22)**: Depend on Foundational; then run in the listed priority order (P1 → P2 → P3). Because all backend code lives in `app/routes.py` and all frontend code in `static/app.js`, phases execute sequentially; the order follows the spec's dependency notes:
  - US1 (T005–T007) first — everything builds on lists and members
  - US2 → US3 → US4 → US5 build the core loop; US5's trip snapshot is extended by US16 (comments) and US8 (price/total)
  - US6 introduces `merge_or_create_item`, which US14 (unit), US17 (restore) and US18 (template) extend
  - US9/US10/US13 administration: US13's helper rights retrofit US4/US5 endpoints; US10's handover must exist before US13 tests it
  - US12's `ensure_not_archived` gate covers every write path, including the ones added later — the Polish audit (T067) re-checks it
  - US15's summary-exclusion test depends on the summary endpoint added in US8 (Phase 17); its own tests cover the rest meanwhile
- **Polish (Phase 23)**: Depends on all user story phases being complete

### User Story Dependencies

- **US1 (P1)**: after Foundational; no story dependencies
- **US2, US3 (P1)**: after US1 (lists, membership)
- **US4, US5 (P1)**: after US2 (items exist to tick and finish)
- **US6 (P2)**: after US2 (items) and US5 (trips to re-add)
- **US9, US10 (P2)**: after US1 (members); US13's handover test after US10
- **US12 (P2)**: after the write endpoints it gates (US2–US6); its gate helper is foundational-ready
- **US13 (P2)**: after US4/US5 (rights it extends) and US10 (handover roles)
- **US15 (P2)**: after US4/US6 (flags and merge)
- **US17 (P2)**: after US3 (delete) and US6 (merge rule)
- **US20 (P2)**: after every action it logs; implement after US17, re-audit in Polish when US7/US8/US14/US16/US18/US19 land
- **US7, US8, US11, US14, US16, US18, US19 (P3)**: after the P2 stories they refine (merge rule, summary, trips, flags)

### Within Each User Story

1. Backend task first (`app/routes.py`)
2. Then the test task (`tests/test_api.py`) and the frontend task (`static/app.js`) in parallel — different files, both depend only on the backend task
3. Story checkpoint: run that story's tests before moving on

### Parallel Opportunities

- **T004** (frontend scaffold, `static/app.js`+`static/style.css`) runs in parallel with T002/T003 (`app/routes.py`/`app/main.py`) — different files, no dependency
- Within every story phase: the test task and the frontend task run in parallel after the backend task (e.g. T006 ∥ T007, T009 ∥ T010, …, T063 ∥ T064)
- Setup task T001 is standalone
- Across phases: no parallelism (shared files `app/routes.py`, `static/app.js`, `tests/test_api.py`)

---

## Parallel Example: User Story 1

```text
# After T005 (backend) completes, launch together:
Task: "Write API tests for criteria US-01.1–US-01.5 in tests/test_api.py"        (T006)
Task: "Implement the US-01 views in static/app.js"                               (T007)
```

## Parallel Example: Foundational

```text
# These run in parallel (different files):
Task: "Create the full SQLite schema helper in app/routes.py + lifespan in app/main.py"  (T002)
Task: "Scaffold the frontend in static/app.js and static/style.css"                      (T004)
# Then T003 (shared helpers in app/routes.py) after T002 touches the same file.
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001)
2. Complete Phase 2: Foundational (T002–T004) — **CRITICAL, blocks all stories**
3. Complete Phase 3: User Story 1 (T005–T007)
4. **STOP and VALIDATE**: run T006's tests and quickstart.md scenario 1 independently
5. Demo: register, create a list, share its ID, join as a second user

US-92 asks for the complete US-01..US-20 delivery, so the MVP is the first checkpoint on the way to the full feature, not the end state.

### Incremental Delivery

1. Setup + Foundational → schema, auth, guards, page scaffold ready
2. Add P1 stories one at a time (US1 → US2 → US3 → US4 → US5) → the core shopping loop is demoable after each
3. Add P2 stories (US6, US9, US10, US12, US13, US15, US17, US20) → administration, trust and history
4. Add P3 stories (US7, US8, US11, US14, US16, US18, US19) → planning aids and conveniences
5. Polish (T065–T068) → all 120 acceptance criteria verified, quickstart walked through
6. Each story adds value without breaking previous stories; run that story's tests before the next

### Notes

- [P] tasks = different files, no dependency on incomplete tasks
- `[USn]` labels map to the spec's "User Story N" headings (User Story 1 = US-01 … User Story 20 = US-19)
- Copy every API path, status code, JSON field name and UI label verbatim from `stories/US-92.md` / `stories/CONTRACT.md` when implementing (constitution I)
- Never start a server in the foreground; use `TestClient` or a background process (constitution)
- Commit after each task or logical group; stop at any checkpoint to validate a story independently
