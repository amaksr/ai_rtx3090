# Phase 0 Research: Family Shopping List (US-01..US-20)

All Technical Context fields were fully determined by the constitution and `requirements.txt`; there were no `NEEDS CLARIFICATION` unknowns. This file records the design decisions the stories leave open, in the Decision / Rationale / Alternatives format.

## D1 — How are requests validated (422 behavior)?

- **Decision**: pydantic 2 request models on each endpoint; invalid input produces FastAPI's automatic `422`. Trimming and length/enum/range rules are enforced in the model validators or in explicit checks that raise `HTTPException(422)`, so that edge cases the framework would accept (e.g. `"dairy"` vs `"Dairy"`, `1.5` vs `1`, missing vs `null`) get the story's exact status code.
- **Rationale**: pydantic 2 is a fixed-stack dependency (constitution II); FastAPI's built-in `422` matches CONTRACT.md's "Invalid input returns `422`" without hand-rolled validation everywhere.
- **Alternatives considered**: manual dict validation in each handler (rejected: more code, error-prone); pydantic v1-style `@validator` (forbidden by constitution II).

## D2 — How are responses shaped?

- **Decision**: handlers return plain `dict`s (via `JSONResponse` semantics) rather than `response_model`s. Field names are exactly those in the stories; extra fields are allowed (CONTRACT.md: "Objects may contain fields not listed in a story; the tests ignore extra fields").
- **Rationale**: full control over names and nullability; avoids response-model coercion surprises; simplest possible (principle IV).
- **Alternatives considered**: `response_model` per endpoint (rejected: duplicates shape definitions already fixed by the stories, and FastAPI would drop/alter fields).

## D3 — How is authentication implemented?

- **Decision**: one FastAPI dependency `current_user` that reads the `Authorization: Bearer <token>` header, looks the token up in `users`, and raises `401` when missing or unknown. `POST /api/users` is the only route without it. Tokens: `secrets.token_urlsafe(16)` (22 URL-safe chars ≥ 16). List ids: `secrets.token_urlsafe(8)` (11 URL-safe chars ≥ 8), uniqueness checked against existing ids.
- **Rationale**: `secrets` is stdlib, gives unguessable ids/tokens as the stories require ("random, URL-safe, at least 8/16 characters"); a dependency centralizes the 401 rule from CONTRACT.md.
- **Alternatives considered**: JWT (rejected: no signing secret story, adds stateless complexity the stories never ask for); `uuid` ids (rejected: `token_urlsafe` is shorter and clearly unguessable); middleware-based auth (rejected: a dependency is the FastAPI idiom and easier to skip for `POST /api/users`).

## D4 — How is membership/role modeled and what is the join order?

- **Decision**: table `list_members(list_id, user_id, role, seq)` storing only non-shopper members (`role` = `helper` | `member`); the shopper is `lists.owner_id`. `members` output = shopper first, then members ordered by `seq` (join order). Joining always inserts role `member`. Handover (`PUT /api/lists/{id}/owner`): new owner gets `owner_id`, former owner becomes a member with `role='member'` and `seq = max(seq)+1` — "as if they had just joined" (US-10), i.e. last. Removing/leaving deletes the row, so a re-join starts as `member` (US-13).
- **Rationale**: keeps a single source of truth for the shopper; makes "former shopper comes last" and "helper who rejoins is a member" fall out naturally.
- **Alternatives considered**: storing the shopper as a member row too (rejected: two sources of truth, order bookkeeping for handover becomes fiddly); a `joined_at` timestamp instead of `seq` (rejected: same result but `seq` is exact under rapid joins and simpler to compare).

## D5 — Timestamps, ordering and identifiers in SQL

- **Decision**: timestamps are ISO 8601 UTC strings: `datetime.now(timezone.utc).isoformat(timespec="seconds")` (e.g. `2026-12-19T05:30:00+00:00`). Every content table has an `INTEGER PRIMARY KEY` rowid used as the creation sequence; "creation order" = `ORDER BY id`; "newest first" = `ORDER BY id DESC`. Deleted items are rows in `items` with `deleted_at NOT NULL`; the activity log is a table where reads take `ORDER BY id DESC LIMIT 50`.
- **Rationale**: rowid ordering is exact where timestamps can tie (US-20.6 cap test adds 55 items quickly); one timestamp format everywhere satisfies "ISO 8601 strings in UTC"; soft-delete keeps comments, `deleted_at` and the restore-merge rule (US-17) simple.
- **Alternatives considered**: separate `deleted_items` table (rejected: duplicates the item shape and the restore copy code); ordering by timestamp (rejected: ties); `strftime`-based UTC with `Z` suffix (accepted variant risk recorded: both `+00:00` and `Z` are ISO 8601 UTC; tests per CONTRACT.md only need a parseable ISO string).

## D6 — How much structure: one module or service layer?

