# UI Contract: Family Shopping List (US-01..US-20)

Branch `001-us-92`. The page is served at `GET /` from `static/index.html` + `static/app.js` + `static/style.css` (vanilla, no build step). Every label, button text and list name below is copied verbatim from `stories/US-92.md`. The API the page consumes is [`api.md`](./api.md); data and state rules are in [`../data-model.md`](../data-model.md).

## Global rules (CONTRACT.md, FR-006, FR-007)

- The token is kept in `localStorage` under the key `shopping_token` and survives page reloads; after a reload the user is still signed in and the data is still there (US-01.6).
- Every field has a `<label>` (or `aria-label`); every named list below is an element with that exact `aria-label`; tests find elements by accessible name and role, so buttons carry exactly the quoted texts and lists are `<ul>`/`<li>` structures.
- The page updates **without a full reload** after any action: add, edit, delete, buy, finish trip, join, leave, rename, archive, template use, comment, restore, urgent toggle (SC-004, FR-038, FR-134 and the per-story "without a page reload" criteria).
- Role-driven visibility is derived from the current user's `role` in `members` and the item's `author_id`: checkboxes and shopper-only controls for the shopper; for helpers only the checkboxes and "Finish shopping" (FR-084); member-scoped buttons only on the user's own items.
- Item display rules wherever an item is shown with its quantity (FR-024, FR-090, FR-14.6): `pcs` → `Milk` (quantity 1) / `Milk (3)`; any other unit → always `Flour (1 kg)`, `Flour (2 kg)`. A priced item shows `@ 1.25` (FR-055). An item with comments shows `1 comment` / `2 comments`, nothing when 0 (FR-105). An urgent item shows the text `Urgent` (FR-125). Money always shows two decimals and a dot.
- In an archived list the page is read-only: text `This list is archived.`, no "Item name" field, no add form, no checkboxes, no buttons on items, none in "History" or "Often bought", no "Finish shopping", no "Restore" buttons, no "Use" buttons; the "Comments" button stays but there is no "Comment" field and no "Send" button (FR-077, FR-106, FR-113, FR-121).

## Signed-out view (no token)

- Text field **Your name**, button **Start** (FR-015). "Start" registers via `POST /api/users`, saves the token and shows the signed-in view (US-01.6).

## Signed-in home

- The user's name is shown (FR-016).
- Text field **List title** with button **Create list**; text field **List ID** with button **Join list** (FR-016, US-01.7).
- List **My lists**: one list item per non-archived list the user owns or joined, in creation order: its title and a button **Open** (FR-016, FR-075).
- List **Archived lists**: same rows for archived lists (FR-075).
- "Open" shows the open-list view below (FR-017).

## Open-list view

Header: the list title as a heading and the list ID as plain text, so the shopper can copy it (FR-017). `This list is archived.` when archived (FR-077).

### Add form (hidden when archived)

- **Item name** (text), **Quantity** (number, default 1), **Note** (text), **Category** (select: `Produce`, `Dairy`, `Bakery`, `Meat`, `Household`, `Other`; `Other` selected by default), **Unit** (select: `pcs`, `kg`, `l`, `pack` in this order; `pcs` default), **Price** (number, currency units with two decimals, empty = no price), button **Add** (FR-023, FR-047, FR-054, FR-089).
- After "Add": the item appears (merged line updated when the merge rule hits — FR-042, US-06.5), "Item name" and "Note" are cleared, "Quantity" goes back to 1, "Category" back to "Other", "Unit" back to "pcs", "Price" cleared (FR-025, US-02.7, US-07.4, US-14.5).
- **Template name** (text) with button **Save as template** (FR-120).

### Money summary

- Text `Total: 2.50` — `to_buy + bought` from the summary, two decimals, dot (FR-056, US-08.5).
- Shopper only: number field **Budget** and button **Save budget**; an empty field clears the budget; when over budget the page shows the text **Over budget** (FR-057, US-08.6, US-13.6 — helpers see no "Budget" field).

### To buy

- Select **Show category** above the list: option **All categories** first, then the six categories (FR-049). Choosing a category leaves only items of that category in "To buy"; "Bought" always shows all bought items (US-07.5).
- List **To buy** (fixed heading, not the list title): one list item per item that is not bought and not unavailable, urgent items first, previous order kept within urgent and non-urgent items, also when one category is shown (FR-024, FR-126, US-19.4). Each row shows: the name with quantity/unit per the display rules, the author's name, the note if any, the category, the price if any, the comment count if any, and `Urgent` if urgent (FR-024, FR-048, FR-055, FR-105, FR-125).
- Buttons per row:
  - The user's own items: **Increase quantity**, **Decrease quantity** (disabled when the quantity is 1), **Delete**, and **Mark as urgent** / **Not urgent** (FR-029, FR-127, US-03.5/03.7, US-19.4/19.5).
  - Shopper and helpers: **Not available** (moves the item to "Not available" — US-15.5).
  - Shopper and helpers: a checkbox; checking moves the item to "Bought" (FR-032, US-04.4).
  - Everyone in the list: **Comments** (FR-103).
  - Items of other people have none of the own-item buttons (US-03.7, US-19.5).

