# US-04a The shopper marks items as bought: API

As the shopper, I want to tick items off in the shop, so that the family sees what is already bought. This story builds the API only; the UI comes in US-04b.

Depends on: US-03.

## API

- Items also contain `"bought": bool`, `false` for new items.
- `PUT /api/items/{id}/bought` with `{"bought": bool}` sets the flag and returns `200` and the item. Only the shopper of the item's list may do this, for any item in it; anyone else gets `403`.

## Acceptance criteria

- **US-04.1** A new item has `bought` `false`.
- **US-04.2** The shopper marks a member's item as bought: `200` and `bought` `true`, also in the list; `{"bought": false}` reverts it.
- **US-04.3** A member gets `403`; `{"bought": "maybe"}` returns `422`; an unknown item id returns `404`.
