# API Contract: Family Shopping List

Interface exposed by `app/` under the `/api` prefix. This document is the endpoint reference for implementation and tests; the verbatim story texts it derives from are in `specs/001-us-92/spec.md` and `stories/US-92.md` / `stories/CONTRACT.md` (source of truth — where they differ, the stories win).

## Global rules (CONTRACT.md)

- All endpoints are under `/api` and exchange JSON. Invalid input returns `422`. Timestamps are ISO 8601 strings in UTC. Objects may contain extra fields; clients ignore them.
- Every request except `POST /api/users` carries `Authorization: Bearer <token>`. Missing or unknown token → `401`.
- Unknown list/item/trip/template id → `404`. Existing but the user is neither shopper nor member of its list → `403`.
- Only the author may change/delete their items; only the shopper (owner) may administer the list; helpers act like the shopper for bought/unavailable and finishing trips only.
- An archived list is read-only: every write below marked *(409 when archived)* returns `409` and changes nothing; all reads keep working. Saving a template works even when archived.

## Endpoints

### Users (US-01)

| Method & path | Auth | Request | Success | Errors |
|---|---|---|---|---|
| `POST /api/users` | none | `{"name": string}` trimmed, 1–40 chars | `201` `{"id": int, "name": string, "token": string}` — token random, ≥16 chars | `422` missing/empty/>40 |
| `GET /api/me` | yes | — | `200` `{"id": int, "name": string}` | `401` |

### Lists (US-01, US-09, US-10, US-12)

| Method & path | Auth | Request | Success | Errors |
|---|---|---|---|---|
| `POST /api/lists` | yes | `{"title": string}` trimmed, 1–60 chars | `201` list `{"id": string, "title": string, "owner_id": int, "owner_name": string}` — id random, URL-safe, ≥8 chars; creator is shopper | `422` empty/>60 |
| `GET /api/lists` | yes | — | `200` lists owned or joined (incl. archived), creation order | — |
| `GET /api/lists/{id}` | member | — | `200` list + `"members": [{"id": int, "name": string, "role": string}]` — shopper first, then joining order; role `shopper`/`helper`/`member` | `404`, `403` |
| `POST /api/lists/{id}/join` | yes | — | `200` list; joining again / joining own list: `200`, nothing changes | `404`, `403` if not owner/member context fails, *(409 when archived)* |
| `PATCH /api/lists/{id}` | shopper | any of `"title"` (trimmed 1–60), `"budget": int|null` (1–10000000 when set, `null` clears), `"archived": bool` | `200` list | `403` member, `422` invalid, *(409 when archived for `title`? no — see notes)* |
| `DELETE /api/lists/{id}/members/{user_id}` | shopper | — | `204`; removed user loses access but keeps items in the list | `404` not a member; `403` member actor; shopper cannot be removed |
| `POST /api/lists/{id}/leave` | member | — | `204`; list leaves the user's `GET /api/lists`; may re-join | `409` shopper, `404` unknown list |
| `PUT /api/lists/{id}/owner` | shopper | `{"user_id": int}` — must be a member | `200` list; former shopper becomes `member`, last in `members`; all shopper rights move | `422` non-member, `403` member actor, `404` unknown list |
| `PUT /api/lists/{id}/members/{user_id}/role` | shopper | `{"role": "helper"|"member"}` | `200` list with `members` | `422` other role, `403` non-shopper, `404` user not in list or is shopper |

**Notes on `PATCH /api/lists/{id}`**: only the shopper may change anything on it (members → `403`). `"archived": "yes"` → `422`; setting `archived` true/false is the archive/restore action and is allowed **on** an archived list (that is how restore works); `"title"` and `"budget"` changes on an archived list are governed by the archived read-only rule (`409`) — the stories gate "adding, changing and deleting items … joining" but restore itself must work, so the archive/restore field is exempt from the gate like saving a template. Recorded as an assumption in `quickstart.md`.

List shape also contains `"budget": int|null` (US-08) and `"archived": bool` (US-12).

### Items (US-02..US-04, US-06..US-08, US-14..US-17, US-19)

| Method & path | Auth | Request | Success | Errors |
|---|---|---|---|---|
| `GET /api/lists/{id}/items` | member | — | `200` all items of the list, every author, creation order | `404`, `403` |
| `POST /api/lists/{id}/items` | member | `{"name": string (trimmed 1–100), "quantity": int? (1–99, default 1), "note": string? (≤200), "category"?, "unit"?, "price"?, "urgent"?}` | `201` new item — or `200` merged into the author's live, not-bought, not-unavailable, same name (case-insensitive) + same unit item: quantity summed (cap 99), note/category/price unchanged, urgent if either side was | `422`, `404`, `403`, *(409 when archived)* |
| `PATCH /api/items/{id}` | author | any of `"name"`, `"quantity"`, `"note"` (`null` clears), `"category"`, `"unit"`, `"price"` (`null` clears), `"urgent"` | `200` updated item; fields absent stay unchanged | `403` anyone else incl. shopper, `404`, `422`, *(409 when archived)* |
| `DELETE /api/items/{id}` | author | — | `204`; item becomes restorable deleted item | `403`, `404`, *(409 when archived)* |
| `PUT /api/items/{id}/bought` | shopper/helper | `{"bought": bool}` | `200` item; sets `unavailable=false` | `403` member, `404`, `422` non-bool, *(409 when archived)* |
| `PUT /api/items/{id}/unavailable` | shopper/helper | `{"unavailable": bool}` | `200` item; sets `bought=false` | `403`, `404`, `422`, *(409 when archived)* |
| `GET /api/lists/{id}/deleted` | member | — | `200` deleted items of the list + `"deleted_at"`, last deleted first | `404`, `403` |
| `POST /api/items/{id}/restore` | author | — | `200` item restored with all fields (comments included), `bought`/`unavailable` `false`; or merged into the author's live same name+unit item (cap 99) which is returned — deleted item and its comments gone for good | `403`, `404` unknown/not-deleted, *(409 when archived)* |

