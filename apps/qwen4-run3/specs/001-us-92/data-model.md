# Phase 1 Data Model: US-92 Family shopping list (US-01..US-20)

Derived from `spec.md` and `stories/US-92.md`. All entities live in one SQLite database
(`SHOPPING_DB`, default `shopping.db`), tables created at startup (`research.md` R4).

Conventions: internal ids are `INTEGER PRIMARY KEY AUTOINCREMENT` (insertion order is the
canonical order); booleans are stored `0`/`1` and exposed as JSON `true`/`false`; money is
integer cents; timestamps are ISO 8601 UTC text; strings that the stories call "trimmed"
are stored trimmed.

## Entities

### User

| Field | Type | Rules |
|---|---|---|
| `id` | int | auto; exposed in JSON |
| `name` | text | trimmed, 1–40 characters, otherwise `422`; not unique |
| `token` | text | random via `secrets.token_urlsafe(12)` (16 chars ≥ 16 required); unique lookup key; no password |
| `created_at` | text | ISO 8601 UTC |

### List

| Field | Type | Rules |
|---|---|---|
| `id` | text | primary key; random URL-safe via `secrets.token_urlsafe(8)` (11 chars ≥ 8 required); unguessable |
| `title` | text | trimmed, 1–60 characters, otherwise `422` |
| `owner_id` | int → User | the creator is the **shopper** |
| `budget` | int \| null | cents; when set, 1–10000000, otherwise `422`; `null` clears; new lists `null` |
| `archived` | bool | default `false`; only the shopper changes it |
| `created_at` | text | ISO 8601 UTC; creation order for `GET /api/lists` is rowid order |

Exposed JSON: `{id, title, owner_id, owner_name, budget, archived}` (+ `members` on the
single-list GET, see Membership).

### Membership

Link between a User and a List; composite key `(list_id, user_id)`.

| Field | Type | Rules |
|---|---|---|
| `list_id` | text → List | |
| `user_id` | int → User | |
| `role` | text | `shopper` \| `helper` \| `member`; the owner's row is `shopper`; joining always creates `member` |
| `joined_seq` | int | join order; `max+1` on join; a handover gives the former shopper a fresh (last) value |

Ordering rule: the shopper first, then members by `joined_seq`. Exposed in
`GET /api/lists/{id}` as `members: [{id, name, role}]`.

### Item

A request in a list. The core entity; five stories extend it.

| Field | Type | Rules |
|---|---|---|
| `id` | int | auto; stable across delete/restore (US-17.3) |
| `list_id` | text → List | |
| `author_id` | int → User | only the author may change/delete/restore it |
| `name` | text | trimmed, 1–100 characters, otherwise `422`; merge matching is case-insensitive after trimming |
| `quantity` | int | 1–99, default 1; merge caps the sum at 99; float/str/0/100 → `422` |
| `unit` | text | `pcs` \| `kg` \| `l` \| `pack`, default `pcs`; anything else → `422`; part of the merge key |
| `category` | text | `Produce` \| `Dairy` \| `Bakery` \| `Meat` \| `Household` \| `Other`, default `Other`; case-sensitive, anything else → `422` |
| `price` | int \| null | cents per unit, 0–100000, default `null`; `-1`/`100001`/`1.5`/`"abc"` → `422`; `null` in PATCH clears |
| `note` | text \| null | ≤ 200 characters, default `null`; `null` in PATCH clears; merge keeps the existing note |
| `urgent` | bool | default `false`; `"maybe"`/`null` → `422`; merge result is urgent if either side was |
| `bought` | bool | default `false`; mutually exclusive with `unavailable` |
| `unavailable` | bool | default `false`; mutually exclusive with `bought` |
| `created_at` | text | ISO 8601 UTC; `GET .../items` returns creation order |
| `deleted_at` | text \| null | `null` = live item; set on delete (soft delete, `research.md` R5); cleared on restore or the row is destroyed by restore-merge |

Derived field in JSON only: `comments` = number of the item's comments (computed by join,
so it survives soft delete and restore).

