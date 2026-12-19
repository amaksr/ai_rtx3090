# Phase 0 Research: US-92 Family shopping list (US-01..US-20)

Resolves the NEEDS CLARIFICATION markers in `plan.md` (Technical Context) and the design
choices the stories leave open. Format per decision: **Decision / Rationale / Alternatives
considered**. Where a story text is genuinely ambiguous, the decision is an informed guess
recorded as an Assumption, per the constitution (runs are non-interactive).

## R1. Authentication and user identity

- **Decision**: `Authorization: Bearer <token>` is parsed by one shared dependency used by
  every endpoint except `POST /api/users`. The token is looked up in `users`; a missing or
  unknown token raises `401` before any other check. Users have no passwords; registering
  returns the token once.
- **Rationale**: `stories/CONTRACT.md` defines exactly this scheme; one dependency avoids
  repeating header parsing in 30 handlers and guarantees `401` precedence.
- **Alternatives considered**: session cookies or OAuth (not specified, more machinery);
  per-handler header parsing (repetitive, drift-prone).

## R2. Validation and error responses

- **Decision**: pydantic v2 request models carry the type and range constraints
  (`quantity` 1–99 as int, `price` 0–100000 as int, enums for `category`/`unit`/`role`,
  bools for flags); a small `field_validator` implements "trim first, then length check".
  Malformed bodies and wrong types fail as FastAPI's default `422`. Every other status is
  raised with `fastapi.HTTPException` subclasses (`401`/`403`/`404`/`409`). Unknown body
  fields are ignored (pydantic's default `extra='ignore'`, which the contract requires).
- **Rationale**: the contract requires `422` for invalid input and extra-field tolerance;
  pydantic gives both for free and rejects `"maybe"` for bools, `1.5`/`"abc"` for ints,
  and case-mismatched enums exactly as the stories demand.
- **Alternatives considered**: manual validation inside handlers (more code, inconsistent
  errors); strict mode rejecting extra fields (violates the contract).

## R3. ID generation

- **Decision**: user tokens and list ids come from `secrets.token_urlsafe` — token
  `token_urlsafe(12)` (16 chars, ≥16 required), list id `token_urlsafe(8)` (11 chars, ≥8
  required, URL-safe by construction). All internal ids (users, items, trips, trip items,
  templates, template items, comments, activity) are SQLite `INTEGER PRIMARY KEY
  AUTOINCREMENT`.
- **Rationale**: the stories require random, URL-safe, unguessable ids of minimum length;
  `secrets` is stdlib.
- **Alternatives considered**: `uuid4().hex` (works, but longer and not URL-safe by
  definition); sequential list ids (guessable — forbidden).

## R4. Schema creation

- **Decision**: `init_db()` in `app/db.py` runs `CREATE TABLE IF NOT EXISTS` for all tables
  and is called once at startup (FastAPI lifespan). The database path stays in `db.py`
  (`SHOPPING_DB`, default `shopping.db`).
- **Rationale**: `stories/CONTRACT.md`: "Create tables at startup if they do not exist."
  Idempotent creation makes data survive restarts (SC-003) and keeps `get_db()` unchanged.
- **Alternatives considered**: migration tooling (no packages allowed, none needed);
  creating tables lazily on first request (racy, less predictable).

## R5. Soft delete for items (US-17)

- **Decision**: deleted items stay in the `items` table with `deleted_at` set. Every other
  query filters `deleted_at IS NULL`. Handlers for `PATCH`/`DELETE`/bought/unavailable/
  comments treat a deleted item as unknown (`404`), and merge never targets one; only
  `POST /api/items/{id}/restore` acts on deleted rows. Restore either clears `deleted_at`
  (with `bought`/`unavailable` reset to `false`, comments intact) or merges the quantity
  into the author's existing to-buy item of the same name and unit — in the merge case the
  deleted row and its comments are hard-deleted for good.
- **Rationale**: US-17 requires comments and every field to survive deletion, the deleted
  item to stay addressable only for restore, and the merge-on-restore case to destroy the
  deleted row. One table keeps author names and comment counts joinable everywhere.
- **Alternatives considered**: a separate `deleted_items` table with comment ownership
  moved on delete (FK gymnastics, loses the "same id after restore" guarantee); hard
  delete (loses comments and restore — violates US-17).

## R6. Ordering and timestamps

- **Decision**: creation order is insertion order. `INTEGER PRIMARY KEY AUTOINCREMENT` ids
  order items, trips, comments, templates and activity; lists (TEXT id) order by SQLite's
  implicit `rowid`. "Newest first" lists (trips, deleted items, activity) are
  `ORDER BY id DESC`; activity reads `LIMIT 50`. Timestamps are
  `datetime.now(timezone.utc).isoformat(timespec="seconds")` → ISO 8601 UTC strings such
  as `2026-12-19T06:05:03+00:00`; the UI renders trip dates as the `YYYY-MM-DD` prefix.
- **Rationale**: row order is authoritative, so second-granularity timestamp collisions can
  never scramble "newest first" or "creation order"; the format satisfies the contract.
- **Alternatives considered**: ordering by timestamp strings (collisions within a second);
  storing epoch numbers (not ISO 8601 on output).

## R7. Memberships, roles and member order

- **Decision**: one `memberships` table keyed `(list_id, user_id)` with `role`
  (`shopper`/`helper`/`member`) and `joined_seq`. The list's shopper is `lists.owner_id`
  and always has a membership row with role `shopper`. `GET /api/lists/{id}` returns the
  owner first, then memberships ordered by `joined_seq`. Joining inserts role `member` with
  `joined_seq = max+1`; joining twice or one's own list is a no-op `200`. Handover sets the
  target's role to `shopper` and the former owner's role to `member` with a fresh
  `joined_seq` (last — "as if they had just joined"). Remove/leave delete the row; a
  rejoining user is a fresh `member`, so a removed helper is a `member` again (US-13).
- **Rationale**: US-01, US-10 and US-13 define exactly this order and role lifecycle; a
  mutable `joined_seq` models "comes last" directly.
- **Alternatives considered**: owner-only column without membership rows (cannot express
  helper/member ordering or join order); append-only membership history (overkill).

## R8. Performance and scale (NEEDS CLARIFICATION — resolved)

- **Decision**: no performance targets are set; design for one family: a few users and
  lists, hundreds of items, modest activity. One SQLite file, one connection per request
  (`get_db()` as scaffolded, `PRAGMA foreign_keys = ON`), writes committed per request.
  No caching, no WAL tuning, no pooling.
- **Rationale**: the spec assumes single-instance deployment with no concurrency or
  multi-node requirements (spec Assumptions); SQLite's default journaling handles a
  sequential family workload far beyond what the stories exercise.
- **Alternatives considered**: WAL mode, connection pools, in-memory caches — unjustified
  complexity under constitution IV.

## R9. Transactions and the activity log (US-20)

- **Decision**: each request runs on one `sqlite3.Connection`. Multi-statement changes
  (finishing a trip, merge-plus-activity, restore-with-merge, handover) run inside one
  transaction (`with conn:`) so list state and log stay consistent. An activity row is
  inserted only on the successful-change path, in the same transaction. Refused requests
  (`401`/`403`/`404`/`409`/`422`) and no-op requests (joining twice, marking a bought item
  bought again, …) insert nothing. Exactly the 17 table actions in US-20 log; everything
  else (PATCH on items and lists, role changes, budget changes, comments, template save)
  logs nothing.
- **Rationale**: US-20 requires one entry per successful change, none for refused or
  no-op requests; the table maps action → subject exactly.
- **Alternatives considered**: SQL triggers (cannot express "no entry for no-op" or the
  subject rules readably); reconstructing the log by diffing state (fragile, slow).

## R10. Snapshots for trips and templates

- **Decision**: `trip_items` stores denormalized snapshots — name, quantity, unit, note,
  category, price, `author_name` — plus a `comments_json` TEXT column holding the item's
  comments at finish time as `[{"text", "author_name"}]` (oldest first), serialized with
  stdlib `json`. Trip `total` = Σ price × quantity over its items (null price counts 0),
  computed at finish time. `template_items` snapshots name, quantity, unit, note,
  category, price in list order; later list changes never touch them.
- **Rationale**: US-05/US-16 require trips to freeze item data and comments; US-18
  requires templates to be snapshots. Denormalized rows keep "often bought" queryable over
  trip items.
- **Alternatives considered**: FKs to live items (semantically wrong — live rows move and
  are deleted); one JSON blob per trip (often-bought aggregation becomes Python-side
  scanning with no structure); a `trip_comments` child table (more joins for no benefit).

## R11. One merge implementation (US-06, US-14, US-17, US-18, US-19)

- **Decision**: a single internal helper `merge_or_create(conn, list_id, author_id, name,
  quantity, unit, *, note, category, price, urgent)` backs add-item, trip re-add, template
  use and restore-merge. It looks for an existing item with the same list and author,
  `deleted_at IS NULL`, `bought = 0`, `unavailable = 0`, equal `LOWER(name)` (trimmed) and
  the same `unit`. On a hit: `quantity = min(existing + requested, 99)`,
  `urgent = existing OR new`, note and category unchanged, response `200` (re-add,
  template use, restore-merge) or `200` (add), activity `item_added` with the item's name.
  On a miss: insert a new item (trip and template items always pass `urgent = false`),
  `201` for add, activity `item_added`.
- **Rationale**: five flows share identical merge semantics (cap 99, note/category kept,
  urgent-OR, never cross authors/units/bought/unavailable); one function prevents drift.
  A shared helper is the smallest common code, not an extra layer (constitution IV).
- **Alternatives considered**: duplicating the logic per endpoint (five copies to keep in
  sync); SQL `INSERT ... ON CONFLICT` (the match rule spans name case, unit and flags —
  clearer in Python).

## R12. Frontend structure

- **Decision**: one `static/app.js` with a small state object (`token`, `user`, `lists`,
  `openListId`, `list`, `trips`, `templates`, `activity`, `categoryFilter`,
  `openCommentsItemId`, …), an `api(path, opts)` wrapper that attaches
  `Authorization: Bearer` from `localStorage.shopping_token` and clears the token on `401`,
  and one `render` function per view (signed-out, home, open list) writing into
  `<main id="app">`. Every action refetches the affected data and re-renders — no full
  reload. Every field gets a `<label>`/`aria-label` and every named list an `aria-label`,
  exactly as written in the stories (CONTRACT.md UI section).
- **Rationale**: no build step is allowed; a single file with per-view rendering is the
  simplest structure a Playwright acceptance suite can address by accessible name.
- **Alternatives considered**: a JS framework or JSX (forbidden by constitution II);
  multiple JS modules (allowed, unnecessary at this size); template strings only without
  state (filter, comments panel and role-dependent buttons get unmanageable).

## R13. Ambiguity: removing the shopper (US-09)

- **Decision**: `DELETE /api/lists/{id}/members/{user_id}` where `user_id` is the list's
  shopper returns `409` and changes nothing, with no activity entry. (The story says only
  "the shopper cannot be removed this way".) Recorded as an Assumption.
- **Rationale**: `409` matches the stories' use of `409` for state conflicts (shopper
  leaves, empty trip, archived list); the caller is the shopper, so `403` would be wrong;
  `422` is reserved for invalid input, and the shopper is a valid member id.
