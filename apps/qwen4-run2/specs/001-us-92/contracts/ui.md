# UI Contract: Family Shopping List

The page contract for `static/index.html` + `static/app.js` + `static/style.css`, served at `GET /`. Verbatim source: the UI contract blocks of each story in `specs/001-us-92/spec.md` / `stories/US-92.md` (source of truth). Tests find elements by accessible name and role: every field has a `<label>` (or `aria-label`), every named list has an `aria-label`. The page updates without a full reload after any action. The token lives in `localStorage` under `shopping_token`.

## Sign-in view (no token)

- Text field **"Your name"** and button **"Start"**. "Start" registers the user (`POST /api/users`), saves the token in `localStorage` and shows the signed-in view.

## Signed-in view

- The user's name is shown.
- Text field **"List title"** + button **"Create list"**.
- Text field **"List ID"** + button **"Join list"**.
- List **"My lists"** (aria-label): non-archived lists only, one `<li>` per list: its title and a button **"Open"**.
- List **"Archived lists"** (aria-label): archived lists only, same item shape with **"Open"** (US-12).

## Open list

Heading: the list title. The list ID is shown as text so the shopper can copy it.

### Add form (hidden in an archived list)

- **"Item name"** (text), **"Quantity"** (number, default `1`), **"Note"** (text), **"Category"** (select: `Produce, Dairy, Bakery, Meat, Household, Other`, default `Other`), **"Unit"** (select: `pcs, kg, l, pack`, default `pcs`), **"Price"** (number, currency units with two decimals, empty = no price).
- Button **"Add"**. After adding: **"Item name"** and **"Note"** cleared, **"Quantity"** back to `1`, **"Category"** back to `Other`, **"Unit"** back to `pcs`, **"Price"** cleared, and the new/merged item appears — no reload.
- **"Save as template"** button + text field **"Template name"** (any state, incl. archived).

### Sections (each a list element with the given aria-label; all visible to everyone in the list unless noted)

1. **"To buy"** — fixed heading "To buy" (not the list title). Urgent items first (stable within urgent and non-urgent). Filter select **"Show category"**: "All categories" first, then the six categories; filters only "To buy" ("Bought" always shows all). Archived: no add form, no checkboxes, no item buttons.
2. **"Bought"** — bought items; checkbox only for shopper/helper; no filter.
3. **"Not available"** — unavailable items (US-15).
4. **"Recently deleted"** — deleted items, last deleted first: name with quantity + author name; **"Restore"** button only on the viewer's own items (US-17).
5. **"History"** — trips, newest first: `YYYY-MM-DD` (UTC date of `finished_at`) and "1 item"/"N items"; **"Add all again"** on every trip (US-05, US-06).
6. **"Often bought"** — at most 5 entries as `Milk: 3 trips` / `Milk: 1 trip` (non-`pcs`: `Flour, kg: 2 trips`), with **"Add to list"** (adds quantity 1 with the entry's unit for the current user, merge rule) (US-11, US-14).
7. **"Templates"** — the current user's templates as `Weekly: 2 items` / `Weekly: 1 item`, each with **"Use"** and **"Delete template"**; archived lists have no "Use" buttons (US-18).
8. **"Members"** — one `<li>` per person in `members` order: name; shopper shown as `Anna (shopper)`, helper as `Bob (helper)`. Shopper-only buttons per person: **"Remove"**, **"Make shopper"**, **"Make helper"** / **"Make member"**. Plus **"Leave list"** for non-shoppers, and **"New title"** + **"Rename"** for the shopper (US-09, US-10, US-13).
9. **"Activity"** — newest first, `Bob: added Milk` = `user_name: action-text [subject]`. Action texts, in table order: "added", "deleted", "restored", "bought", "not bought", "not available", "available again", "finished a trip", "added a trip again", "used template", "joined", "left", "removed", "made shopper", "renamed the list to", "archived the list", "restored the list" (US-20).
10. **"Comments"** — opened by an item's **"Comments"** button; only one item's panel open at a time: list of comments oldest first (text + author name), text field **"Comment"** + button **"Send"** (hidden in an archived list; reading stays) (US-16).

### Item line contents

- Name with quantity: `Milk`, `Milk (3)` for `pcs`; any other unit always shows quantity and unit: `Flour (1 kg)`, `Flour (2 kg)`.
- Author's name; the note if any; the category; the price as `@ 1.25` if any; "Urgent" if urgent; comment count as `1 comment`/`2 comments` if any.
- **"Increase quantity"** / **"Decrease quantity"** (disabled at 1) / **"Delete"** on the viewer's own "To buy" items only; **"Mark as urgent"** / **"Not urgent"** on the viewer's own "To buy" items only; checkbox on every item for shopper/helper in "To buy"/"Bought"; **"Not available"** on "To buy" items and **"Back to list"** on "Not available" items for shopper/helper only; **"Comments"** for everyone.

### List-level controls and texts

- Shopper/helper: **"Finish shopping"** — disabled while "Bought" is empty; members do not see it.
- Shopper: number field **"Budget"** + **"Save budget"** (empty field clears); members/helpers do not see them.
- Text **`Total: 2.50`** — `to_buy + bought`, always two decimals with a dot; text **"Over budget"** when the summary says so.
- Shopper: **"Archive list"** / **"Restore list"** — the list moves between "My lists" and "Archived lists" without reload.
- Archived list: text **"This list is archived."**; no "Item name" field, no checkboxes, no item buttons, no "History"/"Often bought" write buttons ("Add all again", "Add to list" absent), no "Finish shopping", no budget controls, no "Use", no "Restore", no comment field/send — reads stay.

## Behavior rules

- After ANY action (add/merge/increase/decrease/delete/restore, bought, unavailable, urgent, finish, re-add, template save/use/delete, rename, archive/restore, role change, handover, member remove, leave, comment, join, create list): refresh the affected lists from the API and re-render — never `location.reload()`.
- Role gating follows exactly FR-038 in the spec: checkboxes/"Not available"/"Back to list"/"Finish shopping"/budget for shopper+helper; own-item buttons for the author; administration buttons for the shopper; "Leave list"/"Comments" for everyone in the list.
- Money display: cents → `value/100` with exactly two decimals and a dot (`1.25` ↔ 125); entry likewise.
- After "Leave list": the open list closes and leaves "My lists". After handover: the page shows the list as the new role sees it (no reload of the page needed — re-render with the fresh `members`/list data).