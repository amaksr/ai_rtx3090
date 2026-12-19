# Phase 1 Data Model: Family Shopping List (US-01..US-20)

Branch `001-us-92`. Entities, fields, validation rules, state transitions and the SQLite schema. Field names, bounds and enumerations are copied from `stories/US-92.md` / `stories/CONTRACT.md` (via `spec.md` FR-001..FR-134). Money is integer cents; booleans are stored as 0/1; timestamps are ISO 8601 UTC strings.

## Entities

### User

Identifies a person; no password. Created by `POST /api/users`.

| Field | Type | Rules |
|---|---|---|
| `id` | int | autoincrement, primary key |
| `name` | string | trimmed, 1–40 characters; missing/empty/too long → `422` (US-01.1) |
| `token` | string | `secrets.token_urlsafe(24)` (32 chars ≥ 16), unique; sent as `Authorization: Bearer <token>`; missing/unknown → `401` (FR-002) |

### List

A shared shopping list. The creator is its **shopper** (owner). Its `id` is shared so family members can join.

| Field | Type | Rules |
|---|---|---|
| `id` | string | random (`secrets.token_urlsafe(8)`, 11 chars ≥ 8), URL-safe, unique, unguessable (FR-011) |
| `title` | string | trimmed, 1–60 characters; empty/too long → `422` (US-01.3); rename uses the same rules (FR-058) |
| `owner_id` / `owner_name` | int / string | the shopper; kept in sync with the `members` row of role `shopper` (R5) |
| `budget` | int \| null | 1–10000000 cents or null; `0`/over/out-of-range → `422`; only the shopper sets it, `null` clears (FR-051, US-08.3) |
| `archived` | bool | `false` for new lists; only the shopper changes it; `"archived": "yes"` → `422` (FR-072, US-12.1) |

`members` (in `GET /api/lists/{id}`): everyone in the list — **shopper first, then members in joining order** — each `{id, name, role}` with `role ∈ {"shopper", "helper", "member"}` (FR-014, FR-078).

**List states**: `active` ⇄ `archived` (shopper only, via `PATCH /api/lists/{id}`). An archived list is read-only: writes return `409` and change nothing; reads work; saving a template works; `PATCH /api/lists/{id}` itself still works (it is how restore happens — R14.5).

**Handover** (`PUT /api/lists/{id}/owner`): target member becomes `shopper`; former shopper becomes `member` and moves to the end of joining order, as if just joined (US-10.1). `user_id` not a member → `422`; actor not the shopper → `403`; unknown list → `404` (US-10.3).

### Membership

Joining record inside a list; also stores the role.

| Field | Type | Rules |
|---|---|---|
| `list_id` | string | FK → list |
| `user_id` | int | FK → user; unique per list |
| `role` | string | `"shopper"`, `"helper"`, `"member"`; joining always creates `"member"` (FR-078) |
| `seq` | int | joining sequence; display order is shopper first, then `seq` ascending; handover gives the former shopper a fresh `seq` (R5) |

**Role transitions**: join → `member`; shopper sets `helper` ⇄ `member` via `PUT /api/lists/{id}/members/{user_id}/role` (any other role → `422`; user not in list or is the shopper → `404`; actor not shopper → `403`; FR-079). Handover: new shopper `shopper`, former shopper `member` (FR-081). Removed/left users lose their row entirely; rejoining creates a fresh `member` row (US-09.4, US-13.4).

**Powers** (FR-022, FR-028, FR-031, FR-051, FR-058–FR-060, FR-065, FR-079–FR-080, FR-092, FR-101, FR-109, FR-119):

| Action | shopper | helper | member | outsider |
|---|---|---|---|---|
| read list, items, trips, summary, frequent, deleted, activity, comments | ✓ | ✓ | ✓ | `403` |
| add / comment / re-add trip / use template / save template | ✓ | ✓ | ✓ | `403` |
| change / delete own item, restore own item | ✓ | ✓ | ✓ | `403` |
| mark bought / unavailable, finish trip | ✓ | ✓ | `403` | `403` |
| rename, budget, archive/restore, remove member, set role, hand over | ✓ | `403` | `403` | `403` |
| change / delete someone else's item | `403` | `403` | `403` | `403` |

### Item

One requested product in a list, by one author.