Merge key (US-06/US-14/US-17/US-18): same list, same author, live (`deleted_at IS NULL`),
not bought, not unavailable, equal name (case-insensitive, trimmed), equal unit. Merging
adds quantity (cap 99), keeps note and category, ORs `urgent`, returns `200`; anything
else creates a new item (`201`).

### Comment

| Field | Type | Rules |
|---|---|---|
| `id` | int | auto |
| `item_id` | int → Item | writing to a deleted item is `404` |
| `text` | text | trimmed, 1–300 characters, otherwise `422` |
| `author_id` | int → User | anyone in the list may write (archived: `409`) |
| `created_at` | text | ISO 8601 UTC; `GET .../comments` returns oldest first (id order) |

Exposed JSON: `{id, text, author_id, author_name, created_at}`.

### Trip

| Field | Type | Rules |
|---|---|---|
| `id` | int | auto; "newest first" is id DESC |
| `list_id` | text → List | |
| `finished_at` | text | ISO 8601 UTC; UI shows the `YYYY-MM-DD` prefix |
| `total` | int | Σ price × quantity over its items at finish time (null price counts 0) |

A trip is created only from bought items of the list (shopper or helper); with no bought
items the request is `409` and nothing changes. Those items are removed from the list and
every remaining item gets `unavailable = false` (US-15).

### TripItem

Snapshot of a bought item at finish time (US-05, US-08, US-14, US-16); never changes with
the live item.

| Field | Type | Rules |
|---|---|---|
| `id` | int | auto; keeps list order |
| `trip_id` | int → Trip | |
| `name` | text | snapshot |
| `quantity` | int | snapshot |
| `unit` | text | snapshot; re-add uses it |
| `note` | text \| null | snapshot |
| `category` | text | snapshot; re-add uses it |
| `price` | int \| null | snapshot; re-add uses it |
| `author_name` | text | snapshot of the original author's name |
| `comments_json` | text | JSON array `[{text, author_name}]`, oldest first, snapshot at finish time (`research.md` R10) |

Exposed trip item JSON: `{name, quantity, unit, note, category, price, author_name,
comments}`.

### Template

Private per user (US-18).

| Field | Type | Rules |
|---|---|---|
| `id` | int | auto; another user's template id is `404` |
| `user_id` | int → User | owner |
| `name` | text | trimmed, 1–60 characters, otherwise `422` |
| `created_at` | text | ISO 8601 UTC; `GET /api/templates` returns creation order |

### TemplateItem

Snapshot of a to-buy item (not bought, not unavailable) at save time, in list order.

| Field | Type |
|---|---|
| `id` | int |
| `template_id` | int → Template |
| `name`, `quantity`, `unit`, `note`, `category`, `price` | same types as Item |

Using a template adds its items as items of the current user with the merge rule; they are
never urgent on their own (but make a merge target urgent). Saving works on archived lists;
using does not (`409`).

### ActivityEntry

One recorded action per list (US-20); rows are kept, reads return the newest 50.

| Field | Type | Rules |
|---|---|---|
| `id` | int | auto; newest first is id DESC |
| `list_id` | text → List | |
| `user_id` | int → User | exposed as `user_name` — the person who did it |
| `action` | text | one of the 17 codes below |
| `subject` | text \| null | per the table below |
| `at` | text | ISO 8601 UTC |

| Action | Subject | Logged when |
|---|---|---|
| `item_added` | name of the item | item created **or merged** (add, re-add, template use merges log nothing extra) |
| `item_deleted` | name of the item | author deletes |
| `item_restored` | name of the item | author restores, also merged-away restores |
| `item_bought` | name of the item | flag flips `false → true` only |
| `item_unbought` | name of the item | flag flips `true → false` only |
| `item_unavailable` | name of the item | flag flips `false → true` only |
| `item_available` | name of the item | flag flips `true → false` only |
| `trip_finished` | trip item names joined with `, ` | trip created |
| `trip_readded` | trip item names joined with `, ` | trip re-added |
| `template_used` | name of the template | template used (no `item_added` entries) |
| `member_joined` | `null` | a joining actually inserted a membership (joining twice: only once) |
| `member_left` | `null` | member/helper leaves |
| `member_removed` | name of the removed person | shopper removes a member |
| `shopper_changed` | name of the new shopper | handover |
| `list_renamed` | new title | rename |
| `list_archived` | `null` | archived set `true` |
| `list_restored` | `null` | archived set `false` |

