# API Contract: US-92 Family shopping list (US-01..US-20)

Normative endpoint catalog. Every path, status code and field name is copied from
`stories/US-92.md` and `stories/CONTRACT.md`. Entity shapes and validation rules are
defined in [`../data-model.md`](../data-model.md); design decisions behind the rules are
in [`../research.md`](../research.md).

## Global conventions

- Base: all endpoints under `/api`, JSON in and out. Extra fields in request bodies are
  ignored; responses contain exactly the fields listed (plus `members` where noted).
- Auth: every request except `POST /api/users` carries `Authorization: Bearer <token>`.
  Missing or unknown token → `401`.
- Errors: unknown list/item/trip/template id → `404`; exists but caller is not the shopper
  or a member of its list → `403`; invalid input → `422`; state conflict → `409`.
  Precedence (`research.md` R16): `401` → `422` → `404` → `403` → `409` → success.
  Integer-but-unknown ids are `404`; non-integer path ids are `422`.
- Timestamps: ISO 8601 strings in UTC. Money: integer cents. Bools: JSON `true`/`false`.
- Archived lists are read-only: the write operations marked **[409 when archived]** below
  return `409` and change nothing; reads keep working.

## Object shapes

- **User**: `{id: int, name: string, token: string}` (POST /api/users) / `{id, name}` (GET /api/me).
- **List**: `{id: string, title: string, owner_id: int, owner_name: string, budget: int|null, archived: bool}`.
- **List detail** = List + `members: [{id: int, name: string, role: "shopper"|"helper"|"member"}]`
  (shopper first, then members in joining order).
- **Item**: `{id: int, name: string, quantity: int, unit: "pcs"|"kg"|"l"|"pack", note: string|null, category: "Produce"|"Dairy"|"Bakery"|"Meat"|"Household"|"Other", price: int|null, urgent: bool, bought: bool, unavailable: bool, author_id: int, author_name: string, created_at: string, comments: int}`.
- **DeletedItem**: Item fields + `deleted_at: string`.
- **Comment**: `{id: int, text: string, author_id: int, author_name: string, created_at: string}`.
- **Trip**: `{id: int, finished_at: string, total: int, items: [TripItem]}`.
- **TripItem**: `{name: string, quantity: int, unit: string, note: string|null, category: string, price: int|null, author_name: string, comments: [{text: string, author_name: string}]}`.
- **Template**: `{id: int, name: string, items: [{name: string, quantity: int, unit: string, note: string|null, category: string, price: int|null}]}`.
- **FrequentEntry**: `{name: string, unit: string, trips: int, quantity: int}`.
- **ActivityEntry**: `{id: int, at: string, user_name: string, action: string, subject: string|null}`.
- **Summary**: `{to_buy: int, bought: int, unpriced: int, budget: int|null, over_budget: bool, urgent: int}`.

## Users and authentication

### `POST /api/users` — register (no token needed)

- Body: `{"name": string}` — trimmed, 1–40 characters, else `422` (missing/empty too).
- `201` → User (`id`, trimmed `name`, random `token` ≥ 16 chars).

### `GET /api/me`

- `200` → `{id, name}` of the token holder. `401` without/with unknown token.

## Lists

### `POST /api/lists` — create (caller becomes shopper)

- Body: `{"title": string}` — trimmed, 1–60 characters, else `422`.
- `201` → List. Random URL-safe string `id` ≥ 8 chars; two lists never share an id.
  Activity: none.

### `GET /api/lists`

- `200` → `[List]` the caller owns or has joined, in creation order, **including archived
  lists** (US-12).

### `GET /api/lists/{id}`

- `200` → List detail with `members` (shopper first, then joining order, each with `role`).
- `404` unknown id; `403` caller not in the list.

### `POST /api/lists/{id}/join` **[409 when archived]**

- `200` → List; caller becomes a `member` (fresh joining order; a rejoining helper is a
  `member` again). Joining twice, or joining your own list: `200`, nothing changes.
- `404` unknown id. Activity: `member_joined` (`null` subject) only on a real join.

### `PATCH /api/lists/{id}` — shopper only (`403` for members) **[title/budget: 409 when archived]**

