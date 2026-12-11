# US-02b Items in a list: UI

As a family member, I want to add what I need to the shared list, with quantity and a note, so that the shopper knows what to buy and for whom. The API is already built (US-02a); this story builds the UI on top of it and does not change the API.

Depends on: US-01, US-02a.

## API in place

- `GET /api/lists/{id}/items` returns all items of the list in creation order.
- `POST /api/lists/{id}/items` with `{"name": string, "quantity": int, "note": string}` adds an item by the current user and returns `201` and the item; `quantity` and `note` are optional.
- Item: `{"id", "name", "quantity", "note", "author_id", "author_name", "created_at"}`.

## UI

- An open list shows a text field "Item name", a number field "Quantity" (default 1), a text field "Note" and a button "Add".
- A list named "To buy" has one list item per item, showing the name, the author's name and the note, if any. The name is shown as `Milk (3)` when the quantity is greater than 1, and as `Milk` when it is 1.
- After "Add" the new item appears, "Item name" and "Note" are cleared and "Quantity" goes back to 1.

## Acceptance criteria

- **US-02.6** Opening a list shows `Milk (3)` with its note and author name; an item with quantity 1 is shown without `(1)`.
- **US-02.7** Adding an item in the form shows it with the user's name, without a page reload, and resets the fields.
