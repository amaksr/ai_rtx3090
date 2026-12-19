# UI Contract: US-92 Family shopping list (US-01..US-20)

Normative UI rules for `static/index.html` + `static/app.js` (+ `style.css`). Every label,
button text and list name below is written **exactly** as in `stories/US-92.md`; tests find
elements by accessible name and role (CONTRACT.md UI section): every field has a `<label>`
or `aria-label`, every named list has an `aria-label`. API behavior behind these rules:
[`api.md`](api.md); state rules: [`../data-model.md`](../data-model.md); structure decision:
[`../research.md`](../research.md) R12.

## Global rules

- The UI is served at `GET /` and updates **without a full page reload** after any action.
- The token lives in `localStorage` under the key `shopping_token`; on load the page
  restores the session with `GET /api/me` (401 → signed-out view).
- Money formatting: cents → `value/100` with two decimals and a dot (`1.25`, `2.50`).
- Trip dates: the `YYYY-MM-DD` prefix of `finished_at` (UTC).
- Item counts: `1 item` / `N items`; comment counts: `1 comment` / `N comments`.

## Views

### Signed-out view (no token)

- Text field **Your name**, button **Start**. "Start" registers via `POST /api/users` and
  saves the token.

### Signed-in home view

- The user's name is shown.
- Text field **List title** + button **Create list**; text field **List ID** + button
  **Join list**.
- List **My lists** — non-archived lists of the user, creation order; one list item per
  list: its title and a button **Open**.
- List **Archived lists** — archived lists, same per-list item shape (title + **Open**).

### Open list view (after "Open")

Top: the list's **title as a heading** and its **ID as text** (copyable). If archived, the
text **This list is archived.** is shown.

Then, in this order:

1. **Add form** (hidden when archived): text field **Item name**, number field
   **Quantity** (default 1), text field **Note**, select **Category** (the six categories
   in order Produce, Dairy, Bakery, Meat, Household, Other; **Other** selected by default),
   select **Unit** (pcs, kg, l, pack in this order; **pcs** default), number field **Price**
   (currency units, two decimals; empty = no price), button **Add**. After "Add": item
   appears (or its line updates), Item name/Note/Price cleared, Quantity → 1, Category →
   Other, Unit → pcs.
2. **Budget controls** (shopper only): number field **Budget** (currency units; empty
   clears) + button **Save budget**. The text **Over budget** is shown when the summary has
   `over_budget: true`. The text `Total: 2.50` (sum of `to_buy` + `bought`, two decimals,
   dot) is always shown.
3. Select **Show category** above "To buy": option **All categories** first, then the six
   categories. Filtering hides items of other categories in "To buy" only; "Bought" always
   shows all bought items. Urgent-first ordering is kept under a filter.
4. Button **Finish shopping** (shopper and helpers only; hidden when archived): disabled
   while "Bought" is empty, enabled afterwards.
5. List **To buy**: live items that are not bought and not unavailable, **urgent items
   first**, then creation order within each group; filtered by **Show category**.
6. List **Bought**: bought items (all authors), unfiltered.
7. List **Not available**: unavailable items, everyone in the list sees it.
8. List **Members**: one list item per person in `members` order; the shopper is shown as
   `Anna (shopper)`, a helper as `Bob (helper)`, a plain member with no suffix.
9. List **History**: one list item per trip, newest first, showing the `YYYY-MM-DD` date
   and `1 item`/`N items`, and a button **Add all again** (hidden when archived).
10. List **Often bought**: one list item per FrequentEntry in API order, as `Milk: 3 trips`
    / `Milk: 1 trip`, or with unit `Flour, kg: 2 trips` for units other than `pcs`; each
    with a button **Add to list** (hidden when archived) that adds quantity 1 in the
    entry's unit for the current user (merge rule applies).
11. List **Recently deleted**: one list item per DeletedItem, last deleted first: name with
    quantity and the author's name; the user's own items have a button **Restore** (hidden
    when archived).
12. List **Templates**: one list item per template of the current user, as
    `Weekly: 2 items` / `Weekly: 1 item`, each with a button **Use** (hidden when archived)
    and a button **Delete template**. Text field **Template name** + button
    **Save as template** (stays visible when archived — saving works there).