- Body: any of `{"title": string}` (trimmed, 1–60), `{"budget": int|null}` (1–10000000 or
  `null` to clear), `{"archived": bool}`. Invalid value → `422` (`"archived": "yes"` → `422`).
- `200` → List.
- Activity: `list_renamed` (new title) on a title change; `list_archived`/`list_restored`
  (`null`) on archive changes. Budget changes log nothing.

### `DELETE /api/lists/{id}/members/{user_id}` — remove a member; shopper only (`403` otherwise)

- `204` on success. `404` if the user is not a member of the list. The shopper cannot be
  removed this way → `409`, nothing changes (`research.md` R13).
- The removed user loses access (`403`), the list leaves their `GET /api/lists`; their
  items stay with their name. Activity: `member_removed` (removed person's name).

### `POST /api/lists/{id}/leave`

- `204` for a `member` or `helper`; the shopper gets `409` (a list cannot stay without a
  shopper). Activity: `member_left` (`null`).

### `PUT /api/lists/{id}/owner` — hand over; shopper only (`403` otherwise)

- Body: `{"user_id": int}`. `422` if the user is not a current member; `404` unknown list.
- `200` → List. New shopper has role `shopper`; the former shopper becomes `member` and
  comes **last** in `members` ("as if they had just joined"). All shopper-only rights move;
  items keep authors and `bought` flags. Activity: `shopper_changed` (new shopper's name).

### `PUT /api/lists/{id}/members/{user_id}/role` — shopper only (`403` otherwise)

- Body: `{"role": "helper"}` or `{"role": "member"}`; any other role (incl. `"shopper"`)
  → `422`. `404` if the user is not in the list or is its shopper.
- `200` → List detail with `members` showing the new role. Activity: none.

## Items

### `GET /api/lists/{id}/items`

- `200` → `[Item]` of the list, all authors, creation order, live items only
  (`deleted_at IS NULL`). `404`/`403` as usual.

### `POST /api/lists/{id}/items` — add **[409 when archived]**

- Body: `{"name": string, "quantity": int, "note": string, "category": string, "unit": string, "price": int|null, "urgent": bool}` —
  only `name` required. Rules: name trimmed 1–100; quantity int 1–99 default 1; note ≤ 200
  default `null`; category default `Other` (exact case); unit default `pcs`; price 0–100000
  or `null`, default `null`; urgent default `false`. Any violation → `422`.
- **Merge** (`research.md` R11): if the caller already has a live, not-bought, not-unavailable
  item in this list with the same name (case-insensitive, trimmed) **and** unit → quantity
  added (cap 99), note/category kept, result urgent if either was → `200` + that Item.
  Otherwise → `201` + the new Item.
- Activity: `item_added` (item's name) in both cases.

### `PATCH /api/items/{id}` — author only (`403` for everyone else, shopper included) **[409 when archived]**

- Body: any of `name`, `quantity`, `note`, `category`, `unit`, `price`, `urgent`; same rules
  as add. `"note": null` / `"price": null` clear the field. Absent fields stay unchanged.
  `404` unknown **or deleted** item. `200` → Item. Activity: none.

### `DELETE /api/items/{id}` — author only (`403` otherwise) **[409 when archived]**

- Soft delete (`deleted_at` set; item vanishes from items, summary, trips, merges).
- `204`. `404` unknown or already-deleted item. Activity: `item_deleted` (name).

### `POST /api/items/{id}/restore` — author only (`403` otherwise) **[409 when archived]**

- `404` if the id is unknown or the item is not deleted.
- No merge target: `200` → Item restored with everything it had (comments included),
  `bought` and `unavailable` `false`, same id.
- Merge target (author has a live to-buy item, same name case-insensitive and unit): the
  quantity is merged by the merge rule (cap 99, urgent-OR) and `200` → **that** Item; the
  deleted item and its comments are destroyed for good.
- Activity: `item_restored` (name).

### `GET /api/lists/{id}/deleted`

- `200` → `[DeletedItem]` of the list, last deleted first. Shopper and members may read.

### `PUT /api/items/{id}/bought` — shopper and helpers only (`403` for members) **[409 when archived]**

- Body: `{"bought": bool}` — non-bool (`"maybe"`) → `422`. `404` unknown or deleted item.
- `200` → Item. Setting `true` also clears `unavailable`; setting `false` is plain.
- Activity: `item_bought` / `item_unbought` (name) only when the flag actually changes —
  repeating the same value adds nothing.

### `PUT /api/items/{id}/unavailable` — shopper and helpers only (`403` for members) **[409 when archived]**

- Body: `{"unavailable": bool}`; same rules as `bought`. Setting `true` clears `bought`.
- Activity: `item_unavailable` / `item_available` (name) only on an actual flip.

### `POST /api/items/{id}/comments` — anyone in the list **[409 when archived]**

- Body: `{"text": string}` — trimmed, 1–300 characters, else `422`. `404` unknown or
  deleted item; `403` not in the list.
- `201` → Comment. Activity: none.

### `GET /api/items/{id}/comments` — anyone in the list (works when archived)

- `200` → `[Comment]` oldest first. `404` unknown item (a deleted item's thread is only
  reachable through its restore); `403` not in the list.

## Trips

### `POST /api/lists/{id}/trips` — finish a trip; shopper and helpers (`403` for members) **[409 when archived]**

- No bought items → `409`, nothing changes.
- Otherwise `201` → Trip: every bought item becomes a TripItem (snapshot incl. its current
  comments) and is removed from the list; all remaining items get `unavailable = false`.
  `total` = Σ price × quantity (null price = 0). Activity: `trip_finished` (item names
  joined with `, `).

### `GET /api/lists/{id}/trips`

- `200` → `[Trip]`, newest first. Shopper, helpers and members may read (also archived).

### `POST /api/trips/{id}/readd` — shopper and members **[409 when archived]**

- `404` unknown trip; `403` caller not in the trip's list.
- Adds every trip item to its list as an item **of the current user**, with the trip item's
  quantity, unit, note, category and price, through the merge rule; new items are never
  urgent on their own (but make an urgent merge target stay urgent).
- `200` → all items of the list, as `GET /api/lists/{id}/items` does.
  Activity: `trip_readded` (trip item names joined with `, `).

## Summary, often bought, activity

### `GET /api/lists/{id}/summary` — shopper and members (also archived)

- `200` → Summary. Over live items only: `to_buy` = Σ price×quantity of not-bought, not-
  unavailable items (null price = 0); `bought` = Σ price×quantity of bought items;
  `unpriced` = count of not-unavailable items with null price; `urgent` = count of
  not-bought, not-unavailable, urgent items; `over_budget` = budget set and
  `to_buy + bought > budget`.

### `GET /api/lists/{id}/frequent` — shopper and members (also archived)

- `200` → at most 5 FrequentEntry from **all** trips of the list: trip items grouped by
  name (case-insensitive) **and** unit; `name` spelled as in the newest trip containing the
  group; `trips` = number of trips containing it; `quantity` = total quantity in them.
- Sorted by `trips` desc, then `quantity` desc, then `name` asc (case-insensitive), then
  `unit` asc. Empty list when there are no trips.

### `GET /api/lists/{id}/activity` — shopper and members (also archived)

- `200` → the last 50 ActivityEntry, newest first. `403` for users who have not joined.

## Templates

### `POST /api/lists/{id}/templates` — save; shopper and members (**works when archived**)

- Body: `{"name": string}` — trimmed, 1–60 characters, else `422`.
- Saves the list's still-to-buy items (not bought, not unavailable), from all authors, in
  list order, as a snapshot template of the current user. Nothing to buy → `409`.
  `403` not in the list.
- `201` → Template. Activity: none.

### `GET /api/templates`

- `200` → `[Template]` of the current user, in creation order. Templates are private.

### `POST /api/lists/{id}/templates/{template_id}/use` **[409 when archived]**

- `404` unknown template **or a template of another user**; `403` caller not in the list.
- Adds all template items to the list as items of the current user with the merge rule;
  they are never urgent on their own. `200` → all items of the list.
  Activity: `template_used` (template name) — no `item_added` entries.

### `DELETE /api/templates/{id}`

- `204` for the owner; `404` unknown or another user's template.