# Phase 0 Research: Family Shopping List (US-01..US-20)

Feature branch `001-us-92` — resolves every open technical question from `plan.md`'s Technical Context. There were no NEEDS CLARIFICATION fields: the stack is fixed by the constitution and the behavior is fixed by `stories/US-92.md` and `stories/CONTRACT.md`. The decisions below record how the fixed stack realizes the story contracts, including the informed guesses required for a non-interactive run (collected in "Resolved ambiguities" at the end and mirrored in the spec's Assumptions).

## R1. Authentication and current-user resolution

- **Decision**: Passwordless bearer auth. `POST /api/users` stores `{name, token}` where the token is `secrets.token_urlsafe(24)` (32 chars, ≥ 16 required, URL-safe). Every other endpoint resolves the user through one FastAPI dependency that reads `Authorization: Bearer <token>`, looks the token up in `users` and raises `401` when missing or unknown. The frontend keeps the token in `localStorage` under `shopping_token` and the dependency result flows into all handlers.
- **Rationale**: `CONTRACT.md` fixes exactly this scheme; `secrets` is standard library and satisfies "random and at least 16 characters"; a single dependency keeps the 401 rule in one place (FR-002).
- **Alternatives considered**: session cookies (not in the contract, breaks the Bearer requirement); JWTs (no signing secret or expiry in the stories — overkill, violates Principle IV); `token_hex(16)` (32 chars, also fine, but `token_urlsafe` avoids `+ / =` in URLs — irrelevant here but equally safe; kept `token_urlsafe` for consistency with list ids).

## R2. Request validation → exact 422 behavior

- **Decision**: Request bodies are pydantic 2 models attached to the endpoints; FastAPI's native validation error path returns `422` for every invalid body. A `field_validator(mode="before")` trims strings before length checks so "trimmed, 1–40 characters" means trim-then-check (whitespace-only → empty → 422). Numeric/type rules use plain pydantic types with bounds: `quantity: int = Field(ge=1, le=99)` — pydantic 2 lax mode rejects `1.5`, `"abc"`, `0` and `100` with 422; `bought/unavailable/urgent: bool` rejects `"maybe"` and `null` with 422; `category`/`unit` are `Literal[...]` checks that reject wrong case (`"dairy"`, `"KG"`) with 422; `note` ≤ 200, comment `text` ≤ 300, names/titles bounded as in the stories. No response models are declared — handlers return plain dicts, so response fields are exactly the story fields (extra fields allowed by FR-005, nothing silently coerced).
- **Rationale**: the stories enumerate dozens of 422 cases (US-02.2, US-08.1, US-12.1, US-13.1, US-15.1, US-16.1, US-19.1); pydantic 2 defaults already produce 422 for all of them, so no custom exception handling is needed (Principle IV).
- **Alternatives considered**: manual validation in handlers with explicit `HTTPException(422)` (repetitive, error-prone); strict mode everywhere (would also reject `3.0`-style inputs the stories never forbid; lax mode rejects exactly what the stories test: `1.5`, `"abc"`, `"maybe"`).

## R3. PATCH semantics: missing field vs explicit null

- **Decision**: `PATCH /api/items/{id}` and `PATCH /api/lists/{id}` models mark every field optional; handlers iterate `body.model_fields_set` (or `exclude_unset`) so only keys actually present are applied. `"note": null` / `"price": null` / `"budget": null` explicitly clear; absent keys stay unchanged (FR-026, FR-050, FR-051).
- **Rationale**: the stories distinguish "fields not in the body stay unchanged" from `"note": null` clears it; `model_fields_set` is the pydantic 2 idiom for exactly this.
- **Alternatives considered**: `None` as "not provided" sentinel (cannot express explicit null); separate endpoint per field (not in the contract).

## R4. Schema layout and ordering

- **Decision**: SQLite tables `users`, `lists`, `members`, `items`, `comments`, `trips`, `trip_items`, `templates`, `activity` (DDL in `data-model.md`). Every table has an `INTEGER PRIMARY KEY AUTOINCREMENT` id used as the insertion sequence: items in creation order (`ORDER BY id`), trips newest first (`ORDER BY id DESC`), deleted items last-deleted-first (`ORDER BY deleted_at, id` — `deleted_at` is set per delete), comments oldest first, activity newest first. Lists are ordered by their implicit `rowid` for `GET /api/lists` "creation order". Membership order is an explicit `seq` column (R5). Booleans stored as 0/1 ints, timestamps as ISO 8601 UTC strings (`datetime.now(timezone.utc).isoformat()`).
- **Rationale**: the stories pin orderings everywhere (creation order, joining order, newest first, oldest first); autoincrement ids make every ordering a single `ORDER BY` with no extra timestamp ties. FR-004 fixes ISO 8601 UTC strings; "History" shows only the `YYYY-MM-DD` prefix.
- **Alternatives considered**: timestamp-only ordering (tie risk within one second — the activity tests US-20.1–20.4 need exact sequences); UUID text ids for rows (the stories require int ids for items/trips/templates/comments and a string id only for lists).

