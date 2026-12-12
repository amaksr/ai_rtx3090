# US-04b The shopper marks items as bought: UI

As the shopper, I want to tick items off in the shop, so that the family sees what is already bought. The API is already built (US-04a); this story builds the UI on top of it and does not change the API.

Depends on: US-03, US-04a.

## API in place

- Items contain `"bought": bool`, `false` for new items.
- `PUT /api/items/{id}/bought` with `{"bought": bool}` sets the flag and returns `200` and the item; only the shopper of the item's list may do this.

## UI

- For the shopper, each item has a checkbox. Checking it moves the item from "To buy" to a second list named "Bought"; unchecking moves it back.
- Members see the "Bought" list too, but no checkboxes.

## Acceptance criteria

- **US-04.4** The shopper checks an item, and it moves from "To buy" to "Bought"; this survives a page reload.
- **US-04.5** The shopper unchecks an item in "Bought", and it moves back to "To buy".
- **US-04.6** A member sees no checkboxes, and sees an item the shopper bought in "Bought".
