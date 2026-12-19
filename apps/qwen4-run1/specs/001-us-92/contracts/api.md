# API Contract: Family Shopping List (US-01..US-20)

Branch `001-us-92`. All endpoints are under `/api` and exchange JSON (FR-001). Every path, status code, field name and bound below is copied from `stories/US-92.md` and `stories/CONTRACT.md`. Field types and validation rules per entity are in [`../data-model.md`](../data-model.md); the UI contract is [`ui.md`](./ui.md).

## General rules

- **Auth**: every request except `POST /api/users` carries `Authorization: Bearer <token>`. A missing or unknown token returns `401` (FR-002).
- **Errors**: resource does not exist → `404`; exists but the user is neither the shopper nor a member of its list → `403`; invalid input → `422`; write to an archived list or other state conflict → `409` (FR-003, FR-073). Precedence: 401 → 404 → 403 → 409 (research R11).
- **Templates**: unknown template and another user's template both return `404` (privacy, FR-119).
- **Timestamps**: ISO 8601 strings in UTC (FR-004).
- **Extra fields**: objects may contain fields not listed; consumers ignore them (FR-005).
- **Validation bounds** (all → `422`): user name trimmed 1–40; list title / template name trimmed 1–60; item name trimmed 1–100; quantity int 1–99 (default 1; `0`, `100`, `1.5`, `"abc"` invalid); note ≤ 200 or null; comment text trimmed 1–300; `category` one of `Produce`, `Dairy`, `Bakery`, `Meat`, `Household`, `Other`; `unit` one of `pcs`, `kg`, `l`, `pack`; price int 0–100000 or null; budget int 1–10000000 or null; `bought`/`unavailable`/`urgent` real booleans (`"maybe"`, `null` invalid); role `shopper` invalid on the role endpoint.

## Objects

```jsonc
// user (registration adds "token")
{ "id": 1, "name": "Anna" }                          // token: string, random, ≥ 16 chars

// list
{ "id": "Xk3f9abQzR2e", "title": "Week", "owner_id": 1, "owner_name": "Anna",
  "budget": null, "archived": false }

// list with members (GET /api/lists/{id}, and responses of join/patch/role/owner)
{ ..., "members": [ { "id": 1, "name": "Anna", "role": "shopper" },
                    { "id": 2, "name": "Bob",  "role": "member" } ] }
// order: shopper first, then members in joining order (FR-014, FR-078)

// item
{ "id": 10, "name": "Milk", "quantity": 3, "note": "oat",
  "category": "Dairy", "unit": "pcs", "price": 125,
  "bought": false, "unavailable": false, "urgent": false,
  "author_id": 2, "author_name": "Bob", "created_at": "2026-12-19T10:00:00+00:00",
  "comments": 2 }

// deleted item (GET /api/lists/{id}/deleted): item fields plus
{ ..., "deleted_at": "2026-12-19T11:00:00+00:00" }

// comment
{ "id": 3, "text": "which one?", "author_id": 1, "author_name": "Anna",
  "created_at": "2026-12-19T10:05:00+00:00" }

// trip
{ "id": 4, "finished_at": "2026-12-19T12:00:00+00:00", "total": 450,
  "items": [ { "name": "Milk", "quantity": 2, "note": null, "category": "Dairy",
               "unit": "l", "price": 125, "author_name": "Bob",
               "comments": [ { "text": "oat", "author_name": "Bob" } ] } ] }

// template
{ "id": 5, "name": "Weekly",
  "items": [ { "name": "Milk", "quantity": 2, "unit": "l", "note": null,
               "category": "Dairy", "price": 125 } ] }

// summary
{ "to_buy": 250, "bought": 200, "unpriced": 1, "urgent": 0,
  "budget": null, "over_budget": false }

// often bought entry
{ "name": "Milk", "unit": "l", "trips": 3, "quantity": 7 }

// activity entry
{ "id": 99, "at": "2026-12-19T12:00:00+00:00", "user_name": "Bob",
  "action": "item_added", "subject": "Milk" }
```

## Users

### POST /api/users — register (no token needed)

Request `{"name": string}` (trimmed, 1–40). → `201` `{"id": int, "name": string, "token": string}`. Missing/empty/too long name → `422` (US-01.1).