## R5. Membership representation, order and handover

- **Decision**: one `members` table holds everyone in a list, including the shopper, with `role IN ('shopper','helper','member')` and `seq`. Display order (`GET /api/lists/{id}` → `members`): the shopper first, then rows by `seq` ascending. Join appends `(role='member', seq=max+1)`; joining twice or joining one's own list changes nothing and adds no activity (US-01.5, edge cases). Handover (`PUT /api/lists/{id}/owner`): target row gets `role='shopper'`, former owner's row gets `role='member'` and a fresh `seq = max+1` — "as if they had just joined" (US-10.1: Bob, then Carl, then Anna falls out exactly). `lists.owner_id` is kept in sync with the shopper row.
- **Rationale**: a single membership table with a seq makes the handover reorder a two-row update and keeps "shopper first, members in joining order" trivial; US-10.1 and US-13.4 verify both the order and the role demotion.
- **Alternatives considered**: owner implicit (not in `members`) with a separate members table — then the former shopper needs an inserted row on handover anyway and "shopper first" needs a UNION; role stored only on `lists` — cannot express helper/member per person.

## R6. Item deletion: soft for DELETE, hard for trip finish

- **Decision**: `DELETE /api/items/{id}` sets `deleted_at` (soft delete): the item leaves items/summary/trips/merging, all requests to it except restore return 404 (FR-107, US-17.2), and it appears in `GET /api/lists/{id}/deleted` until restored or merged away for good. Finishing a trip hard-deletes the bought items (and their comments) after snapshotting them into `trip_items` — bought items must NOT appear in "Recently deleted". Restoring an item whose author already has a matching to-buy item merges per R7 and then deletes the restored row and its comments for good (US-17.4).
- **Rationale**: the stories define "Recently deleted" purely as items deleted via DELETE (US-17.1), while trip items are "removed from the list" permanently (FR-033); two different deletion semantics are required, so one flag alone is not enough.
- **Alternatives considered**: one `deleted` flag for both (would show bought items in "Recently deleted" — contradicts US-17); physical delete for DELETE (loses restore, breaks US-17 entirely).

## R7. The merge rule (one helper, used by add, readd, template use, restore)

- **Decision**: a single helper `merge_target(conn, list_id, author_id, name, unit)` finds the candidate item: same list, same author, active (`deleted_at IS NULL`), `bought = 0`, `unavailable = 0`, same `unit`, and `lower(name)` equal after trimming. On a hit: `quantity = min(existing + requested, 99)`, note/category/price of the existing item unchanged, `urgent = existing.urgent OR incoming.urgent`, respond `200` with the existing item (FR-039, US-06.1/06.2, US-07.3, US-14.2, FR-123). On a miss: insert a new item (`201`) with the request's fields and defaults (`quantity 1`, `note null`, `category "Other"`, `unit "pcs"`, `price null`, `bought/unavailable/urgent false`). Trip re-add and template use call the same helper per item with the snapshot's fields (trip/template items are never urgent on insert; merged into an urgent item, it stays urgent). Restoring calls it too, with the deleted item's fields (FR-110).
- **Rationale**: the merge rule appears in five stories with identical semantics; one helper with the exact story predicates keeps US-06/14/17/18/19 consistent (SC-006) and is the only shared logic the stories force.
- **Alternatives considered**: `INSERT ... ON CONFLICT` with a unique index on (list, author, lower(name), unit) — cannot express the "not bought, not unavailable, active" conditions and the cap/at-most-99 semantics; merging in Python after loading all items — same result, but SQL keeps it in one statement inside the write transaction.

## R8. Snapshots: trip items as a table, template items and trip comments as JSON

- **Decision**: `trip_items` is a real table (`trip_id, name, quantity, note, category, unit, price, author_name`) because "Often bought" aggregates across all trips by `(lower(name), unit)` (FR-069, FR-088). Each trip item's comment snapshot is a JSON column `comments` = `[{text, author_name}]` oldest first (FR-102) — never queried, only returned. Templates store `items_json` = `[{name, quantity, unit, note, category, price}]` in list order (FR-115) — templates are only ever read whole, saved and used, never queried per item. `total` of a trip is computed at finish time and stored (FR-053).
- **Rationale**: store relationally exactly what is queried, snapshot as JSON what is frozen (Principle IV simplicity; the stories demand frozen snapshots: "later changes do not change a trip").
- **Alternatives considered**: full relational `template_items` table (extra join for no query benefit); storing trip comments relationally with a `in_trip` flag (pollutes the item comments of the deleted item — the item is hard-deleted anyway, so JSON snapshot is cleaner); recomputing `total` on read (fine, but storing matches the "snapshot" contract and keeps GET cheap).

