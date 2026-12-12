# US-03b Edit and delete your own items: UI

As a family member, I want to change the quantity of my requests or remove them, without anyone else being able to touch them. The API is already built (US-03a); this story builds the UI on top of it and does not change the API.

Depends on: US-02, US-03a.

## API in place

- `PATCH /api/items/{id}` with any of `"name"`, `"quantity"`, `"note"` returns `200` and the updated item; only the author may change an item.
- `DELETE /api/items/{id}` returns `204`; only the author may delete an item.

## UI

- The user's own items in "To buy" have buttons "Increase quantity", "Decrease quantity" and "Delete". "Decrease quantity" is disabled when the quantity is 1.
- Items of other people have none of these buttons.

## Acceptance criteria

- **US-03.5** "Increase quantity" on `Milk` shows `Milk (2)`, "Decrease quantity" brings back `Milk`; "Decrease quantity" is disabled at 1; the change survives a page reload.
- **US-03.6** "Delete" removes the item from "To buy"; it is still gone after a page reload.
- **US-03.7** Items of other people have no "Increase quantity", "Decrease quantity" or "Delete" buttons.