| Field | Type | Rules |
|---|---|---|
| `id` | int | autoincrement; stable across delete/restore (US-17.3) |
| `list_id` | string | FK → list; an item belongs to exactly one list |
| `name` | string | trimmed, 1–100 characters → else `422` (US-02.2) |
| `quantity` | int | 1–99, default 1; `0`, `100`, `1.5`, `"abc"` → `422`; merged quantity caps at 99 (FR-021, US-06.2) |
| `note` | string \| null | up to 200 characters, default `null`; longer → `422`; `PATCH null` clears |
| `category` | string | one of `Produce`, `Dairy`, `Bakery`, `Meat`, `Household`, `Other`; default `Other`; any other value or case → `422` (FR-044) |
| `unit` | string | one of `pcs`, `kg`, `l`, `pack`; default `pcs`; any other value or case → `422` (FR-085) |
| `price` | int \| null | cents per unit, 0–100000, default `null`; `-1`, `100001`, `1.5`, `"abc"` → `422`; `PATCH null` clears (FR-050) |
| `bought` | bool | default `false`; set only via `PUT /api/items/{id}/bought` (FR-030) |
| `unavailable` | bool | default `false`; set only via `PUT /api/items/{id}/unavailable` (FR-092) |
| `urgent` | bool | default `false`; set via add/`PATCH` by the author only (FR-122, US-19.1) |
| `author_id` / `author_name` | int / string | the creator; only the author may change, delete or restore |
| `created_at` | string | ISO 8601 UTC; creation order = `id` order |
| `comments` | int | count of the item's comments (FR-102) |
| `deleted_at` | string \| null | storage only; set by DELETE, `null` while active (R6) |

**Item state transitions** (the UI list an item appears in):

```text
                 mark bought (shopper/helper)        unmark (shopper/helper)
   To buy ────────────────────────────────▶ Bought ────────────────────────▶ To buy
   To buy / Bought                          ▲│
        │  mark unavailable (shopper/helper) ││ mark bought clears unavailable
        ▼                                   │▼
   Not available ── "Back to list" ─────────┘        finish trip: bought items leave
        │                                                      permanently (hard delete)
        │ DELETE (author)                                    finish trip: remaining items
        ▼                                                    get unavailable = false
   Deleted (deleted_at set; 404 for everything except restore;
   excluded from items, summary, trips, merging)
        │ POST /api/items/{id}/restore (author only)
        ▼
   To buy (same id, same fields incl. comments; bought = unavailable = false)
        └─ or, if the author has a matching to-buy item (same name+unit):
           merged into it per the merge rule; the deleted row and its comments
           are gone for good; response is the surviving item (US-17.4)
```

Invariants: never `bought` and `unavailable` at once — setting one clears the other (FR-093, US-15.2); an unavailable item is never merged into and never counted in the summary (FR-094/095); unavailable flags reset to `false` for all remaining items when a trip is finished (FR-096).

**Merge rule** (R7; used by add, trip re-add, template use, restore): match = same list, same author, active, not bought, not unavailable, same `unit`, `lower(trimmed name)` equal. Result: existing item with `quantity = min(existing + incoming, 99)`, note/category/price unchanged, `urgent = a OR b`, respond `200`; no match → new item, `201`.

### Comment

Discussion message on one item; snapshotted into trips.