### GET /api/me

Bearer token. → `200` `{"id": int, "name": string}`. No/wrong token → `401` (US-01.2).

## Lists

### POST /api/lists

Bearer. Request `{"title": string}` (trimmed, 1–60). → `201` list; the current user is the owner/shopper; `id` is a random URL-safe string ≥ 8 chars, different per list (US-01.3). Empty/too long title → `422`.

### GET /api/lists

Bearer. → `200` array of lists the user owns or has joined (archived included, FR-074), in creation order (FR-012, US-01.4).

### GET /api/lists/{id}

Bearer. → `200` list **with `members`** (FR-014). Unknown id → `404`; not joined → `403` (US-01.5).

### POST /api/lists/{id}/join

Bearer. → `200` list; the current user becomes a `member`. Joining twice, or joining one's own list → `200`, nothing changes, no activity entry (FR-013, US-01.5, edge cases). Unknown id → `404`. Archived list → `409` (FR-073, US-12.2).

### PATCH /api/lists/{id}

Bearer, shopper only (member/helper → `403`; FR-051, FR-058, FR-072). Body may contain any of:

- `"title": string` — trim, 1–60 (empty → `422`, US-09.1)
- `"budget": int | null` — 1–10000000 (`0`/over → `422`); `null` clears (US-08.3)
- `"archived": bool` — `"yes"` → `422` (US-12.1); `true` archives, `false` restores

→ `200` list. Unknown list → `404`. Works while the list is archived (restore path). Adds activity `list_renamed`, `list_archived`, `list_restored` when the value actually changes; no-op and refused requests add nothing (FR-131).

### DELETE /api/lists/{id}/members/{user_id}

Bearer, shopper only (member → `403`). Removes a member → `204`; the removed user loses access (`403` on the list and its items), the list leaves their `GET /api/lists`, their items stay in the list with their name (FR-059/061, US-09.2). User not a member → `404` (US-09.3). Shopper as target → `409` (assumption R14.1). Activity: `member_removed`, subject = removed person's name.

### POST /api/lists/{id}/leave

Bearer. A member leaves → `204`; no longer in `members` (US-09.3). The shopper → `409` (FR-060). Non-member → `403` (R14.2). Activity: `member_left`, subject `null`.

### PUT /api/lists/{id}/owner — hand over

Bearer, shopper only (member → `403`). Request `{"user_id": int}`. → `200` list; target becomes `shopper`, former shopper becomes `member` and comes last in `members` (FR-065, US-10.1). `user_id` not a member → `422`; unknown list → `404` (US-10.3). Items keep authors and `bought` flags (FR-066, US-10.2). Activity: `shopper_changed`, subject = new shopper's name.

### PUT /api/lists/{id}/members/{user_id}/role

Bearer, shopper only (others → `403`). Request `{"role": "helper" | "member"}`. → `200` list with `members` (FR-079, US-13.1). Role `shopper` or anything else → `422`; user not in the list or is the shopper → `404`; unknown list → `404`.

## Items

### GET /api/lists/{id}/items

Bearer, member required. → `200` array of all **active** items of the list, every author, creation order, with author names (FR-018, US-02.3). Unknown list → `404`; not joined → `403` (US-02.4). Deleted items excluded (FR-107).

### POST /api/lists/{id}/items

Bearer, member required. Request: `{"name": string, "quantity"?: int, "note"?: string}` plus (later stories) `"category"?: string, "unit"?: string, "price"?: int|null, "urgent"?: bool` (FR-019, FR-045, FR-050, FR-085, FR-122). `quantity` default 1, `note` default null, `category` default `Other`, `unit` default `pcs`, `price` default null, flags default false.

- **No merge target**: → `201` new item (FR-019).
- **Merge target** (same author, same list, active, not bought, not unavailable, same unit, name equal case-insensitive after trimming): → `200` existing item with `quantity = min(existing + requested, 99)`; note/category/price unchanged; `urgent = a OR b` (FR-039/040, US-06.1/06.2, FR-045, FR-086, FR-123).

Errors: invalid input → `422` (US-02.2); unknown list → `404`; not joined → `403`; archived list → `409` (FR-073). Activity: one `item_added`, subject = item name (also when merged).

