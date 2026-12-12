# US-03a Edit and delete your own items: API

As a family member, I want to change the quantity of my requests or remove them, without anyone else being able to touch them. This story builds the API only; the UI comes in US-03b.

Depends on: US-02.

## API

- `PATCH /api/items/{id}` with any of `"name"`, `"quantity"`, `"note"` returns `200` and the updated item. Fields not in the body stay unchanged. `"note": null` clears the note. Validation is the same as in US-02.
- `DELETE /api/items/{id}` returns `204`.
- Only the author of the item may change or delete it. Anyone else, the shopper included, gets `403`.
- An unknown item id returns `404`.

## Acceptance criteria

- **US-03.1** The author changes the quantity to 5: `200`, the name is unchanged; a new name is trimmed; an empty name or quantity 0 returns `422`.
- **US-03.2** The author deletes an item: `204`, and it is gone from the list.
- **US-03.3** The shopper or another member gets `403` when changing or deleting someone else's item, and the item stays as it was.
- **US-03.4** `PATCH` and `DELETE` with an unknown id return `404`.