Not logged: item/list PATCH, role changes, budget changes, comments, template save, and
every refused (`401`/`403`/`404`/`409`/`422`) or no-op request (`research.md` R9).

## Relationships

```text
User 1 ── N List            (owner_id; the shopper)
User N ── N List via Membership (role + joined_seq)
List  1 ── N Item           (author via User; soft-delete via deleted_at)
Item  1 ── N Comment
List  1 ── N Trip 1 ── N TripItem   (snapshots, incl. comments_json)
User  1 ── N Template 1 ── N TemplateItem   (snapshots)
List  1 ── N ActivityEntry (actor via User)
```

A user removed from or leaving a list keeps their items in it (items reference the user;
`author_name` is joined live, and trip items store the name as snapshot).

## State transitions

### Item display state

```text
            bought=true (shopper/helper)        bought=false
 to-buy ───────────────────────────► bought ───────────────────────────► to-buy
    │                                                                      ▲
    │ unavailable=true (shopper/helper)                                   │ restore (author)
    ▼                                                                    │
 unavailable ────────────── unavailable=false (shopper/helper) ──────────┘
    │
    │ delete (author)                      bought/unavailable are mutually exclusive:
    ▼                                      setting one flag clears the other
 deleted (deleted_at set) ── restore ──► to-buy (bought=false, unavailable=false)
        │                                or merged into an existing to-buy item of the
        │                                same author+name+unit, then destroyed (with comments)
        └─ every request except restore: 404; never listed, never merged into,
           excluded from summary and trips
```

"To buy" in the UI = live, not bought, not unavailable — displayed urgent-first, otherwise
creation order (client-side rule, `contracts/ui.md`). "Bought" = bought. "Not available" =
unavailable. "Recently deleted" = `deleted_at` set, last deleted first.

### Trip

Bought items → TripItems (snapshot) and leave the list; remaining items get
`unavailable = false`; trip `total` computed. No bought items → `409`, nothing changes.
Refused trips change nothing (US-15).

### List archive state

```text
 active ── PATCH archived=true (shopper) ──► archived
   ▲                                            │
   └──── PATCH archived=false (shopper) ◄──────┘
```

While archived, every write returns `409` and changes nothing — item add/change/delete,
bought/unavailable, restore, finish trip, re-add trip, join, use template, write comment,
and list `title`/`budget` PATCH (`research.md` R14) — except: restore via
`archived: false` and saving a template. All reads keep working.

### Membership lifecycle

```text
 (not in list) ── join (409 if archived; no-op if already in or owner) ──► member
 member ── PUT role helper (shopper) ──► helper ── PUT role member ──► member
 member/helper ── leave ──► (not in list)          member ── removed by shopper ──► (not in list)
 member/helper ── handover by shopper ──► shopper (role), former shopper ──► member (last joined_seq)
```

Rejoining always creates a fresh `member` — a removed/left helper is a `member` again
(US-13). Item rights never depend on membership order; helpers gain the shopper's
bought/unavailable/trip rights and nothing else.

## Invariants

1. `NOT (bought AND unavailable)` on every item, maintained by the two flag endpoints.
2. `quantity` ∈ 1..99 always, including after merges (cap 99; 98 + 5 → 99).
3. Merge never crosses authors, units, `bought`, `unavailable`, or deleted state.
4. Shopper-only rights (budget, rename, archive, remove member, handover, role change)
   always belong to exactly one membership row with role `shopper`.
5. A list always has exactly one shopper; the shopper cannot leave (`409`) and cannot be
   removed (`409`, `research.md` R13).
6. Trip and template items are immutable snapshots; live-item changes never alter them.
7. Activity entries exist only for successful, non-no-op changes from the table above.
8. All data persists across restarts (SC-003): no in-memory-only state anywhere.