### PATCH /api/items/{id}

Bearer, **author only** (shopper or anyone else → `403`, FR-028, US-03.3). Body: any of `name`, `quantity`, `note`, `category`, `unit`, `price`, `urgent`; fields not present stay unchanged; `"note": null` / `"price": null` clear (FR-026, FR-050). Validation as on add (US-03.1). → `200` updated item. Unknown or deleted item → `404` (US-03.4, US-17.2). Archived list → `409` (FR-073, US-12.2). No activity entry for PATCH itself (not in the FR-129 table).

### DELETE /api/items/{id}

Bearer, **author only** (others → `403`, FR-028). Soft delete → `204` (FR-027, FR-107); the item moves to "Recently deleted", is excluded from items/summary/trips/merging, and every request to it except restore returns `404` (US-17.2). Unknown item → `404`; archived list → `409`. Activity: `item_deleted`, subject = item name.

### PUT /api/items/{id}/bought

Bearer, shopper or helper (member → `403`, FR-031, FR-080). Request `{"bought": bool}` (`"maybe"` → `422`, US-04.3). → `200` item, flag set, also visible in the list (US-04.2). Setting `true` clears `unavailable` (FR-093, US-15.2). Repeating the current value → `200`, unchanged, no activity (FR-131, R14.6). Unknown/deleted item → `404`; archived list → `409` (FR-073). Activity: `item_bought` / `item_unbought`, subject = item name; an unavailable item marked bought logs only `item_bought` (FR-130).

### PUT /api/items/{id}/unavailable

Bearer, shopper or helper (member → `403`, FR-092). Request `{"unavailable": bool}` (`"maybe"` → `422`, US-15.1). → `200` item. Setting `true` clears `bought` (FR-093, US-15.2). Unknown item → `404`; archived list → `409`. Activity: `item_unavailable` / `item_available`, subject = item name; only its own entry per request (FR-130).

### GET /api/lists/{id}/deleted

Bearer, member required. → `200` array of deleted items (item fields + `deleted_at`), last deleted first (FR-108, US-17.1). Not joined → `403`; readable in an archived list (edge cases).

### POST /api/items/{id}/restore

Bearer, **author only** (others → `403`, US-17.5). → `200` item: restored with everything it had, comments included, `bought` and `unavailable` `false`, same `id` (FR-109, US-17.3) — or, if the author has a to-buy item with the same name and unit, merged into it per the merge rule and the response is that surviving item; the deleted item and its comments are gone for good (FR-110, US-17.4; `urgent = a OR b`). Unknown or not-deleted id → `404` (FR-111); archived list → `409`. Activity: `item_restored`, subject = item name (also when merged).

## Comments

### GET /api/items/{id}/comments

Bearer, member of the item's list required (outsider → `403`, US-16.3). → `200` array of comments, oldest first (FR-100). Unknown or deleted item → `404` (R14.4). Reading works in an archived list (FR-101).

### POST /api/items/{id}/comments

Bearer, member of the item's list required (outsider → `403`). Request `{"text": string}` (trimmed, 1–300; empty/too long → `422`, US-16.1). → `201` comment. Any member may comment on anyone's item (US-16.1). Deleted item → `404` (US-17.2); archived list → `409`, reading still works (FR-101, US-16.3). No activity entry (not in the FR-129 table).

## Trips

### POST /api/lists/{id}/trips — finish a trip

Bearer, shopper or helper (member → `403`, FR-033, FR-080, US-05.3). Every **bought** item of the list is snapshotted into a new trip (with its comments, `total` = Σ price×quantity) and hard-deleted from the list; unbought items stay and get `unavailable = false` (FR-096). → `201` trip (US-05.1). No bought items → `409`, no trip, nothing changes — unavailable flags stay (US-05.2, edge cases). Archived list → `409` (FR-073). Activity: one `trip_finished`, subject = item names joined `", "`.

### GET /api/lists/{id}/trips

Bearer, member required (outsider → `403`, US-05.3). → `200` array of trips, newest first (FR-034, US-05.4).

### POST /api/trips/{id}/readd — add a past trip again

