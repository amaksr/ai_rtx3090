# US-02a Items in a list: API

As a family member, I want to add what I need to the shared list, with quantity and a note, so that the shopper knows what to buy and for whom. This story builds the API only; the UI comes in US-02b.

Depends on: US-01.

## API

- `GET /api/lists/{id}/items` returns `200` and all items of the list, from every author, in creation order.
- `POST /api/lists/{id}/items` with `{"name": string, "quantity": int, "note": string}` adds an item by the current user and returns `201` and the item. `quantity` and `note` are optional.
- Item: `{"id": int, "name": string, "quantity": int, "note": string | null, "author_id": int, "author_name": string, "created_at": string}`.
- `name` is trimmed and must be 1 to 100 characters. `quantity` is an integer from 1 to 99, default 1. `note` is up to 200 characters, default `null`.
- Only the shopper and members of the list may read and add items.

## Acceptance criteria

- **US-02.1** A member adds an item: `201`, quantity 1, note `null`, the member as author; an item added with quantity 3 and a note returns them.
- **US-02.2** The name is trimmed; a missing, empty or too long name, quantity 0, 100, 1.5 or "abc", or a note longer than 200 characters, returns `422`.
- **US-02.3** `GET /api/lists/{id}/items` returns the items of the shopper and of members in creation order, with author names.
- **US-02.4** A user who has not joined the list gets `403` when reading or adding items; items of another list are not shown; an unknown list returns `404`.
- **US-02.5** Items survive a server restart.
