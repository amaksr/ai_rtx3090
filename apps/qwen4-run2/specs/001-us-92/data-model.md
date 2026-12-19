# Phase 1 Data Model: Family Shopping List (US-01..US-20)

Entities, fields, relationships, validation rules and state transitions, all derived from `specs/001-us-92/spec.md` / `stories/US-92.md`. Persistence: SQLite (stdlib `sqlite3`), file from `SHOPPING_DB` (default `shopping.db`), tables created at startup. Timestamps: ISO 8601 UTC strings. IDs: `INTEGER PRIMARY KEY` rowids except list ids (random URL-safe string).

## Entities

### User (US-01)

| Field | Type | Rules |
|---|---|---|
| id | int | rowid |
| name | text | trimmed, 1–40 chars; missing/empty/too long → `422` |
| token | text | `secrets.token_urlsafe(16)` (≥16 chars); secret, sent as `Authorization: Bearer <token>`; missing/unknown token → `401` |

### List (US-01, US-08, US-12)

| Field | Type | Rules |
|---|---|---|
| id | text | random URL-safe (`secrets.token_urlsafe(8)`, ≥8 chars), unique, unguessable |
| title | text | trimmed, 1–60 chars |
| owner_id | int → User.id | the shopper; creator is owner |
| budget | int \| null | cents; when set 1–10000000; `PATCH` with `null` clears; only shopper; `0` → `422` |
| archived | bool | default `false`; only shopper changes it; non-bool → `422` |
| created | rowid | creation order for `GET /api/lists` |

Relationships: one list has one shopper (owner), many members, many items, many trips, many activity entries.

### Membership (US-01, US-09, US-10, US-13)

Link table between User and List for non-shopper members.

| Field | Type | Rules |
|---|---|---|
| list_id | text → List.id | |
| user_id | int → User.id | |
| role | text | `helper` \| `member` (the shopper is `lists.owner_id`, never a row here) |
| seq | int | join order; `members` output = shopper first, then by `seq` |

Rules: joining inserts role `member` (joining twice or joining your own list: `200`, no change, no activity entry); removing (`DELETE .../members/{user_id}`, shopper only) or leaving (`POST .../leave`) deletes the row — the user's items stay in the list with their name, and they may join again as `member`. Shopper leaving → `409`; removing a non-member → `404`; removing by a member → `403`; the shopper can never be removed this way. Role change (`PUT .../members/{user_id}/role`): only `helper`/`member` accepted (`shopper` → `422`); shopper only; user not in list or is the shopper → `404`. Handover (`PUT /api/lists/{id}/owner`): target must be a member (`422` otherwise); new owner becomes `owner_id`, former owner becomes a member row with `seq = max(seq)+1` (last), role `member`; all shopper-only rights move; items keep authors and flags.

### Item (US-02..US-04, US-06, US-07, US-08, US-14, US-15, US-16, US-17, US-19)

A request in a list; also the storage for deleted items (soft delete, US-17).

| Field | Type | Rules |
|---|---|---|
| id | int | rowid |
| list_id | text → List.id | belongs to one list |
| author_id | int → User.id | set at creation; `author_name` joined for output |
| name | text | trimmed, 1–100 chars |
| quantity | int | 1–99, default 1; `0`, `100`, `1.5`, `"abc"` → `422` |
| note | text \| null | ≤200 chars, default `null`; `"note": null` in `PATCH` clears |
| category | text | one of `Produce`, `Dairy`, `Bakery`, `Meat`, `Household`, `Other`; default `Other`; any other value incl. wrong case → `422`; merge keeps the existing item's category |
| unit | text | one of `pcs`, `kg`, `l`, `pack`; default `pcs`; wrong value/case → `422`; merge requires the same unit |
| price | int \| null | cents, 0–100000, default `null`; `-1`, `100001`, `1.5`, `"abc"` → `422`; `"price": null` in `PATCH` clears |
| bought | bool | default `false`; set by shopper/helpers only (`PUT .../bought`); marking sets `unavailable=false` |
| unavailable | bool | default `false`; set by shopper/helpers only (`PUT .../unavailable`); marking sets `bought=false` |
| urgent | bool | default `false`; author-only via `PATCH`; `"maybe"`/`null` → `422` |
| created | rowid | creation order |
| deleted_at | text \| null | `NULL` = live item; set by `DELETE /api/items/{id}` (author only, `204`); non-null items are deleted (see DeletedItem) |

Output `comments` field: count of the item's live comments (US-16).

**Access**: only the author may `PATCH`/`DELETE` (shopper included → `403`); shopper/helpers may set bought/unavailable on any item of the list; non-members → `403`; unknown item → `404`; archived list writes → `409`.