### Bought

- List **Bought**: all bought items, every category, newest state changes visible; checkbox for shopper and helpers (checking/unchecking moves items back to "To buy" — US-04.4/04.5), **Comments** button for everyone (FR-032, FR-103, FR-048). Members see the list but no checkboxes (US-04.6).
- Shopper and helpers see button **Finish shopping**, disabled while "Bought" is empty (FR-036, US-05.5); members do not see it. After it: "Bought" is empty, the new trip is at the top of "History", "Often bought" is updated — all without a reload (FR-038, US-05.6, US-11.6, US-15.6).

### Not available

- List **Not available**: items with `unavailable = true`; everyone in the list sees it (FR-097).
- Shopper and helpers: button **Back to list** per item (moves it back to "To buy" — US-15.5); members see no button (US-15.6). Items here have no checkbox and no other buttons (FR-098).

### Recently deleted

- List **Recently deleted**: deleted items of the list, last deleted first: name with quantity and the author's name; everyone sees it (FR-112, US-17.1).
- The user's own items have button **Restore** (no reload; other people's items have no button; an archived list has no "Restore" buttons) (FR-113, US-17.6).

### Members

- List **Members**: one list item per person, in the order of `members` (shopper first, then joining order): the person's name, shown as `Anna (shopper)` for the shopper and `Bob (helper)` for a helper (FR-062, FR-067, FR-082, US-10.4, US-13.5).
- Shopper only: button **Remove** next to every member except the shopper; button **Make shopper** and **Make helper** (or **Make member** if the person is a helper) next to every member (FR-063, FR-068, FR-083, US-09.5, US-10.5, US-13.5).
- Members and helpers: button **Leave list**; after it the list closes and is gone from "My lists", also after a reload (FR-063, US-09.6).
- Shopper only: text field **New title** with button **Rename**; afterwards the heading and "My lists" show the new title (FR-064, US-09.7).
- Shopper only: button **Archive list**, or **Restore list** when archived; the list moves between "My lists" and "Archived lists" without a reload (FR-076, US-12.4/12.5).

### History

- List **History**: one list item per trip, newest first: the UTC date of `finished_at` as `YYYY-MM-DD` and the number of items as `1 item` or `N items` (FR-037, US-05.6).
- Each trip has button **Add all again** (hidden when archived): puts the trip's items into "To buy" without a reload (FR-043, US-06.6).

### Often bought

- List **Often bought**: one list item per entry, in API order: `Milk: 3 trips` / `Milk: 1 trip`; entries in another unit than `pcs` show `Flour, kg: 2 trips` (FR-070, FR-091, US-11.4, US-14.6).
- Button **Add to list** per entry (hidden when archived): adds the item with quantity 1 in the entry's unit for the current user with the merge rule, without a reload; a second click shows one merged line, e.g. `Milk (2)` (FR-071, US-11.5, US-14.6).

### Templates

- List **Templates**: one list item per template of the current user: `Weekly: 2 items` / `Weekly: 1 item` (FR-120, US-18.5).
- Per template: button **Use** (hidden when archived — FR-121) adding its items to "To buy" without a reload (US-18.6), and button **Delete template** removing it (US-18.5).

### Activity

- List **Activity**: one list item per entry, newest first: `Bob: added Milk` — the person, a colon, the action text and, if there is one, the subject (FR-132, US-20.7).
- Action texts, in the FR-129 table order: `added`, `deleted`, `restored`, `bought`, `not bought`, `not available`, `available again`, `finished a trip`, `added a trip again`, `used template`, `joined`, `left`, `removed`, `made shopper`, `renamed the list to`, `archived the list`, `restored the list` (FR-133).
- Up to date after any action on the page, without a reload (FR-134, US-20.7).

### Comments panel

- Button **Comments** on every item of "To buy" and "Bought" (everyone in the list) opens that item's comments on the same page: list **Comments** with one list item per comment, oldest first, with its text and the author's name, plus text field **Comment** and button **Send** (FR-103).
- Only one item's comments are open at a time (edge cases).
- After "Send": the comment is in the list and "Comment" is empty (FR-104, US-16.5).
- In an archived list the panel shows the comments but has no "Comment" field and no "Send" button (FR-106).

## Error handling

Failed requests (401/403/404/409/422) change nothing on the server; the page shows the failure visibly (e.g. a status line) and keeps the user's input where it can, and never performs a full reload because of an error.