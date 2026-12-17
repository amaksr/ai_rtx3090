# Family shopping list

A web app for a family's shared shopping list. One person, the shopper, creates a list and shares its ID; family members join it and add what they need, with quantity and a note. The shopper ticks items off in the shop and finishes the trip; bought items leave the list and go to the history, from which a past trip can be put back on the list.

## API

- `POST /api/users` with `{"name": string}` returns `201` and `{"id": int, "name": string, "token": string}`. It needs no token. The name is trimmed and must be 1 to 40 characters. The token is random and at least 16 characters long.
- `GET /api/me` returns `200` and `{"id": int, "name": string}` of the current user.
- `POST /api/lists` with `{"title": string}` creates a list whose shopper is the current user and returns `201` and the list. The title is trimmed and must be 1 to 60 characters.
- List: `{"id": string, "title": string, "owner_id": int, "owner_name": string}`. The list id is random, URL-safe and at least 8 characters long, so that it cannot be guessed.
- `GET /api/lists` returns `200` and the lists the current user owns or has joined, in creation order.
- `POST /api/lists/{id}/join` makes the current user a member and returns `200` and the list. Joining again, or joining your own list, also returns `200` and changes nothing.
- `GET /api/lists/{id}` returns `200` and the list with `"members": [{"id": int, "name": string}]`: everyone in the list, the shopper first, then members in joining order.
- `GET /api/lists/{id}/items` returns `200` and all items of the list, from every author, in creation order.
- `POST /api/lists/{id}/items` with `{"name": string, "quantity": int, "note": string}` adds an item by the current user and returns `201` and the item. `quantity` and `note` are optional.
- Item: `{"id": int, "name": string, "quantity": int, "note": string | null, "author_id": int, "author_name": string, "created_at": string}`.
- `name` is trimmed and must be 1 to 100 characters. `quantity` is an integer from 1 to 99, default 1. `note` is up to 200 characters, default `null`.
- Only the shopper and members of the list may read and add items.
- `PATCH /api/items/{id}` with any of `"name"`, `"quantity"`, `"note"` returns `200` and the updated item. Fields not in the body stay unchanged. `"note": null` clears the note. Validation is the same as when adding an item.
- `DELETE /api/items/{id}` returns `204`.
- Only the author of the item may change or delete it. Anyone else, the shopper included, gets `403`.
- An unknown item id returns `404`.
- Items also contain `"bought": bool`, `false` for new items.
- `PUT /api/items/{id}/bought` with `{"bought": bool}` sets the flag and returns `200` and the item. Only the shopper of the item's list may do this, for any item in it; anyone else gets `403`.
- `POST /api/lists/{id}/trips` finishes a trip: every bought item of the list becomes an item of a new trip and is removed from the list; items that are not bought stay. Returns `201` and the trip. Only the shopper may do this; members get `403`.
- If no item is bought, it returns `409` and changes nothing.
- `GET /api/lists/{id}/trips` returns `200` and all trips of the list, newest first. The shopper and members may read it.
- Trip: `{"id": int, "finished_at": string, "items": [{"name": string, "quantity": int, "note": string | null, "author_name": string}]}`.
- `POST /api/lists/{id}/items` with a name equal to an item that is not bought, in the same list and by the same author (case-insensitive, after trimming), does not create a new item. It adds the requested quantity to that item (at most 99) and returns `200` and the item; its note stays unchanged.
- Items of other authors and bought items are never merged: the same name creates a new item with `201`.
- `POST /api/trips/{id}/readd` adds every item of the trip to its list as items of the current user, with the same merge rule and the trip item's quantity and note. Returns `200` and all items of the list, as `GET /api/lists/{id}/items` does. The shopper and members may do this; others get `403`. An unknown trip id returns `404`.

## UI

- Without a token the page shows a text field "Your name" and a button "Start". "Start" registers the user and saves the token.
- Signed-in users see their name, a text field "List title" with a button "Create list", a text field "List ID" with a button "Join list", and a list named "My lists" with one list item per list: its title and a button "Open".
- "Open" shows the list: its title as a heading and its ID as text, so that the shopper can copy it.
- An open list shows a text field "Item name", a number field "Quantity" (default 1), a text field "Note" and a button "Add".
- Inside an open list, the page shows the items under the fixed heading "To buy", which is not the title of the user's list. It is a list element with the accessible name "To buy", with one list item per item, showing the name, the author's name and the note, if any. The name is shown as `Milk (3)` when the quantity is greater than 1, and as `Milk` when it is 1.
- After "Add" the new item appears, "Item name" and "Note" are cleared and "Quantity" goes back to 1.
- The user's own items in "To buy" have buttons "Increase quantity", "Decrease quantity" and "Delete". "Decrease quantity" is disabled when the quantity is 1.
- Items of other people have none of these buttons.
- For the shopper, each item has a checkbox. Checking it moves the item from "To buy" to a second list named "Bought"; unchecking moves it back.
- Members see the "Bought" list too, but no checkboxes.
- The shopper sees a button "Finish shopping", disabled while "Bought" is empty. Members do not see it.
- Everyone in the list sees a list named "History" with one list item per trip, newest first. Each shows the UTC date of `finished_at` as `YYYY-MM-DD` and the number of items as "1 item" or "N items".
- After "Finish shopping", "Bought" is empty and the new trip is at the top of "History", without a page reload.
- Adding a name the user already has in "To buy" updates that line instead of adding a second one.
- Each item in "History" has a button "Add all again". It puts the trip's items into "To buy" without a page reload.