- **Alternatives considered**: `422` (input-validation code used for e.g. handing over to a
  non-member — but here the input names a real member; the conflict is state); `403`
  (wrong actor semantics).

## R14. Ambiguity: list writes while archived (US-12)

- **Decision**: on an archived list, `PATCH /api/lists/{id}` with `title` or `budget`
  returns `409` and changes nothing; only `archived: false` (restore) is accepted, and
  saving a template keeps working. Recorded as an Assumption.
- **Rationale**: US-12 calls an archived list read-only; the spec's Edge Cases generalize
  "all write operations return 409 (except changing `archived` back, saving a template,
  and reading anything)".
- **Alternatives considered**: allowing rename/budget while archived (contradicts the
  read-only generalization; no story grants it).

## R15. Summary semantics (US-08, US-15, US-19)

- **Decision**: over live items only (`deleted_at IS NULL`): `to_buy` = Σ price × quantity
  over items not bought and not unavailable (null price counts 0); `bought` = Σ price ×
  quantity over bought items; `unpriced` = count of items not unavailable with null price
  (bought items included); `urgent` = count of items not bought, not unavailable and
  urgent; `over_budget` = budget set and `to_buy + bought > budget`.
- **Rationale**: US-08 defines the base figures; US-15.3 removes unavailable items from all
  three money figures; US-19.3 defines `urgent`; no story excludes bought items from
  `unpriced`.
- **Alternatives considered**: excluding bought items from `unpriced` too (no basis in the
  stories; US-08.2 counts a not-bought unpriced item and says nothing about exclusion).

## R16. Status-code precedence

- **Decision**: one effective order across endpoints: `401` (auth dependency) → `422`
  (pydantic body/path validation at request parsing) → `404` (unknown list/item/trip/
  template, deleted item where restore is not the target) → `403` (exists but caller lacks
  the role) → `409` (state conflict: archived writes, empty trip, shopper leaves, …) →
  success. Non-integer ids in the path are `422` (invalid input), integer-but-unknown ids
  are `404`.
- **Rationale**: this is what FastAPI produces naturally with R1/R2 and matches every
  acceptance scenario; the only cross-product cases the stories do not pin down (e.g. a
  member hitting an archived list) resolve consistently: permission is judged before
  archived state, so a member gets `403` and a shopper `409`.
- **Alternatives considered**: archived-check before permission (would give `409` to users
  who lack the right anyway — no story supports it).