**Merge rule (US-06, US-14, US-17, US-18)** — applies when an item is created from a new request, a re-added trip, a restore or a used template: if the same author already has a **live, not-bought, not-unavailable** item in the same list with the same `name.lower()` (after trim) and same `unit`, the quantities are summed, capped at 99, and the existing item is returned with `200` (new request/restore) — its note, category and price stay unchanged; the result is urgent if either side was urgent (US-19). Otherwise a new item is created with `201`. Trip/template items are never urgent on their own.

### Comment (US-16)

| Field | Type | Rules |
|---|---|---|
| id | int | rowid |
| item_id | int → Item.id | deleted items are unreachable (`404`) |
| author_id | int → User.id | |
| text | text | trimmed, 1–300 chars; empty/too long → `422` |
| created | rowid | oldest-first ordering |

Anyone in the list may read and write; others → `403`; archived list write → `409`, read works. Copied into trip items as `{"text", "author_name"}` at finish time.

### DeletedItem (US-17)

Not a separate table: an Item row with `deleted_at` set.

- Not in the list's items, summary or trips; never merged into; every request to it except `POST /api/items/{id}/restore` returns `404` (change, bought, comment, delete again).
- `GET /api/lists/{id}/deleted`: item fields + `deleted_at`, last deleted first (`ORDER BY deleted_at DESC, id DESC`), for shopper and members.
- Restore (author only, else `403`; not-deleted/unknown → `404`; archived list → `409`): back to live with everything it had (comments included) but `bought=false`, `unavailable=false`; if the author has a live to-buy item with same name+unit, quantities merge (cap 99) per the merge rule and the deleted row **and its comments are deleted for good**.

### Trip (US-05, US-07, US-08, US-14, US-16)

| Field | Type | Rules |
|---|---|---|
| id | int | rowid |
| list_id | text → List.id | |
| finished_at | text | ISO 8601 UTC |
| created | rowid | `GET .../trips` newest first |

`total` (output) = sum of `price × quantity` over its trip items (unpriced count as 0).

### TripItem (snapshot, US-05, US-07, US-08, US-14, US-16, US-19)

| Field | Type | Rules |
|---|---|---|
| trip_id | int → Trip.id | |
| name, quantity, note, author_name, category, unit, price | | copied from the item at finish time |
| comments_json | text | `[{"text", "author_name"}]` oldest first, copied at finish time |

Created by `POST /api/lists/{id}/trips` (shopper/helpers only, else `403`; no bought items → `409`, nothing changes incl. `unavailable` flags; archived → `409`): every bought item becomes a trip item and is removed from the list; items that stay get `unavailable=false`. Re-add (`POST /api/trips/{id}/readd`, shopper/members, archived → `409`, unknown → `404`): every trip item is added to its list as an item of the current user with the merge rule and the trip item's quantity, note, category, unit, price — never urgent; response is all items of the list.

### Template (US-18)

| Field | Type | Rules |
|---|---|---|
| id | int | rowid |
| user_id | int → User.id | private; another user's or unknown id → `404` |
| name | text | trimmed, 1–60 chars |
| created | rowid | `GET /api/templates` creation order |

### TemplateItem (snapshot, US-18)

| Field | Type | Rules |
|---|---|---|
| template_id | int → Template.id | |
| name, quantity, unit, note, category, price | | copied from the list's still-to-buy items (not bought, not unavailable, all authors, list order) at save time; later list changes do not alter the template |

Save (`POST /api/lists/{id}/templates`, shopper/members, trimmed name required else `422`): nothing to buy → `409`; works in an archived list. Use (`POST /api/lists/{id}/templates/{template_id}/use`, archived → `409`): all template items added as items of the current user with the merge rule, never urgent; response is all items of the list. Delete: own template → `204`; `DELETE /api/templates/{id}`.

### ActivityEntry (US-20)

| Field | Type | Rules |
|---|---|---|
| id | int | rowid |
| list_id | text → List.id | |
| user_id | int → User.id | `user_name` joined for output |
| action | text | one of the 17 codes below |
| subject | text \| null | per the US-20 table |
| at | text | ISO 8601 UTC |

`GET /api/lists/{id}/activity`: last 50, newest first (`ORDER BY id DESC LIMIT 50`), shopper and members, also in archived lists; others → `403`. One entry per successful, change-making action; refused (`403`/`409`/`422`) or no-change requests add nothing.