## Acceptance criteria

- **AC-01** `POST /api/users` returns `201` with `id`, trimmed `name` and `token`; a missing or empty name, or one longer than 40 characters, returns `422`.
- **AC-02** `GET /api/me` and `GET /api/lists` without a token or with a wrong token return `401`; with a valid token `GET /api/me` returns the user.
- **AC-03** `POST /api/lists` returns `201` with a string `id` of at least 8 characters, the trimmed title and the current user as owner; two lists get different ids; an empty title or one longer than 60 characters returns `422`.
- **AC-04** `GET /api/lists` returns only the lists the user owns or has joined.
- **AC-05** After Bob joins Anna's list, it is in Bob's `GET /api/lists` and its `members` are Anna and Bob, even if Bob joins twice; joining an unknown id returns `404`; a user who has not joined gets `403` from `GET /api/lists/{id}`.
- **AC-06** A new visitor enters a name, clicks "Start", creates a list and sees it in "My lists"; opening it shows the title and the list ID; after a page reload the user is still signed in and the list is still there.
- **AC-07** A signed-in user enters a list ID, clicks "Join list" and sees the list in "My lists".
- **AC-08** A member adds an item: `201`, quantity 1, note `null`, the member as author; an item added with quantity 3 and a note returns them.
- **AC-09** The name is trimmed; a missing, empty or too long name, quantity 0, 100, 1.5 or "abc", or a note longer than 200 characters, returns `422`.
- **AC-10** `GET /api/lists/{id}/items` returns the items of the shopper and of members in creation order, with author names.
- **AC-11** A user who has not joined the list gets `403` when reading or adding items; items of another list are not shown; an unknown list returns `404`.
- **AC-12** Items survive a server restart.
- **AC-13** Opening a list shows `Milk (3)` with its note and author name; an item with quantity 1 is shown without `(1)`.
- **AC-14** Adding an item in the form shows it with the user's name, without a page reload, and resets the fields.
- **AC-15** The author changes the quantity to 5: `200`, the name is unchanged; a new name is trimmed; an empty name or quantity 0 returns `422`.
- **AC-16** The author deletes an item: `204`, and it is gone from the list.
- **AC-17** The shopper or another member gets `403` when changing or deleting someone else's item, and the item stays as it was.
- **AC-18** `PATCH` and `DELETE` with an unknown id return `404`.
- **AC-19** "Increase quantity" on `Milk` shows `Milk (2)`, "Decrease quantity" brings back `Milk`; "Decrease quantity" is disabled at 1; the change survives a page reload.
- **AC-20** "Delete" removes the item from "To buy"; it is still gone after a page reload.
- **AC-21** Items of other people have no "Increase quantity", "Decrease quantity" or "Delete" buttons.
- **AC-22** A new item has `bought` `false`.
- **AC-23** The shopper marks a member's item as bought: `200` and `bought` `true`, also in the list; `{"bought": false}` reverts it.
- **AC-24** A member gets `403`; `{"bought": "maybe"}` returns `422`; an unknown item id returns `404`.
- **AC-25** The shopper checks an item, and it moves from "To buy" to "Bought"; this survives a page reload.
- **AC-26** The shopper unchecks an item in "Bought", and it moves back to "To buy".
- **AC-27** A member sees no checkboxes, and sees an item the shopper bought in "Bought".
- **AC-28** With two bought items and one not bought, the shopper finishes the trip: `201` with the two items; the list then has only the item that was not bought.
- **AC-29** With no bought items, finishing returns `409` and no trip appears.
- **AC-30** A member gets `403` when finishing but can read the trips; a user who has not joined gets `403` for both.
- **AC-31** Trips are returned newest first; trip items keep quantity, note and author name.
- **AC-32** For the shopper "Finish shopping" is disabled while nothing is bought and enabled after an item is checked; a member does not see the button.
- **AC-33** After "Finish shopping", "Bought" is empty and the first item of "History" shows the date and "2 items"; this survives a page reload.
- **AC-34** "Milk" with quantity 2, then "  milk " with quantity 3 by the same user: the second request returns `200` with the same id and quantity 5; the list has one Milk.
- **AC-35** Merging quantity 98 and 5 gives 99.
- **AC-36** If the user's Milk is bought, or Milk was added by someone else, adding Milk returns `201` and a new item.
- **AC-37** A trip with Milk ×2 and Eggs ×1 is re-added by a member who has Milk ×1 in the list: the member then has Milk ×3 and Eggs ×1; an unknown trip returns `404`; a user who has not joined gets `403`.
- **AC-38** Adding "milk" in the form while the user's "Milk" is in "To buy" leaves one line, showing `Milk (2)`.
- **AC-39** "Add all again" in "History" puts the trip's items into "To buy".