13. List **Comments** (opened by an item's **Comments** button; only one item's comments
    open at a time): one list item per comment, oldest first, with text and author name;
    text field **Comment** + button **Send** (hidden when archived). After "Send": comment
    appears, field clears, the item's line shows the new count.
14. List **Activity**: one list item per entry, newest first, as `Bob: added Milk` —
    person, colon, action text, subject if any.

Shopper-only controls in the open list: text field **New title** + button **Rename**;
button **Archive list** (or **Restore list** when archived) — after it the list moves
between "My lists" and "Archived lists" without a reload. Members see a button **Leave
list** (helpers too); after it the list closes and leaves "My lists". In "Members", for the
shopper: every member except the shopper has **Remove**; every member (not the shopper)
also has **Make shopper**, and **Make helper** / **Make member** depending on current role.

After **Finish shopping**: "Bought" empties, the new trip is at the top of "History", and
"To buy", "Often bought" and "Activity" refresh — all without a reload.

## Item lines

Each item in **To buy** and **Bought** shows, in its line:

- Name with quantity: `pcs` items as `Milk` (quantity 1) / `Milk (3)`; items in another
  unit **always** show quantity and unit: `Flour (1 kg)`, `Flour (2 kg)` — everywhere an
  item is shown with its quantity (also "Recently deleted" and trip-free displays).
- The author's name; the note if any; the category; the price as `@ 1.25` if set; the text
  **Urgent** if urgent; the comment count as `1 comment`/`2 comments` if any (nothing when 0).

## Button and checkbox visibility matrix

Roles: **S** = shopper, **H** = helper, **M** = member; "own" = `author_id` is the current
user. All controls are hidden when the list is archived unless the row says otherwise.

| Control | Who | Where | Notes |
|---|---|---|---|
| Checkbox (mark bought) | S, H | items in To buy and Bought | checking moves To buy → Bought, unchecking back; never on Not available items |
| Increase quantity | own items | To buy | disabled at quantity 99 (assumption; PATCH would be 422) |
| Decrease quantity | own items | To buy | **disabled when quantity is 1** |
| Delete | own items | To buy | item moves to "Recently deleted" |
| Mark as urgent / Not urgent | own items | To buy | label switches with the flag |
| Not available | any item | To buy | moves item to "Not available" |
| Back to list | any item | Not available | S/H only; the only button there |
| Comments | any item | To buy and Bought | **stays visible when archived**, but the panel then has no Comment field and no Send button |
| Restore | own items | Recently deleted | hidden when archived |
| Add all again | — | History | everyone in the list; hidden when archived |
| Add to list | — | Often bought | everyone in the list; hidden when archived |
| Use / Delete template | — | Templates | Use hidden when archived; Delete template always |
| Finish shopping | S, H | open list | disabled while Bought empty; hidden when archived |
| Budget field + Save budget | S | open list | empty field clears the budget |
| New title + Rename | S | open list | |
| Archive list / Restore list | S | open list | toggles with `archived` |
| Make shopper / Make helper / Make member / Remove | S | Members | per `members` entries |
| Leave list | M, H | open list | shopper never sees it |

Items of other people have **no** quantity/urgent/available buttons — only **Comments**
(and, in "Recently deleted", nothing unless own). Not available items have **no** checkbox
and no other buttons besides **Back to list** (S/H).

## Activity texts

`GET /api/lists/{id}/activity` entries render as `Bob: added Milk`. Action codes → texts,
in table order: `item_added` "added", `item_deleted` "deleted", `item_restored` "restored",
`item_bought` "bought", `item_unbought` "not bought", `item_unavailable` "not available",
`item_available` "available again", `trip_finished` "finished a trip", `trip_readded`
"added a trip again", `template_used` "used template", `member_joined` "joined",
`member_left` "left", `member_removed` "removed", `shopper_changed` "made shopper",
`list_renamed` "renamed the list to", `list_archived` "archived the list",
`list_restored` "restored the list".

## Refresh behavior

After **any** action the page refetches the affected resources and re-renders in place —
never `location.reload()` or form submission. Explicitly required no-reload updates: add
item, quantity change, delete, restore, bought/unavailable toggle, finish trip, re-add
trip, template save/use/delete, archive/restore, rename, join, leave, handover, role
change, comment send, and the "Often bought"/"Activity" lists after finishing a trip.