- **Decision**: everything in `app/routes.py` (all routers on the existing `APIRouter(prefix="/api")`), with small module-level helper functions: `merge_or_create_item`, `log_activity`, `list_payload`, `item_payload`, `require_member`, `require_shopper`, `archive_guard`. No service/repository classes, no `models/` package.
- **Rationale**: constitution principle IV (no extra layers) and V (the tree shows `routes.py` as the API home); the shared merge rule (US-06/14/17/18) needs exactly one function, not an abstraction.
- **Alternatives considered**: `app/services/` + `app/schemas/` packages (rejected: extra layers the constitution forbids); splitting routes across many modules (allowed by the `routes.py` comment but unnecessary for one coherent domain).

## D7 — Trip items, template items and comments snapshots

- **Decision**: `trip_items` stores a full snapshot (name, quantity, note, author_name, category, unit, price) plus a JSON array of the item's comments at finish time (`comments_json`: `[{"text", "author_name"}]`, oldest first). `template_items` stores a snapshot (name, quantity, unit, note, category, price). Templates are copied on save, so later list changes do not alter them (US-18).
- **Rationale**: trips and templates must be frozen records ("later changes of the list do not change the template"); snapshotting avoids joins against rows that are later deleted or merged away. `comments_json` (stdlib `json`) is simpler than a per-trip comment table since trip comments are never queried individually.
- **Alternatives considered**: referencing live items from trips (rejected: items get deleted/restored/merged; history would drift); relational trip-comment table (rejected: no query needs it).

## D8 — Often-bought (US-11) computation

- **Decision**: compute in Python from that list's trip rows: group `trip_items` by `(name.lower(), unit)`, `trips` = count of distinct trips containing the name+unit, `quantity` = sum, `name` spelled as in the newest trip that has it; sort by `trips` desc, `quantity` desc, name asc (case-insensitive), unit asc; take 5.
- **Rationale**: at most a few hundred trip items per family list; Python grouping is shorter and clearer than SQL `GROUP BY` with the "newest spelling" rule, and principle IV favors the simplest correct thing.
- **Alternatives considered**: SQL aggregation (rejected: newest-spelling and case-insensitive grouping make the SQL longer, not shorter).

## D9 — Archive gate and status codes

- **Decision**: a helper `ensure_not_archived(conn, list_id)` raising `409` is called at the top of every write path on a list's data (add/change/delete item, bought, unavailable, finish trip, re-add, restore, use template, comment, join). Saving a template is deliberately NOT gated (US-18: "Saving works in an archived list too"). Reads are never gated.
- **Rationale**: matches the story table exactly; one helper prevents forgetting the gate anywhere.
- **Alternatives considered**: a middleware/route guard for all `/api/lists/{id}/*` writes (rejected: too coarse — `GET` reads and template saving must pass, and item/trip/template routes are keyed by item/trip/template id, not list id).

## D10 — Frontend architecture

- **Decision**: single `static/app.js`, no framework, no build step. State = `{token, me, lists, openListId, list, items, deleted, trips, frequent, templates, activity}` kept in `localStorage.shopping_token` for the token only; a `api(path, opts)` helper adds the `Bearer` header; after every mutation the affected views are re-rendered from fresh GETs (no full reload, CONTRACT.md). Rendering builds DOM with `<label>`-associated fields and `aria-label` on every named list, exactly as the stories' labels. "To buy" is a fixed heading `h2` plus a list element with `aria-label="To buy"`; role-gated controls follow FR-038.
- **Rationale**: the contract fixes the stack and the accessible-name test strategy; a plain render function per section is the simplest way to hit both.
- **Alternatives considered**: a small framework or template library (forbidden: no build step, no new packages); innerHTML string templates (rejected: event wiring and escaping get messy; DOM building is direct).

## D11 — How are the 120 acceptance criteria verified?

- **Decision**: `tests/test_api.py` with `fastapi.testclient.TestClient` covers the API criteria (US-XX API and flag/ordering criteria) against a temp `SHOPPING_DB` per test session; UI criteria (the ones phrased as page behavior) are verified manually via `quickstart.md` scenarios, optionally with playwright. No server is ever started in the foreground (constitution).
- **Rationale**: TestClient exits on its own; the criteria split cleanly into API-testable and page-observable.
- **Alternatives considered**: full playwright suite for everything (rejected: slow, and the constitution's non-foreground rule favors TestClient); no tests in this stage at all beyond quickstart (the plan only prepares for them; `/speckit.implement` writes them).

## D12 — Concurrency and connections

- **Decision**: keep `get_db()` as-is (one connection per request, `check_same_thread=False`, `PRAGMA foreign_keys = ON`). Multi-statement writes (trip finish, restore-merge, re-add) run inside one connection with an explicit `BEGIN IMMEDIATE`/commit. Schema creation runs once at startup (`lifespan` or first-request guard in `routes.py`).
- **Rationale**: the existing `db.py` is kept (principle III); explicit transactions make each story operation atomic (e.g. finish trip removes items and inserts trip rows together).
- **Alternatives considered**: a connection pool or WAL tuning (rejected: a small family app does not need it; no story mentions concurrent load).

## Consolidated outcome

No `NEEDS CLARIFICATION` markers remain in the Technical Context or anywhere in this research; the plan is ready for Phase 1 design.