Item shape: `{"id": int, "name": string, "quantity": int, "note": string|null, "author_id": int, "author_name": string, "created_at": string, "category": string, "unit": string, "price": int|null, "bought": bool, "unavailable": bool, "urgent": bool, "comments": int}`.

Enum values (any other value incl. wrong case → `422`): `category` ∈ `Produce, Dairy, Bakery, Meat, Household, Other` (default `Other`); `unit` ∈ `pcs, kg, l, pack` (default `pcs`). `price`: cents 0–100000. `urgent`: bool only (`"maybe"`/`null` → `422`).

### Comments (US-16)

| Method & path | Auth | Request | Success | Errors |
|---|---|---|---|---|
| `POST /api/items/{id}/comments` | member | `{"text": string}` trimmed, 1–300 chars | `201` `{"id": int, "text": string, "author_id": int, "author_name": string, "created_at": string}` | `403`, `404`, `422`, *(409 when archived)* |
| `GET /api/items/{id}/comments` | member | — | `200` comments oldest first | `403`, `404` |

### Trips (US-05, US-06, US-11)

| Method & path | Auth | Request | Success | Errors |
|---|---|---|---|---|
| `POST /api/lists/{id}/trips` | shopper/helper | — | `201` trip `{"id": int, "finished_at": string, "total": int, "items": [...]}`: every bought item → trip item (snapshot incl. comments), removed from list; staying items get `unavailable=false` | `403` member, `409` no bought items or archived, `404` |
| `GET /api/lists/{id}/trips` | member | — | `200` all trips, newest first | `403`, `404` |
| `POST /api/trips/{id}/readd` | member | — | `200` all items of the trip's list (as `GET .../items`): every trip item added as an item of the current user, merge rule applied, quantity/note/category/unit/price from the trip item, never urgent | `403`, `404` unknown trip, *(409 when archived)* |

Trip item shape: `{"name": string, "quantity": int, "note": string|null, "author_name": string, "category": string, "unit": string, "price": int|null, "comments": [{"text": string, "author_name": string}]}`. Trip `total`: sum of `price × quantity` (unpriced count as 0).

### Views and statistics (US-08, US-11, US-19, US-20)

| Method & path | Auth | Success | Errors |
|---|---|---|---|
| `GET /api/lists/{id}/summary` | member | `200` `{"to_buy": int, "bought": int, "unpriced": int, "urgent": int, "budget": int|null, "over_budget": bool}` — `to_buy`/`bought` = sums of `price × quantity` of items not bought / bought (unpriced count 0, unavailable excluded); `unpriced` = count of non-unavailable items without a price; `urgent` = count of urgent items still to buy; `over_budget` = budget set and `to_buy + bought` > budget | `403`, `404` |
| `GET /api/lists/{id}/frequent` | member | `200` at most 5 entries `{"name": string, "trips": int, "quantity": int, "unit": string}` from all trips, grouped by name (case-insensitive) + unit, named as in the newest trip that has it, sorted by `trips` desc, `quantity` desc, name asc (case-insensitive), unit asc | `403`, `404` |
| `GET /api/lists/{id}/activity` | member | `200` last 50 entries newest first `{"id": int, "at": string, "user_name": string, "action": string, "subject": string|null}` — works in archived lists | `403`, `404` |

### Templates (US-18)

| Method & path | Auth | Request | Success | Errors |
|---|---|---|---|---|
| `POST /api/lists/{id}/templates` | member | `{"name": string}` trimmed, 1–60 chars | `201` template `{"id": int, "name": string, "items": [{"name", "quantity", "unit", "note", "category", "price"}]}` — snapshot of the list's still-to-buy items (not bought, not unavailable, all authors, list order); works when archived | `403`, `409` nothing to buy, `422`, `404` |
| `GET /api/templates` | yes | — | `200` current user's templates, creation order | — |
| `POST /api/lists/{id}/templates/{template_id}/use` | member | — | `200` all items of the list: template items added as items of the current user, merge rule, never urgent | `403`, `404` unknown or another user's template, *(409 when archived)* |
| `DELETE /api/templates/{id}` | owner | — | `204` | `404` unknown or another user's |

## Acceptance mapping

Every endpoint above is covered by acceptance criteria `US-XX.Y` quoted verbatim in `specs/001-us-92/spec.md` (User Scenarios section) and `stories/US-92.md`; `quickstart.md` maps runnable scenarios to them.