| Field | Type | Rules |
|---|---|---|
| `id` | int | autoincrement |
| `item_id` | int | FK → item |
| `text` | string | trimmed, 1–300 characters; empty/too long → `422` (US-16.1) |
| `author_id` / `author_name` | int / string | the commenter (any list member, not only the item's author) |
| `created_at` | string | ISO 8601 UTC; comments listed oldest first (FR-100) |

Writing to a deleted item → `404` (US-17.2); writing in an archived list → `409`, reading works (FR-101); non-members → `403`.

### Trip

A finished shopping trip; a frozen snapshot.

| Field | Type | Rules |
|---|---|---|
| `id` | int | autoincrement |
| `list_id` | string | FK → list |
| `finished_at` | string | ISO 8601 UTC; "History" shows the `YYYY-MM-DD` part (FR-037) |
| `total` | int | sum of `price × quantity` over its items (FR-053) |
| `items` | snapshot | per item: `name`, `quantity`, `note`, `author_name`, `category`, `unit`, `price`, `comments: [{text, author_name}]` oldest first (FR-035, FR-046, FR-053, FR-087, FR-102) |

Finished by shopper/helper (`POST /api/lists/{id}/trips`): every bought item is snapshotted and hard-deleted from the list; unbought items stay and get `unavailable = false`; no bought items → `409`, nothing changes (FR-033, FR-096). Listed newest first (FR-034). Later list changes never alter a trip.

### Template

A private, reusable snapshot of a user's to-buy items.

| Field | Type | Rules |
|---|---|---|
| `id` | int | autoincrement |
| `user_id` | int | FK → user; templates are private — another user's template or an unknown id → `404` (FR-119) |
| `name` | string | trimmed, 1–60 characters; empty → `422` (FR-114) |
| `items` | snapshot | per item: `name`, `quantity`, `unit`, `note`, `category`, `price`, in list order; saved from items not bought and not unavailable, all authors (FR-114/115) |

Saved per list (works in archived lists; nothing to buy → `409`), listed per user in creation order (`GET /api/templates`), used in a list of the user with the merge rule (archived → `409`), deleted by the owner (`204`). Snapshot is frozen at save time.

### Deleted item

An item with `deleted_at` set — same fields as Item plus `deleted_at` (FR-108). Excluded from items, summary, trips and merging; everything except restore returns `404` (FR-107). `GET /api/lists/{id}/deleted` returns them last-deleted first.

### Activity entry

One logged action in a list (FR-128/129).

| Field | Type | Rules |
|---|---|---|
| `id` | int | autoincrement; newest first = `id DESC` |
| `list_id` | string | FK → list |
| `user_id` | int | FK → user; `user_name` in the response is this person |
| `at` | string | ISO 8601 UTC |
| `action` | string | exactly one of the 17 codes of FR-129: `item_added`, `item_deleted`, `item_restored`, `item_bought`, `item_unbought`, `item_unavailable`, `item_available`, `trip_finished`, `trip_readded`, `template_used`, `member_joined`, `member_left`, `member_removed`, `shopper_changed`, `list_renamed`, `list_archived`, `list_restored` |
| `subject` | string \| null | per the FR-129 table (item name, joined trip item names, template name, removed/new-shopper name, new title, or `null`) |

Written only for successful, change-making requests, in the same transaction as the change; refused (401/403/404/409/422) and no-op requests add nothing (FR-130/131). Only the last 50 per list are returned.

## Relationships

```text
users 1──* members *──1 lists 1──* items 1──* comments
users 1──* lists (owner_id)          │
users 1──* templates 1──* (template item snapshots, JSON)
lists 1──* trips 1──* trip_items (snapshot; comments JSON per trip item)
lists 1──* activity
items 1──* (trip item snapshots: copied at finish, source row hard-deleted)
```

- A user owns 0..n lists (shopper) and joins 0..n lists (member row).
- An item belongs to exactly one list and one author; comments belong to exactly one item.
- A trip belongs to one list; its items are snapshots (no FK back to items).
- A template belongs to one user, independent of lists; using it creates items in a list.
- Activity entries belong to one list and one user.

## SQLite schema (DDL)

Created at startup with `CREATE TABLE IF NOT EXISTS` in `app/db.py`; file from `SHOPPING_DB` (default `shopping.db`); foreign keys on (`PRAGMA foreign_keys = ON` in `get_db()`).

```sql
CREATE TABLE IF NOT EXISTS users (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL,
    token TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS lists (
    id        TEXT PRIMARY KEY,
    title     TEXT NOT NULL,
    owner_id  INTEGER NOT NULL REFERENCES users(id),
    budget    INTEGER,
    archived  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS members (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id TEXT NOT NULL REFERENCES lists(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    role    TEXT NOT NULL CHECK (role IN ('shopper', 'helper', 'member')),
    seq     INTEGER NOT NULL,
    UNIQUE (list_id, user_id)
);

CREATE TABLE IF NOT EXISTS items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id     TEXT NOT NULL REFERENCES lists(id),
    author_id   INTEGER NOT NULL REFERENCES users(id),
    name        TEXT NOT NULL,
    quantity    INTEGER NOT NULL DEFAULT 1,
    note        TEXT,
    category    TEXT NOT NULL DEFAULT 'Other',
    unit        TEXT NOT NULL DEFAULT 'pcs',
    price       INTEGER,
    bought      INTEGER NOT NULL DEFAULT 0,
    unavailable INTEGER NOT NULL DEFAULT 0,
    urgent      INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    deleted_at  TEXT
);

CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id    INTEGER NOT NULL REFERENCES items(id),
    author_id  INTEGER NOT NULL REFERENCES users(id),
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id     TEXT NOT NULL REFERENCES lists(id),
    finished_at TEXT NOT NULL,
    total       INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS trip_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id     INTEGER NOT NULL REFERENCES trips(id),
    name        TEXT NOT NULL,
    quantity    INTEGER NOT NULL,
    note        TEXT,
    category    TEXT NOT NULL,
    unit        TEXT NOT NULL,
    price       INTEGER,
    author_name TEXT NOT NULL,
    comments    TEXT NOT NULL DEFAULT '[]'   -- JSON [{text, author_name}], oldest first
);

CREATE TABLE IF NOT EXISTS templates (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    name    TEXT NOT NULL,
    items   TEXT NOT NULL DEFAULT '[]'       -- JSON [{name, quantity, unit, note, category, price}]
);

CREATE TABLE IF NOT EXISTS activity (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id TEXT NOT NULL REFERENCES lists(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    at      TEXT NOT NULL,
    action  TEXT NOT NULL,
    subject TEXT
);
```

Ordering rules that follow from the schema: items creation order `ORDER BY id`; trips newest first `ORDER BY id DESC`; deleted items last-deleted first `ORDER BY deleted_at DESC, id DESC`; comments oldest first `ORDER BY id`; activity newest first `ORDER BY id DESC LIMIT 50`; `GET /api/lists` creation order via implicit `rowid`; members shopper first, then `seq ASC`.

Indexes (all small-data, one per lookup path): `members(list_id)`, `items(list_id)`, `items(author_id)`, `comments(item_id)`, `trips(list_id)`, `trip_items(trip_id)`, `activity(list_id)`.