## R9. Activity log: append in the same transaction, read newest 50

- **Decision**: `activity(list_id, user_id, at, action, subject)` gets one INSERT per successful state change, inside the same SQLite transaction as the change itself, with the action codes and subjects exactly per the FR-129 table. Refused (401/403/404/409/422) and no-op requests (join twice, marking an already-bought item bought) write nothing (FR-131). Compound actions log exactly one entry: marking a bought item unavailable logs only `item_unavailable`; marking an unavailable item bought logs only `item_bought`; template use logs only `template_used` (FR-130); finishing a trip logs one `trip_finished` with item names joined `", "`; handover logs one `shopper_changed`. `GET /api/lists/{id}/activity` returns `ORDER BY id DESC LIMIT 50` (US-20.6). The UI maps action codes to the exact texts of FR-133.
- **Rationale**: same-transaction insertion guarantees "changes nothing → no entry" without rollback bookkeeping; `id DESC` gives newest-first deterministically (ties in `at` impossible to matter).
- **Alternatives considered**: logging from a response middleware (would log refused requests too and miss subjects); trimming the table to 50 rows on write (extra write per action; LIMIT 50 on read is simpler and the stories only require the last 50 be returned).

## R10. Summary and often-bought computation

- **Decision**: `GET /api/lists/{id}/summary` is one SQL aggregate over active items: `to_buy = SUM(price*quantity)` where not bought and not unavailable (unpriced count as 0), `bought = SUM(price*quantity)` where bought, `unpriced = COUNT` of active items without a price that are not unavailable, `urgent = COUNT` of items urgent and not bought and not unavailable, plus the stored `budget` and `over_budget = budget IS NOT NULL AND to_buy + bought > budget` (FR-052, FR-094, FR-124, US-08.2, US-15.3). `GET /api/lists/{id}/frequent` groups `trip_items` joined to trips by `(lower(name), unit)`: `trips` = COUNT(DISTINCT trip_id), `quantity` = SUM(quantity), `name` spelled as in the newest trip containing the group; `ORDER BY trips DESC, quantity DESC, lower(name) ASC, unit ASC LIMIT 5` (FR-069, FR-088).
- **Rationale**: both are single queries over small data; doing them in SQL keeps the rules in one place instead of Python loops.
- **Alternatives considered**: computing in Python from loaded trips (same result, more code); a materialized "stats" table (unnecessary state, violates Principle IV).

## R11. Error precedence and transaction boundaries

- **Decision**: every handler follows one order: auth (401) → resource exists (404) → caller is shopper/member of its list (403) → role-specific right (403) → archived-list write (409) → business conflict (409: no bought items to finish, nothing to save as template, shopper cannot leave) → validation (422, via pydantic before the handler runs) → success. List-scoped endpoints check list membership for every read and write; item-scoped endpoints resolve the item's list first. Each write runs in one `with conn:` transaction that includes its activity insert, so a refused or failed request changes nothing at all (SC-008).
- **Rationale**: the stories' edge-case section fixes this precedence (404 before 403; archived writes 409 with "change nothing"; SC-005/SC-008); a fixed order prevents contradictory responses like 403 on an unknown id.
- **Alternatives considered**: middleware-level checks (obscures per-endpoint rules like "author only" vs "shopper only"); optimistic concurrency (no concurrent-write requirements in the stories).

## R12. Frontend: single-page vanilla JS with full re-render per action