Action codes and subjects (verbatim from US-20): `item_added` (name; also on merge), `item_deleted` (name), `item_restored` (name; also on merge), `item_bought` (name), `item_unbought` (name), `item_unavailable` (name), `item_available` (name), `trip_finished` (item names joined with `, `), `trip_readded` (same), `template_used` (template name), `member_joined` (`null`), `member_left` (`null`), `member_removed` (name of removed person), `shopper_changed` (name of new shopper), `list_renamed` (new title), `list_archived` (`null`), `list_restored` (`null`). Composite actions log only their own entry (marking a bought item unavailable logs only `item_unavailable`; using a template logs only `template_used`, no `item_added`s).

## State transitions

**Item flags** (invariant: never bought and unavailable at once):

```text
live(to buy) --PUT bought=true-->          bought          (unavailable cleared)
live(to buy) --PUT unavailable=true-->     unavailable     (bought cleared)
bought      --PUT bought=false-->          live
unavailable --PUT unavailable=false-->     live
bought      --PUT unavailable=true-->      unavailable     (bought cleared)
unavailable --PUT bought=true-->           bought          (unavailable cleared)
live        --author DELETE-->             deleted (deleted_at set; restorable)
deleted     --author POST restore-->       live (bought=false, unavailable=false)
                                            | or merged into the author's live
                                            | same name+unit item (cap 99), then gone for good
any live    --trip finished (bought)-->    gone from list (trip item created)
any live    --trip finished (staying)-->   live with unavailable=false
```

**List archive** (`archived`): `false → true` (shopper) makes the list read-only — all writes `409` (add/change/delete item, bought, unavailable, finish trip, re-add, restore, use template, comment, join); saving a template still works; all reads work; `true → false` restores everything.

**Role**: `member ↔ helper` (shopper only); `member → shopper` (handover, former shopper becomes `member` last); join/leave/remove always yield `member` on re-entry.

## SQL schema (created at startup if tables do not exist)

```sql
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  token TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS lists (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  owner_id INTEGER NOT NULL REFERENCES users(id),
  budget INTEGER,
  archived INTEGER NOT NULL DEFAULT 0,
  created INTEGER
);

CREATE TABLE IF NOT EXISTS list_members (
  list_id TEXT NOT NULL REFERENCES lists(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  role TEXT NOT NULL,              -- 'helper' | 'member'
  seq INTEGER NOT NULL,
  PRIMARY KEY (list_id, user_id)
);

CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  list_id TEXT NOT NULL REFERENCES lists(id),
  author_id INTEGER NOT NULL REFERENCES users(id),
  name TEXT NOT NULL,
  quantity INTEGER NOT NULL DEFAULT 1,
  note TEXT,
  category TEXT NOT NULL DEFAULT 'Other',
  unit TEXT NOT NULL DEFAULT 'pcs',
  price INTEGER,
  bought INTEGER NOT NULL DEFAULT 0,
  unavailable INTEGER NOT NULL DEFAULT 0,
  urgent INTEGER NOT NULL DEFAULT 0,
  created INTEGER,
  deleted_at TEXT                  -- NULL = live item
);

CREATE TABLE IF NOT EXISTS comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_id INTEGER NOT NULL REFERENCES items(id),
  author_id INTEGER NOT NULL REFERENCES users(id),
  text TEXT NOT NULL,
  created INTEGER
);

CREATE TABLE IF NOT EXISTS trips (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  list_id TEXT NOT NULL REFERENCES lists(id),
  finished_at TEXT NOT NULL,
  created INTEGER
);

CREATE TABLE IF NOT EXISTS trip_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  trip_id INTEGER NOT NULL REFERENCES trips(id),
  name TEXT NOT NULL,
  quantity INTEGER NOT NULL,
  note TEXT,
  author_name TEXT NOT NULL,
  category TEXT NOT NULL,
  unit TEXT NOT NULL,
  price INTEGER,
  comments_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS templates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  name TEXT NOT NULL,
  created INTEGER
);

CREATE TABLE IF NOT EXISTS template_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  template_id INTEGER NOT NULL REFERENCES templates(id),
  name TEXT NOT NULL,
  quantity INTEGER NOT NULL,
  unit TEXT NOT NULL,
  note TEXT,
  category TEXT NOT NULL,
  price INTEGER
);

CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  list_id TEXT NOT NULL REFERENCES lists(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  action TEXT NOT NULL,
  subject TEXT,
  at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS items_list ON items(list_id, deleted_at);
CREATE INDEX IF NOT EXISTS comments_item ON comments(item_id);
CREATE INDEX IF NOT EXISTS trip_items_trip ON trip_items(trip_id);
CREATE INDEX IF NOT EXISTS template_items_template ON template_items(template_id);
CREATE INDEX IF NOT EXISTS activity_list ON activity(list_id, id);
```

`created` columns hold a monotonically increasing counter (e.g. `max(rowid)+1` within the table or a shared timestamp+counter) so ordering is exact even when several rows are written in the same second; `lists` additionally sorts by `created`.