Bearer, member of the trip's list required (shopper/helper/member; outsider → `403`, FR-041, R14.8). Adds every trip item to the list as an item of the current user, with the trip item's `quantity`, `note`, `category`, `unit`, `price` and the merge rule; trip items are never urgent on insert (FR-041, FR-046, FR-087, US-06.4, US-19.3). → `200` array of **all items of the list**, as `GET /api/lists/{id}/items` does. Unknown trip → `404`; archived list → `409` ("Add all again", FR-073). Activity: one `trip_readded`, subject = item names joined `", "`.

## Summary and often bought

### GET /api/lists/{id}/summary

Bearer, member required. → `200` (FR-052, FR-094, FR-124):

- `to_buy`: Σ price×quantity of items not bought, not unavailable (unpriced count 0)
- `bought`: Σ price×quantity of bought items
- `unpriced`: count of active, not-unavailable items without a price
- `urgent`: count of items urgent, not bought, not unavailable
- `budget`: the stored budget or null
- `over_budget`: `true` when budget is set and `to_buy + bought > budget`

Matches US-08.2, US-15.3, US-19.3 exactly.

### GET /api/lists/{id}/frequent

Bearer, member required (outsider → `403`, US-11.3). → `200` array of at most 5 entries `{name, unit, trips, quantity}` built from all trips of the list (FR-069, FR-088): grouped by name (case-insensitive) **and unit**; `name` spelled as in the newest trip containing the group; `trips` = number of trips with the group; `quantity` = total quantity in them; sorted by `trips` most first, then `quantity` most first, then name alphabetically case-insensitive, then unit alphabetically. Empty list without trips → `[]` (US-11.3).

## Templates

### POST /api/lists/{id}/templates — save

Bearer, member required (outsider → `403`, US-18.2). Request `{"name": string}` (trimmed, 1–60; empty → `422`, FR-114). Saves the items **still to be bought** (not bought, not unavailable) of the list, from all authors, in list order, as a template of the current user → `201` template. Nothing to buy → `409` (US-18.2). Works in an archived list (FR-114). No activity entry.

### GET /api/templates

Bearer. → `200` array of the current user's templates, creation order (FR-116). Private: other users' templates never appear (US-18.2).

### POST /api/lists/{id}/templates/{template_id}/use

Bearer, member of the list required (outsider → `403`, FR-119). Adds all template items to the list as items of the current user, with the template's `quantity`, `unit`, `note`, `category`, `price` and the merge rule (US-18.3/18.4). → `200` array of **all items of the list**. Unknown template or another user's template → `404` (FR-119); archived list → `409` (US-18.4). Activity: one `template_used`, subject = template name; no `item_added` entries (FR-130).

### DELETE /api/templates/{id}

Bearer, owner only — unknown template and another user's template → `404` (FR-119, US-18.4). → `204` (FR-118); the template is gone.

## Activity

### GET /api/lists/{id}/activity

Bearer, member required (outsider → `403`, US-20.5); readable in an archived list. → `200` array of the last 50 entries, newest first: `{"id", "at", "user_name", "action", "subject"}` (FR-128, US-20.6). Actions and subjects exactly per the FR-129 table:

| Done | `action` | `subject` |
|---|---|---|
| item added, also when merged | `item_added` | name of the item |
| item deleted | `item_deleted` | name of the item |
| item restored, also when merged | `item_restored` | name of the item |
| item marked as bought | `item_bought` | name of the item |
| bought item unmarked | `item_unbought` | name of the item |
| item marked as unavailable | `item_unavailable` | name of the item |
| unavailable item back to the list | `item_available` | name of the item |
| trip finished | `trip_finished` | names of its items, joined with `, ` |
| past trip added again | `trip_readded` | names of its items, joined with `, ` |
| template used | `template_used` | name of the template |
| user joined | `member_joined` | `null` |
| member left | `member_left` | `null` |
| member removed | `member_removed` | name of the removed person |
| list handed over | `shopper_changed` | name of the new shopper |
| list renamed | `list_renamed` | new title |
| list archived | `list_archived` | `null` |
| list restored | `list_restored` | `null` |

One entry per successful change-making request; refused (`403`/`409`/`422`) or no-op requests add nothing; compound requests log only their own entry (FR-130/131, US-20.2/20.5).