- **Decision**: `static/app.js` keeps a small state object (`token`, `me`, `lists`, `openListId`, `openList`, UI state: `showCategory`, `openCommentsItemId`, form values) and renders with template functions into `#app`. One `api(path, options)` wrapper adds `Authorization: Bearer <token>` from `localStorage.shopping_token`, JSON-encodes bodies and maps error statuses to a visible message. After every successful action the affected sections are re-rendered from fresh `GET`s (the open list re-fetches list + items + summary + trips + frequent + deleted + templates + activity in parallel) — no `location.reload()` anywhere (SC-004). All labels/button texts/list names are copied verbatim from the stories; every input has a `<label>` and every named list is `<ul aria-label="...">` with `<li>` entries, buttons carrying the exact texts (FR-006, FR-007). Role- and state-driven visibility (checkboxes only for shopper/helper, buttons only for own items, archived read-only mode, "Finish shopping" disabled while "Bought" is empty, "Decrease quantity" disabled at 1) is derived in the render functions from the current user's role and item fields. Item display rules: `Milk` / `Milk (3)` for `pcs`, `Flour (1 kg)` always showing quantity+unit otherwise, `@ 1.25` price, `2 comments`, `Urgent`, author name, note, category (FR-024, FR-029, FR-048, FR-055, FR-090, FR-105, FR-125). "To buy" sorts urgent items first keeping prior order (stable sort), filtered by "Show category"; money is rendered with two decimals and a dot; "History" shows `YYYY-MM-DD` and `1 item`/`N items`; "Often bought" shows `Milk: 3 trips` / `Flour, kg: 2 trips`; "Activity" shows `Bob: added Milk` using the FR-133 texts.
- **Rationale**: `CONTRACT.md` fixes the vanilla variant and the accessible-name/role discovery mechanism; tests (playwright) find elements by accessible name, so semantic HTML + exact strings are contract requirements, and a re-render-per-action model trivially satisfies "no full reload" and keeps state consistent across the 12 sections.
- **Alternatives considered**: per-section incremental DOM patching (complex, error-prone across 12 sections); a JS framework or build step (forbidden by the constitution); server-rendered pages (conflicts with "updates without a full reload" ergonomics and the JSON API contract).

## R13. Startup: schema initialization and serving

- **Decision**: `app/db.py` gains `init_db()` executing the `CREATE TABLE IF NOT EXISTS` DDL; `app/main.py` calls it at startup (module import / lifespan) so tables exist before the first request and data survives restarts (SC-003). `GET /` serves `static/index.html` and `/static` mounts the folder (already in the skeleton); `app/routes.py`'s router is included as-is.
- **Rationale**: `CONTRACT.md`: "Create tables at startup if they do not exist"; the skeleton already serves the UI, so only the init call is added (Principle III).
- **Alternatives considered**: creating tables lazily in `get_db()` (runs the DDL on every request); a migration tool (none allowed beyond requirements.txt; no migrations needed for a from-skeleton feature).

## R14. Resolved ambiguities (informed guesses, recorded per constitution)

These points are not pinned by a status code or value in the stories; the guesses below keep the contracts self-consistent and are recorded in the spec's Assumptions:

1. **Removing the shopper** (`DELETE /api/lists/{id}/members/{shopper_id}`): `409` — a list cannot stay without a shopper, mirroring `POST /api/lists/{id}/leave` (FR-060). The stories only state "the shopper cannot be removed this way".
2. **Leaving a list one has not joined** (`POST /api/lists/{id}/leave` by a non-member): `403` per the general contract rule ("exists but user is neither shopper nor member → 403").
3. **`unpriced` counts bought items**: an item with `price IS NULL` that is not unavailable and not deleted counts in `unpriced` even when bought (FR-052 says "items in the list without a price"; only the unavailable exclusion is stated, in US-15.3).
4. **Reading comments of a deleted item** (`GET /api/items/{id}/comments`): `404` — consistent with US-17.2 ("commenting on it … return 404") and FR-107 (deleted items are no longer items of the list).
5. **`PATCH /api/lists/{id}` is never `409`**: the archived 409 list (FR-073, edge cases) covers item/trip/join/template/restore/comment writes only, and restoring an archived list requires this endpoint to work while archived.
6. **No-op flag requests still return `200`** with the unchanged item (e.g. marking a bought item bought again) but add no activity entry (FR-131 speaks of the entry, not the response).
7. **Joining one's own list**: `200`, unchanged, no activity entry — explicitly stated in the edge cases; the shopper is already "in" the list.
8. **Re-adding a trip / using a template as a helper**: allowed — FR-041/FR-119 grant these to "the shopper and members"; FR-080 reserves only shopper-only powers to the shopper, and these were never shopper-only.
9. **`GET /api/lists` includes archived lists** (FR-074 explicitly), and the UI splits them into "My lists" / "Archived lists" client-side (FR-075).
10. **Money display rounding**: prices and budgets are integer cents end to end; the UI divides by 100 and formats with two decimals and a dot; the add form accepts decimal input and converts (`1.25` → 125). Non-convertible or out-of-range input in the form yields the same 422 statuses via the API.

## Phase 0 result

All Technical Context unknowns resolved; no NEEDS CLARIFICATION remains. The design constraints for Phase 1 (`data-model.md`, `contracts/`, `quickstart.md`) are fixed by R1–R14.