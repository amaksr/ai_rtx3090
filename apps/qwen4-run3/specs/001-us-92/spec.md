# Feature Specification: US-92 Family shopping list (US-01..US-20)

**Feature Branch**: `001-us-92` (Spec Kit feature directory; no git branch created by this stage)

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "US-92 Family shopping list: US-01..US-20 — one story bundling all twenty parts: users and shared lists, items in a list, edit/delete own items, marking items bought, finishing a shopping trip, merging duplicates and re-adding from history, categories, prices and budget, members and list title, handing over the shopper role, often bought items, archiving a list, helpers, units, not-available items, comments on items, restoring deleted items, templates, urgent items, and activity." Source files: `stories/US-92.md` and `stories/CONTRACT.md`.

Per the project constitution, the stories are the source of truth: every API path, HTTP status code, JSON field name and UI label below is taken from `stories/US-92.md` and `stories/CONTRACT.md` exactly as written.

## Shared contract (applies to every story)

- There are no passwords. A user registers with a name and gets a secret token.
- Every request except `POST /api/users` carries the header `Authorization: Bearer <token>`. A missing or unknown token returns `401`.
- The user who creates a list is its **shopper**. Other users join a list by its ID and become its **members**.
- If a list, item or trip does not exist, the response is `404`. If it exists but the user is neither the shopper nor a member of its list, the response is `403`.
- Members and the shopper may change and delete only the items they added themselves.
- All endpoints are under `/api` and exchange JSON. Invalid input returns `422`. Timestamps are ISO 8601 strings in UTC. Objects may contain fields not listed; extra fields are ignored.
- The UI is served at `GET /`. It keeps the token in `localStorage` under the key `shopping_token`. Labels, button texts and list names are exactly as written in the stories. The page updates without a full reload after any action.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Users and shared lists (Priority: P1)

As a shopper, I want to create a shopping list and share its ID with my family, so that only they can add requests to it.

**Why this priority**: Without users and a shared list there is nothing else to build on; this is the foundation of the whole feature.

**Independent Test**: Register two users, create a list, join it with the second user, and verify both see it and its members. Deliverable on its own: a shared, ID-addressed list.

**Contract**:

- `POST /api/users` with `{"name": string}` → `201` and `{"id": int, "name": string, "token": string}`. Needs no token. Name is trimmed, 1–40 characters. Token is random, at least 16 characters.
- `GET /api/me` → `200` and `{"id": int, "name": string}` of the current user.
- `POST /api/lists` with `{"title": string}` → `201` and the list; the shopper is the current user. Title is trimmed, 1–60 characters.
- List: `{"id": string, "title": string, "owner_id": int, "owner_name": string}`. The list id is random, URL-safe, at least 8 characters.
- `GET /api/lists` → `200` and the lists the current user owns or has joined, in creation order.
- `POST /api/lists/{id}/join` → `200` and the list; joining again or joining your own list also returns `200` and changes nothing.
- `GET /api/lists/{id}` → `200` and the list with `"members": [{"id": int, "name": "name"}]`: the shopper first, then members in joining order.

**UI**:

- Without a token: text field "Your name" and button "Start"; "Start" registers the user and saves the token.
- Signed in: the user's name, text field "List title" with button "Create list", text field "List ID" with button "Join list", and a list named "My lists" with one list item per list: its title and a button "Open".
- "Open" shows the list: its title as a heading and its ID as text, so the shopper can copy it.

**Acceptance Scenarios**:

1. **Given** a new visitor, **When** they register, **Then** `POST /api/users` returns `201` with `id`, trimmed `name` and `token`; a missing or empty name or one longer than 40 characters returns `422` (US-01.1).
2. **Given** no or a wrong token, **When** `GET /api/me` or `GET /api/lists` is called, **Then** the response is `401`; with a valid token `GET /api/me` returns the user (US-01.2).
3. **Given** a signed-in user, **When** they create a list, **Then** the response is `201` with a string `id` of at least 8 characters, the trimmed title and the current user as owner; two lists get different ids; an empty title or one longer than 60 characters returns `422` (US-01.3).
4. **Given** two users and lists they own or joined, **When** either calls `GET /api/lists`, **Then** only their own or joined lists are returned (US-01.4).
5. **Given** Anna's list, **When** Bob joins it, **Then** it is in Bob's `GET /api/lists` and its `members` are Anna and Bob, even if Bob joins twice; joining an unknown id returns `404`; a user who has not joined gets `403` from `GET /api/lists/{id}` (US-01.5).
6. **Given** a new visitor, **When** they enter a name, click "Start", create a list and open it, **Then** they see it in "My lists" and its title and list ID; after a page reload they are still signed in and the list is still there (US-01.6).
7. **Given** a signed-in user with a list ID, **When** they enter the ID and click "Join list", **Then** the list appears in "My lists" (US-01.7).

---

### User Story 2 - Items in a list (Priority: P1)

As a family member, I want to add what I need to the shared list, with quantity and a note, so that the shopper knows what to buy and for whom.

**Why this priority**: Items are the core content of a shopping list.

**Independent Test**: Two members add items; both see every item in creation order with author names and their note; non-members are refused.

**Contract**:

- `GET /api/lists/{id}/items` → `200` and all items of the list, from every author, in creation order.
- `POST /api/lists/{id}/items` with `{"name": string, "quantity": int, "note": string}` → `201` and the item, added by the current user. `quantity` and `note` are optional.
- Item: `{"id": int, "name": string, "quantity": int, "note": string | null, "author_id": int, "author_name": string, "created_at": string}`.
- `name` is trimmed, 1–100 characters. `quantity` is an integer from 1 to 99, default 1. `note` is up to 200 characters, default `null`.
- Only the shopper and members of the list may read and add items.

**UI**:

- An open list shows a text field "Item name", a number field "Quantity" (default 1), a text field "Note" and a button "Add".
- Inside an open list the page shows the items under the fixed heading "To buy" (not the list's title). It is a list element with the accessible name "To buy", one list item per item, showing the name, the author's name and the note if any. The name is shown as `Milk (3)` when the quantity is greater than 1, and as `Milk` when it is 1.
- After "Add" the new item appears, "Item name" and "Note" are cleared and "Quantity" goes back to 1.

**Acceptance Scenarios**:

1. **Given** a member, **When** they add an item, **Then** the response is `201` with quantity 1, note `null`, the member as author; an item added with quantity 3 and a note returns them (US-02.1).
2. **Given** invalid input, **When** adding, **Then** a missing, empty or too long name, quantity 0, 100, 1.5 or "abc", or a note longer than 200 characters returns `422`; the name is trimmed otherwise (US-02.2).
3. **Given** items from the shopper and members, **When** `GET /api/lists/{id}/items` is called, **Then** they are returned in creation order with author names (US-02.3).
4. **Given** a user who has not joined, **When** reading or adding items, **Then** the response is `403`; items of another list are not shown; an unknown list returns `404` (US-02.4).
5. **Given** items in a list, **When** the server restarts, **Then** the items survive (US-02.5).
6. **Given** Milk ×3 with a note, **When** the list is opened, **Then** the line shows `Milk (3)` with its note and author name; an item with quantity 1 is shown without `(1)` (US-02.6).
7. **Given** the add form, **When** the user adds an item, **Then** it appears with the user's name without a page reload and the fields reset (US-02.7).

---

### User Story 3 - Edit and delete your own items (Priority: P1)

As a family member, I want to change the quantity of my requests or remove them, without anyone else being able to touch them.

**Why this priority**: Ownership protection is required by the shared contract; without it the list is chaotic.

**Independent Test**: The author changes quantity and deletes; the shopper and another member are refused with `403` and the item is unchanged.

**Contract**:

- `PATCH /api/items/{id}` with any of `"name"`, `"quantity"`, `"note"` → `200` and the updated item. Fields not in the body stay unchanged. `"note": null` clears the note. Validation is the same as in US-02.
- `DELETE /api/items/{id}` → `204`.
- Only the author of the item may change or delete it. Anyone else, the shopper included, gets `403`. An unknown item id returns `404`.

**UI**:

- The user's own items in "To buy" have buttons "Increase quantity", "Decrease quantity" and "Delete". "Decrease quantity" is disabled when the quantity is 1.
- Items of other people have none of these buttons.

**Acceptance Scenarios**:

1. **Given** the author's item, **When** they change the quantity to 5, **Then** the response is `200` and the name is unchanged; a new name is trimmed; an empty name or quantity 0 returns `422` (US-03.1).
2. **Given** the author's item, **When** they delete it, **Then** the response is `204` and it is gone from the list (US-03.2).
3. **Given** someone else's item, **When** the shopper or another member changes or deletes it, **Then** the response is `403` and the item stays as it was (US-03.3).
4. **Given** an unknown id, **When** `PATCH` or `DELETE` is called, **Then** the response is `404` (US-03.4).
5. **Given** `Milk` of the user, **When** they click "Increase quantity" and "Decrease quantity", **Then** it shows `Milk (2)` then `Milk`; "Decrease quantity" is disabled at 1; the change survives a page reload (US-03.5).
6. **Given** the user's item, **When** they click "Delete", **Then** it is removed from "To buy" and still gone after a page reload (US-03.6).
7. **Given** items of other people, **When** the list is open, **Then** they have no "Increase quantity", "Decrease quantity" or "Delete" buttons (US-03.7).

---

### User Story 4 - The shopper marks items as bought (Priority: P1)

As the shopper, I want to tick items off in the shop, so that the family sees what is already bought.

**Why this priority**: Ticking items off is what makes the list usable in the shop.

**Independent Test**: The shopper toggles a member's item between "To buy" and "Bought"; a member is refused and sees no checkboxes.

**Contract**:

- Items also contain `"bought": bool`, `false` for new items.
- `PUT /api/items/{id}/bought` with `{"bought": bool}` → `200` and the item. Only the shopper of the item's list may do this, for any item in it; anyone else gets `403`.

**UI**:

- For the shopper, each item has a checkbox. Checking it moves the item from "To buy" to a second list named "Bought"; unchecking moves it back.
- Members see the "Bought" list too, but no checkboxes.

**Acceptance Scenarios**:

1. **Given** a new item, **Then** it has `bought` `false` (US-04.1).
2. **Given** the shopper and a member's item, **When** they mark it bought, **Then** the response is `200` with `bought` `true`, also in the list; `{"bought": false}` reverts it (US-04.2).
3. **Given** a member, **When** they mark an item, **Then** they get `403`; `{"bought": "maybe"}` returns `422`; an unknown item id returns `404` (US-04.3).
4. **Given** the shopper, **When** they check an item, **Then** it moves from "To buy" to "Bought"; this survives a page reload (US-04.4).
5. **Given** an item in "Bought", **When** the shopper unchecks it, **Then** it moves back to "To buy" (US-04.5).
6. **Given** a member, **Then** they see no checkboxes and see an item the shopper bought in "Bought" (US-04.6).

---

### User Story 5 - Finish a shopping trip (Priority: P2)

As the shopper, I want to finish the trip when I leave the shop, so that bought items leave the list and the family can see what was bought.

**Why this priority**: Trips close the loop: the list stays short and the history stays visible.

**Independent Test**: Finish a trip with a mix of bought and unbought items; the trip contains the bought ones, the list keeps the rest, "History" shows the trip.

**Contract**:

- `POST /api/lists/{id}/trips` finishes a trip: every bought item of the list becomes an item of a new trip and is removed from the list; items that are not bought stay. → `201` and the trip. Only the shopper may do this; members get `403`. If no item is bought, it returns `409` and changes nothing.
- `GET /api/lists/{id}/trips` → `200` and all trips of the list, newest first. The shopper and members may read it.
- Trip: `{"id": int, "finished_at": string, "items": [{"name": string, "quantity": int, "note": string | null, "author_name": string}]}`.

**UI**:

- The shopper sees a button "Finish shopping", disabled while "Bought" is empty. Members do not see it.
- Everyone in the list sees a list named "History" with one list item per trip, newest first. Each shows the UTC date of `finished_at` as `YYYY-MM-DD` and the number of items as "1 item" or "N items".
- After "Finish shopping", "Bought" is empty and the new trip is at the top of "History", without a page reload.

**Acceptance Scenarios**:

1. **Given** two bought and one not-bought item, **When** the shopper finishes the trip, **Then** the response is `201` with the two items and the list has only the item that was not bought (US-05.1).
2. **Given** no bought items, **When** finishing, **Then** the response is `409` and no trip appears (US-05.2).
3. **Given** a member, **When** finishing, **Then** they get `403` but can read the trips; a user who has not joined gets `403` for both (US-05.3).
4. **Given** several trips, **When** they are read, **Then** they are newest first; trip items keep quantity, note and author name (US-05.4).
5. **Given** the shopper, **Then** "Finish shopping" is disabled while nothing is bought and enabled after an item is checked; a member does not see the button (US-05.5).
6. **Given** a finished trip, **Then** "Bought" is empty and the first item of "History" shows the date and "2 items"; this survives a page reload (US-05.6).

---
### User Story 6 - Merge duplicates and re-add from history (Priority: P2)

As a family member, I want my repeated request to become one line, and to put a past trip back on the list in one click, so that weekly shopping is quick to plan.

**Why this priority**: Merging keeps the list readable; re-adding makes weekly shopping fast.

**Independent Test**: Add the same name twice by the same user and check the merge; re-add a finished trip and check the resulting items.

**Contract**:

- `POST /api/lists/{id}/items` with a name equal to an item that is not bought, in the same list and by the same author (case-insensitive, after trimming), does not create a new item. It adds the requested quantity to that item (at most 99) and returns `200` and the item; its note stays unchanged.
- Items of other authors and bought items are never merged: the same name creates a new item with `201`.
- `POST /api/trips/{id}/readd` adds every item of the trip to its list as items of the current user, with the same merge rule and the trip item's quantity and note. → `200` and all items of the list, as `GET /api/lists/{id}/items` does. The shopper and members may do this; others get `403`. An unknown trip id returns `404`.

**UI**:

- Adding a name the user already has in "To buy" updates that line instead of adding a second one.
- Each trip in "History" has a button "Add all again". It puts the trip's items into "To buy" without a page reload.

**Acceptance Scenarios**:

1. **Given** "Milk" with quantity 2, **When** the same user requests "  milk " with quantity 3, **Then** the response is `200` with the same id and quantity 5, and the list has one Milk (US-06.1).
2. **Given** an item with quantity 98, **When** quantity 5 is merged into it, **Then** the quantity is 99 (US-06.2).
3. **Given** the user's Milk is bought, or Milk was added by someone else, **When** Milk is added again, **Then** the response is `201` and a new item is created (US-06.3).
4. **Given** a trip with Milk ×2 and Eggs ×1 and a member who has Milk ×1, **When** the trip is re-added, **Then** the member has Milk ×3 and Eggs ×1; an unknown trip returns `404`; a user who has not joined gets `403` (US-06.4).
5. **Given** the user's "Milk" in "To buy", **When** they add "milk" in the form, **Then** one line remains, showing `Milk (2)` (US-06.5).
6. **Given** "History", **When** "Add all again" is clicked, **Then** the trip's items are in "To buy" (US-06.6).

---

### User Story 7 - Categories (Priority: P2)

As the shopper, I want every item to have a category and to see one category at a time, so that I can walk the shop aisle by aisle.

**Why this priority**: Categories turn the list into an aisle-by-aisle shopping route.

**Independent Test**: Add items in different categories, filter "To buy" by one category, and check the trip round trip keeps categories.

**Contract**:

- Items also contain `"category": string`, one of `"Produce"`, `"Dairy"`, `"Bakery"`, `"Meat"`, `"Household"`, `"Other"`. Any other value, including another case, returns `422`.
- `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept `category`. A new item without it gets `"Other"`.
- When a new request is merged into an existing item (US-06), the existing item keeps its category.
- Trip items also contain `category`. "Add all again" (`POST /api/trips/{id}/readd`) adds items with the trip item's category.

**UI**:

- The add form has a select "Category" with the six categories in the order above, "Other" selected by default. After "Add" it goes back to "Other".
- Every item in "To buy" and "Bought" shows its category.
- Above "To buy" there is a select "Show category" with the option "All categories" first, then the six categories. Choosing a category leaves only items of that category in "To buy"; "All categories" shows all of them again. "Bought" always shows all bought items.

**Acceptance Scenarios**:

1. **Given** a new item, **Then** its category is `Other`; an item added with `Dairy` returns it; `PATCH` changes it to `Bakery`; `Fish` or `dairy` returns `422` on adding and on changing (US-07.1).
2. **Given** a trip, **Then** its items keep their category, and re-adding a trip gives the items the same category (US-07.2).
3. **Given** the user's "Milk" with category `Other`, **When** "Milk" with category `Dairy` is added, **Then** they merge and the item keeps category `Other` (US-07.3).
4. **Given** the form, **When** "Milk" with category "Dairy" is added, **Then** its line in "To buy" shows "Dairy" and "Category" goes back to "Other" (US-07.4).
5. **Given** Milk in Dairy and Bread in Bakery, **When** "Bakery" is chosen in "Show category", **Then** only Bread remains in "To buy"; "All categories" shows both again (US-07.5).

---

### User Story 8 - Prices and budget (Priority: P2)

As the shopper, I want to note the expected price of items and set a budget for the list, so that I know before the shop whether the money is enough.

**Why this priority**: Budget awareness prevents overspending surprises.

**Independent Test**: Set prices on items, read the summary, set a budget and check "Over budget".

**Contract**:

- Items also contain `"price": int | null`: the expected price of one unit in cents, from 0 to 100000. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept `price`; a new item without it gets `null`, and `"price": null` in `PATCH` clears it.
- Lists also contain `"budget": int | null` in cents, `null` for new lists. `PATCH /api/lists/{id}` with `{"budget": int | null}` sets or clears it and returns `200` and the list. The budget is from 1 to 10000000. Only the shopper may do this; members get `403`.
- `GET /api/lists/{id}/summary` → `200` and `{"to_buy": int, "bought": int, "unpriced": int, "budget": int | null, "over_budget": bool}`. `to_buy` and `bought` are the sums of price × quantity of the items that are not bought and that are bought; items without a price count as 0. `unpriced` is the number of items in the list without a price. `over_budget` is `true` when there is a budget and `to_buy + bought` is greater than it. The shopper and members may read it.
- Trip items also contain `price`, and a trip also contains `"total": int`, the sum of price × quantity of its items.

**UI**:

- The add form has a number field "Price" for the price of one unit, in currency units with two decimals (`1.25` is 125 cents). It is empty by default, and empty means no price. After "Add" it is cleared.
- An item with a price shows it as `@ 1.25`.
- The open list shows the text `Total: 2.50`, the sum of `to_buy` and `bought`, always with two decimals and a dot.
- The shopper sees a number field "Budget" with a button "Save budget"; an empty field clears the budget. Members do not see them.
- If the list is over budget, the page shows the text "Over budget".

**Acceptance Scenarios**:

1. **Given** a new item, **Then** price is `null`; an item added with price 125 returns it; `PATCH` changes it and `"price": null` clears it; a price of -1, 100001, 1.5 or "abc" returns `422` (US-08.1).
2. **Given** Milk ×2 at 125 not bought, Bread ×1 at 200 bought and Eggs without a price, **Then** the summary is `to_buy` 250, `bought` 200, `unpriced` 1, `budget` `null`, `over_budget` `false` (US-08.2).
3. **Given** the shopper, **When** they set a budget of 400, **Then** the list returns it and the summary has `over_budget` `true`; `null` clears it; a member gets `403`; a budget of 0 returns `422` (US-08.3).
4. **Given** a trip, **Then** its items keep their price and the trip `total` is the sum of price × quantity (US-08.4).
5. **Given** the form, **When** "Milk" with quantity 2 and price 1.25 is added, **Then** the line shows `@ 1.25` and the page shows `Total: 2.50` (US-08.5).
6. **Given** Milk ×2 at 1.25 in the list, **When** the shopper enters 2.00 in "Budget" and clicks "Save budget", **Then** the page shows "Over budget", also after a page reload; a member sees no "Budget" field (US-08.6).

---

### User Story 9 - Members and list title (Priority: P2)

As the shopper, I want to rename the list and remove people from it, and as a member I want to leave a list, so that the list stays with the people who use it.

**Why this priority**: Lists must stay controllable over time; people come and go.

**Independent Test**: Rename, remove a member and let a member leave; check access and "My lists" after each change.

**Contract**:

- `PATCH /api/lists/{id}` also accepts `"title"`, with the same rules as when creating a list. Only the shopper may change it; members get `403`.
- `DELETE /api/lists/{id}/members/{user_id}`: the shopper removes a member and gets `204`. If the user is not a member of the list, the response is `404`; the shopper cannot be removed this way. Members get `403`.
- `POST /api/lists/{id}/leave`: a member leaves the list and gets `204`. The shopper gets `409`, as a list cannot stay without a shopper.
- A user who was removed or left loses access to the list (`403`), and the list is no longer in their `GET /api/lists`. Their items stay in the list with their name. They may join again with the list ID.

**UI**:

- The open list shows a list named "Members" with one list item per person in the list, in the order of `members` (US-01), each with the person's name.
- For the shopper, every member in "Members" except the shopper has a button "Remove".
- Members see a button "Leave list". After it, the list closes and is no longer in "My lists".
- The shopper sees a text field "New title" with a button "Rename". After it, the heading and "My lists" show the new title.

**Acceptance Scenarios**:

1. **Given** the shopper, **When** they rename the list, **Then** the response is `200` with the trimmed title, also in `GET /api/lists/{id}`; a member gets `403`; an empty title returns `422` (US-09.1).
2. **Given** Bob is a member, **When** the shopper removes Bob, **Then** the response is `204`; Bob then gets `403` for the list and its items, the list is not in Bob's lists, and Bob's items are still in the list with Bob's name (US-09.2).
3. **Given** Bob is a member, **When** Bob leaves, **Then** the response is `204` and Bob is no longer in `members`; the shopper gets `409` when leaving; removing a user who is not a member returns `404`; a member gets `403` when removing someone (US-09.3).
4. **Given** a removed user and the list ID, **When** they join again, **Then** they can read the items (US-09.4).
5. **Given** the shopper sees Anna and Bob in "Members", **When** they click "Remove" next to Bob, **Then** Bob disappears from "Members" (US-09.5).
6. **Given** Bob is a member, **When** he clicks "Leave list", **Then** the list is gone from Bob's "My lists", also after a page reload (US-09.6).
7. **Given** the shopper, **When** they enter "Weekend" in "New title" and click "Rename", **Then** the heading and "My lists" show "Weekend" (US-09.7).

---

### User Story 10 - Hand over the shopper role (Priority: P2)

As the shopper, I want to hand the list over to a family member, so that someone else can do the shopping this week.

**Why this priority**: Shopping duties rotate in families; handover keeps the list usable.

**Independent Test**: Hand the list over, check `owner_id`, member order and that shopper-only rights moved.

**Contract**:

- `PUT /api/lists/{id}/owner` with `{"user_id": int}`: the shopper makes a member the new shopper and gets `200` and the list. The former shopper becomes a member and comes last in `members`, as if they had just joined.
- If `user_id` is not a member of the list, the response is `422`. Only the shopper may do this; members get `403`.
- Everything only the shopper may do moves to the new shopper: marking items as bought, finishing trips, the budget, renaming the list and removing members. Items keep their authors and their `bought` flag.

**UI**:

- In "Members" the shopper is shown as `Anna (shopper)`.
- For the shopper, every member in "Members" also has a button "Make shopper". After it, the page shows the list as a member sees it: no checkboxes, no "Finish shopping", and the button "Leave list".

**Acceptance Scenarios**:

1. **Given** Anna, Bob and Carl in the list, **When** Anna hands over to Bob, **Then** the response is `200` with `owner_id` of Bob; `members` are Bob, then Carl, then Anna (US-10.1).
2. **Given** the handover, **Then** Anna gets `403` when marking an item as bought and when finishing a trip, and Bob can do both; Anna's items keep their author (US-10.2).
3. **Given** a non-member or a member, **When** handover is attempted, **Then** a non-member user id returns `422`; a member attempting it gets `403`; an unknown list returns `404` (US-10.3).
4. **Given** the list, **Then** "Members" shows `Anna (shopper)` first and Bob without "(shopper)" (US-10.4).
5. **Given** Anna, **When** she clicks "Make shopper" next to Bob, **Then** her page shows no checkboxes and no "Finish shopping", but shows "Leave list"; Bob, opening the list, sees "Finish shopping" (US-10.5).

---

### User Story 11 - Often bought (Priority: P3)

As a family member, I want to see what we buy most often and put it on the list in one click, so that I do not forget the usual things.

**Why this priority**: A convenience layer on top of trip history; valuable but not essential.

**Independent Test**: Create trips with repeated items and check the "Often bought" ranking, its updates and one-click adding.

**Contract**:

- `GET /api/lists/{id}/frequent` → `200` and at most 5 entries `{"name": string, "trips": int, "quantity": int}`, made from all trips of the list. Trip items are grouped by name, case-insensitively; `name` is spelled as in the newest trip that has it. `trips` is the number of trips with the name, `quantity` the total quantity in them.
- Entries are sorted by `trips`, most first; then by `quantity`, most first; then by name, alphabetically and case-insensitively.
- The shopper and members may read it.

**UI**:

- The open list shows a list named "Often bought" with one list item per entry, in that order, as `Milk: 3 trips` or `Milk: 1 trip`, and a button "Add to list".
- "Add to list" adds the item with quantity 1 for the current user, with the same merge rule as adding it in the form (US-06).
- After "Finish shopping", "Often bought" is updated without a page reload.

**Acceptance Scenarios**:

1. **Given** Milk in three trips (once spelled "milk"), Bread in two and Eggs in one, **Then** the entries are Milk, Bread, Eggs with their trip counts and total quantities; the newest trip's spelling is used (US-11.1).
2. **Given** more than five names, **Then** at most 5 entries are returned; with equal trips the larger quantity comes first, and with equal quantities the name decides (US-11.2).
3. **Given** a list without trips, **Then** an empty list is returned; a user who has not joined gets `403` (US-11.3).
4. **Given** two trips with Milk and one with Bread, **Then** "Often bought" shows `Milk: 2 trips` first and `Bread: 1 trip` second (US-11.4).
5. **Given** Milk in "Often bought", **When** "Add to list" is clicked twice, **Then** it shows `Milk (2)` in one line (US-11.5).
6. **Given** the shopper finishes a trip with Eggs, **Then** "Often bought" shows Eggs without a page reload (US-11.6).

---

### User Story 12 - Archive a list (Priority: P3)

As the shopper, I want to archive a list we no longer use, so that it leaves my lists but its history is kept.

**Why this priority**: Keeps "My lists" uncluttered without losing data.

**Independent Test**: Archive a list, verify it is read-only, read its data, restore it and verify everything works again.

**Contract**:

- Lists also contain `"archived": bool`, `false` for new lists. `PATCH /api/lists/{id}` also accepts `"archived"`. Only the shopper may change it; members get `403`.
- An archived list is read-only. Adding, changing and deleting items, marking items as bought, finishing a trip, "Add all again" from its trips and joining the list return `409` and change nothing. Reading the list, its items, trips, summary and often bought items works as before.
- Setting `"archived": false` restores the list, and everything works again.
- `GET /api/lists` still returns archived lists.

**UI**:

- "My lists" shows only lists that are not archived. Archived lists are in a list named "Archived lists", also with a button "Open".
- The shopper of an open list sees a button "Archive list", or "Restore list" if it is archived. After it, the list moves between "My lists" and "Archived lists" without a page reload.
- An open archived list shows the text "This list is archived." It has no "Item name" field, no checkboxes, no buttons on items, in "History" or in "Often bought", and no "Finish shopping".

**Acceptance Scenarios**:

1. **Given** a new list, **Then** `archived` is `false`; the shopper archives it: `200` with `archived` `true`; a member gets `403`; `"archived": "yes"` returns `422` (US-12.1).
2. **Given** an archived list, **Then** adding, changing and deleting an item, marking it as bought, finishing a trip, re-adding a trip and joining return `409`; the items and trips can still be read (US-12.2).
3. **Given** a restored list, **Then** adding an item returns `201` again (US-12.3).
4. **Given** the shopper, **When** they click "Archive list", **Then** the list leaves "My lists" and appears in "Archived lists" (US-12.4).
5. **Given** an archived open list, **Then** it shows "This list is archived.", no "Item name" field and no "Increase quantity" button on an item; "Restore list" moves the list back to "My lists" (US-12.5).

---

### User Story 13 - Helpers (Priority: P3)

As the shopper, I want to make a family member my helper, so that we can split up in the shop and both tick items off.

**Why this priority**: A refinement of shopping duties for two shoppers at once.

**Independent Test**: Promote a member to helper, verify they can mark items bought and finish trips, demote them and verify the rights are gone.

**Contract**:

- Every entry of `members` also contains `"role"`: `"shopper"`, `"helper"` or `"member"`. Whoever joins a list is a `"member"`.
- `PUT /api/lists/{id}/members/{user_id}/role` with `{"role": "helper"}` or `{"role": "member"}` changes the role and returns `200` and the list with `members`. Any other role returns `422`. Only the shopper may do this; everyone else gets `403`. If the user is not in the list, or is its shopper, the response is `404`.
- From now on helpers, like the shopper, may mark any item of the list as bought (US-04) and finish trips (US-05). Everything else only the shopper may do stays with the shopper, and helpers change and delete only their own items.
- After a handover (US-10) the new shopper has the role `"shopper"`, and the former shopper is a `"member"`. A helper who leaves or is removed and joins again is a `"member"`.

**UI**:

- In "Members" a helper is shown as `Bob (helper)`.
- For the shopper, every member in "Members" also has a button "Make helper", or "Make member" if the person is a helper.
- Helpers see the checkboxes and "Finish shopping" as the shopper does. They see no other controls of the shopper, and like members they see "Leave list".

**Acceptance Scenarios**:

1. **Given** Anna is `shopper` and Bob is `member`, **When** the shopper makes Bob a `helper` and back a `member`, **Then** each time the response is `200` with the new role in `members`; role `shopper` returns `422`, a user who is not in the list `404`, and a member who tries it gets `403` (US-13.1).
2. **Given** a helper, **When** they mark someone else's item as bought and finish the trip, **Then** both work; once a `member` again, the same person gets `403` for both (US-13.2).
3. **Given** a helper, **Then** they get `403` when setting the budget, renaming or archiving the list, removing a member, handing the list over, and changing or deleting someone else's item (US-13.3).
4. **Given** Anna hands the list over to her helper Bob, **Then** Bob is `shopper`, Anna is `member` and gets `403` when marking an item as bought. A helper who was removed and joins again is a `member` (US-13.4).
5. **Given** the shopper, **When** they click "Make helper" next to Bob, **Then** "Members" shows `Bob (helper)` and the button "Make member"; clicking that shows Bob without "(helper)" (US-13.5).
6. **Given** a helper, **When** they check an item, **Then** it moves to "Bought"; when they click "Finish shopping", the trip is in "History". The helper sees no "Budget" field (US-13.6).

---

### User Story 14 - Units (Priority: P3)

As a family member, I want to ask for a kilogram of flour or two litres of milk, so that the shopper does not have to guess what the number means.

**Why this priority**: Removes ambiguity from quantities; builds on merging.

**Independent Test**: Add items with different units, check merging respects units and the display format.

**Contract**:

- Items also contain `"unit"`: `"pcs"`, `"kg"`, `"l"` or `"pack"`. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept it; a new item without it gets `"pcs"`. Any other value returns `422`.
- Items are merged (US-06) only if the unit is the same too. The same name with another unit creates a new item with `201`.
- Trip items also contain `unit`. Re-adding a trip uses the unit of the trip item, with the same merge rule.
- Often bought (US-11) groups trip items by name and unit, and its entries also contain `unit`. Entries that are equal in everything else are sorted by unit, alphabetically.

**UI**:

- The add form has a select "Unit" with the options "pcs", "kg", "l", "pack" in this order, "pcs" selected by default. After "Add" it goes back to "pcs".
- Items in "pcs" are shown as before: `Milk`, `Milk (3)`. Items in another unit always show quantity and unit: `Flour (1 kg)`, `Flour (2 kg)`. This applies wherever an item is shown with its quantity.
- In "Often bought" an entry in another unit than "pcs" is shown as `Flour, kg: 2 trips`. "Add to list" adds the item in the unit of the entry.

**Acceptance Scenarios**:

1. **Given** a new item, **Then** unit is `pcs`; an item added with `kg` returns it; `PATCH` changes it to `pack`; `g` or `KG` returns `422` on adding and on changing (US-14.1).
2. **Given** Milk ×2 in `l`, **When** Milk in `pcs` is added, **Then** the response is `201` and a second item appears; when Milk ×3 in `l` is added, **Then** the response is `200` and quantity 5 of the first one (US-14.2).
3. **Given** a trip item Flour ×2 in `kg` and the user has Flour ×1 in `kg` and Flour ×1 in `pcs`, **When** the trip is re-added, **Then** the result is Flour ×3 in `kg` and the other stays at 1 (US-14.3).
4. **Given** two trips with Flour in `kg` and one with Flour in `pcs`, **Then** often bought has two entries for Flour: `kg` with 2 trips, then `pcs` with 1 trip (US-14.4).
5. **Given** the form, **When** "Flour" with quantity 2 and unit "kg" is added, **Then** it shows `Flour (2 kg)` and "Unit" goes back to "pcs" (US-14.5).
6. **Given** an item of 1 kg, **Then** it is shown as `Flour (1 kg)` and "Increase quantity" makes it `Flour (2 kg)`; in "Often bought" Flour from one earlier trip is `Flour, kg: 1 trip`, and "Add to list" adds it to the same line, which then shows `Flour (3 kg)` (US-14.6).

---

### User Story 15 - Not available (Priority: P3)

As the shopper, I want to note that the shop does not have an item, so that the family knows I looked for it and it stays on the list for the next trip.

**Why this priority**: Records out-of-stock items without losing them.

**Independent Test**: Mark items unavailable, check they leave "To buy", are excluded from the summary and come back after finishing a trip.

**Contract**:

- Items also contain `"unavailable": bool`, `false` for new items. `PUT /api/items/{id}/unavailable` with `{"unavailable": bool}` sets it and returns `200` and the item. The shopper and helpers may do this for any item of the list; members get `403`. An archived list returns `409`.
- An item is never bought and unavailable at once: marking it as unavailable sets `bought` to `false`, and marking it as bought sets `unavailable` to `false`.
- Unavailable items do not count in the summary (US-08): not in `to_buy`, `bought` or `unpriced`.
- A new request is never merged into an unavailable item; it creates a new item with `201`.
- Finishing a trip (US-05) sets `unavailable` to `false` for all items that stay in the list, so that they are to be bought again. If the trip is refused with `409`, nothing changes.

**UI**:

- Unavailable items are in a list named "Not available" and not in "To buy". Everyone in the list sees it.
- For the shopper and helpers, every item in "To buy" has a button "Not available", and every item in "Not available" has a button "Back to list". Items in "Not available" have no checkbox and no other buttons.

**Acceptance Scenarios**:

1. **Given** a new item, **Then** `unavailable` is `false`; the shopper sets it and a helper clears it: `200` each time; a member gets `403`, `{"unavailable": "maybe"}` returns `422`, an unknown item id `404` (US-15.1).
2. **Given** a bought item, **When** it is marked unavailable, **Then** `bought` is `false`; marking it as bought again makes `unavailable` `false` (US-15.2).
3. **Given** Milk ×2 at 125 to buy, Bread at 200 unavailable and Eggs without a price unavailable, **Then** the summary has `to_buy` 250, `bought` 0, `unpriced` 0 (US-15.3).
4. **Given** Bob's Milk is unavailable, **When** Bob requests Milk again, **Then** the response is `201`. After a trip with another item is finished, **Then** all items left in the list have `unavailable` `false` (US-15.4).
5. **Given** the shopper, **When** they click "Not available" on Milk, **Then** it moves from "To buy" to "Not available"; "Back to list" moves it back (US-15.5).
6. **Given** a member, **Then** they see Milk in "Not available" without a button "Back to list". After the shopper clicks "Finish shopping", **Then** Milk is in the shopper's "To buy" again, without a page reload (US-15.6).

---

### User Story 16 - Comments on items (Priority: P3)

As a family member, I want to discuss an item right in the list, so that the shopper can ask "which one?" and get an answer.

**Why this priority**: In-list discussion avoids external chatter; nice-to-have depth.

**Independent Test**: Comment on an item, read the thread, verify counts and that finished trips keep the comments.

**Contract**:

- `POST /api/items/{id}/comments` with `{"text": string}` → `201` and `{"id": int, "text": string, "author_id": int, "author_name": string, "created_at": string}`. The text is trimmed and must be 1 to 300 characters.
- `GET /api/items/{id}/comments` → `200` and the comments of the item, oldest first.
- The shopper and everyone in the list may read and write comments; others get `403`. In an archived list writing returns `409`, reading works.
- Items also contain `"comments": int`, the number of their comments.
- Trip items also contain `"comments": [{"text": string, "author_name": string}]`, the comments the item had when the trip was finished, oldest first.

**UI**:

- Every item in "To buy" and "Bought" has a button "Comments", for everyone in the list. It opens the comments of that item on the same page: a list named "Comments" with one list item per comment, oldest first, with its text and the author's name, a text field "Comment" and a button "Send". Only one item's comments are open at a time.
- After "Send" the comment is in the list, and "Comment" is empty.
- An item with comments shows their number in its line as `1 comment` or `2 comments`; an item without comments shows nothing.
- In an archived list the button "Comments" stays and shows the comments, but there is no field "Comment" and no button "Send".

**Acceptance Scenarios**:

1. **Given** Anna's item, **When** Bob comments on it, **Then** the response is `201` with the trimmed text and Bob as author; an empty text or one longer than 300 characters returns `422` (US-16.1).
2. **Given** an item, **Then** its comments are returned oldest first, and the item in the list has `comments` 2 after two comments; a new item has 0 (US-16.2).
3. **Given** a user who has not joined, **Then** they get `403` when reading and writing; an unknown item returns `404`; in an archived list writing returns `409` and reading works (US-16.3).
4. **Given** a finished trip, **Then** its item contains both comments with text and author name, oldest first (US-16.4).
5. **Given** Bob's comment on Milk, **When** the user opens "Comments", enters an answer and clicks "Send", **Then** both comments are in "Comments", the field is empty, and the line of Milk shows `2 comments` (US-16.5).

---

### User Story 17 - Restore deleted items (Priority: P3)

As a family member, I want to get back an item I deleted by mistake, so that I do not have to enter it again.

**Why this priority**: Undo safety net for accidental deletions.

**Independent Test**: Delete and restore an item, check the deleted list, the merge-on-restore case and the permission rules.

**Contract**:

- `DELETE /api/items/{id}` works as before, but the item can be restored. A deleted item is no longer an item of the list: it is not in the list's items, in the summary or in a trip, nothing is merged into it, and every request to it except restoring returns `404`.
- `GET /api/lists/{id}/deleted` → `200` and the deleted items of the list, the last deleted first. They have the fields of an item and `"deleted_at": string`. The shopper and everyone in the list may read it.
- `POST /api/items/{id}/restore` puts a deleted item back with everything it had, its comments included, but with `bought` and `unavailable` `false`. → `200` and the item.
- If the author already has an item to buy with the same name and unit, the restored quantity is added to that item by the merge rule (US-06, US-14), and the response is `200` and that item. The deleted item and its comments are then gone for good.
- Only the author may restore an item; everyone else gets `403`. An id that is unknown or not deleted returns `404`. An archived list returns `409`.

**UI**:

- The open list shows a list named "Recently deleted" with one list item per deleted item, the last deleted first: name with quantity, and the author's name. Everyone in the list sees it.
- The user's own items in it have a button "Restore". It puts the item back without a page reload. An archived list has no "Restore" buttons.

**Acceptance Scenarios**:

1. **Given** Bob deletes Milk and then Bread, **Then** both are in the deleted list, Bread first, and neither is in the items or counted in the summary (US-17.1).
2. **Given** a deleted item, **Then** changing it, marking it as bought, commenting on it and deleting it again return `404` (US-17.2).
3. **Given** a deleted Milk, **When** Bob restores it, **Then** the response is `200` with the same id, quantity, unit, category, price and number of comments; it is in the items again and no longer in the deleted list (US-17.3).
4. **Given** Bob deletes Milk ×2, adds Milk ×3 and restores the first, **Then** the response is the second item with quantity 5, the list has one Milk, and the deleted list is empty (US-17.4).
5. **Given** a deleted item, **Then** the shopper gets `403` when restoring someone else's item; restoring an item that is not deleted returns `404`; in an archived list the author gets `409` (US-17.5).
6. **Given** the user clicks "Delete" on Milk, **Then** it is in "Recently deleted"; "Restore" moves it back to "To buy". Items of other people in "Recently deleted" have no button "Restore" (US-17.6).

---

### User Story 18 - Templates (Priority: P3)

As a family member, I want to save a list of items as a template, so that I can fill any of my lists with the same items in one click.

**Why this priority**: Speeds up repeat shopping across lists; private per user.

**Independent Test**: Save a template from a list, use it in another list, check the merge rule and privacy.

**Contract**:

- `POST /api/lists/{id}/templates` with `{"name": string}` saves the items of the list that are still to be bought (not bought, not unavailable), from all authors, as a template of the current user, and returns `201` and the template. The name is trimmed and must be 1 to 60 characters. If there is nothing to buy, it returns `409`. Saving works in an archived list too.
- Template: `{"id": int, "name": string, "items": [{"name": string, "quantity": int, "unit": string, "note": string | null, "category": string, "price": int | null}]}`, items in the order of the list. Later changes of the list do not change the template.
- `GET /api/templates` → `200` and the templates of the current user, in creation order.
- `POST /api/lists/{id}/templates/{template_id}/use` adds all items of the template to the list as items of the current user, with the merge rule (US-06, US-14), and returns `200` and all items of the list, as `GET /api/lists/{id}/items` does. An archived list returns `409`.
- `DELETE /api/templates/{id}` → `204`.
- The shopper and members of a list may save its items and use their templates in it; others get `403`. Templates are private: an unknown template and a template of another user both return `404`.

**UI**:

- The open list shows a text field "Template name" with a button "Save as template", and a list named "Templates" with one list item per template of the user, as `Weekly: 2 items` or `Weekly: 1 item`.
- Every template has a button "Use", which adds its items to the open list, and a button "Delete template".
- After each of these actions the page updates without a reload. An archived list has no "Use" buttons.

**Acceptance Scenarios**:

1. **Given** a list with Milk ×2 in `l` at 125 in `Dairy`, Bread that is bought and Eggs that are unavailable, **When** Bob saves the template "Weekly", **Then** the response is `201` with the trimmed name and only Milk with all its fields; an empty name returns `422` (US-18.1).
2. **Given** a list with nothing to buy, **Then** saving returns `409`; a user who has not joined gets `403`; `GET /api/templates` returns Bob's templates to Bob and none of them to Anna (US-18.2).
3. **Given** a template, **When** Bob uses it in another list of his, **Then** the items appear there with Bob as author and with the quantity, unit, category, price and note of the template (US-18.3).
4. **Given** a template with Milk ×2 where the user has Milk ×1 in the same unit, **When** used, **Then** there is one Milk ×3; using or deleting Anna's template returns `404` for Bob; an archived list returns `409`; a deleted template is gone (US-18.4).
5. **Given** Milk and Bread in "To buy", **When** the user enters "Weekly" in "Template name" and clicks "Save as template", **Then** "Templates" shows `Weekly: 2 items`; "Delete template" removes it (US-18.5).
6. **Given** a template, **When** "Use" is clicked, **Then** its items are added to "To buy" without a page reload (US-18.6).

---

### User Story 19 - Urgent items (Priority: P3)

As a family member, I want to mark what we need today, so that the shopper gets it even on a short trip.

**Why this priority**: Prioritisation within the list; a thin layer over items.

**Independent Test**: Mark items urgent, check summary count, merge/restore urgency rules and display order.

**Contract**:

- Items also contain `"urgent": bool`. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept it; a new item without it gets `false`.
- When items are merged, by a new request or by restoring (US-17), the result is urgent if either of them was.
- Items that come from a past trip or from a template are not urgent. Merged into an urgent item, they leave it urgent.
- The summary also contains `"urgent": int`, the number of urgent items still to be bought (not bought, not unavailable).

**UI**:

- An urgent item shows the text "Urgent" in its line.
- In "To buy" urgent items come first; within urgent and other items the order stays as it was. This also applies when one category is shown.
- The user's own items in "To buy" have a button "Mark as urgent", or "Not urgent" if the item is urgent. Items of other people have neither.

**Acceptance Scenarios**:

1. **Given** a new item, **Then** `urgent` is `false`; an item added with `true` returns it; the author changes it with `PATCH`; `"maybe"` or `null` returns `422`; someone else gets `403` (US-19.1).
2. **Given** the user's Milk, **When** an urgent Milk is added to it, **Then** it becomes urgent; adding a not-urgent Milk to it leaves it urgent; restoring an urgent Bread into a not-urgent Bread makes that one urgent (US-19.2).
3. **Given** one urgent item to buy, one bought, one unavailable and one not urgent, **Then** the summary has `urgent` 1; re-adding a trip with an urgent item gives an item that is not urgent (US-19.3).
4. **Given** Milk, Bread and Eggs in "To buy", **When** the user clicks "Mark as urgent" on Eggs, **Then** the order is Eggs, Milk, Bread, and Eggs shows "Urgent"; "Not urgent" brings back the order Milk, Bread, Eggs (US-19.4).
5. **Given** another person's urgent item, **Then** it is first in "To buy" and shows "Urgent", but has neither of the two buttons (US-19.5).

---

### User Story 20 - Activity (Priority: P3)

As a family member, I want to see who did what in the list, so that nobody has to ask who removed the milk.

**Why this priority**: Transparency log; depends on all other actions existing.

**Independent Test**: Perform actions, read the activity log, verify order, subjects, the 50-entry cap and that refused requests add nothing.

**Contract**:

- `GET /api/lists/{id}/activity` → `200` and the last 50 entries of the list, newest first: `{"id": int, "at": string, "user_name": string, "action": string, "subject": string | null}`. `user_name` is the person who did it. The shopper and everyone in the list may read it, also in an archived list; others get `403`.
- These actions add one entry each:

| Done | `action` | `subject` |
|---|---|---|
| item added, also when merged | `item_added` | name of the item |
| item deleted | `item_deleted` | name of the item |
| item restored, also when merged | `item_restored` | name of the item |
| item marked as bought | `item_bought` | name of the item |
| bought item unmarked | `item_unbought` | name of the item |
| item marked as unavailable | `item_unavailable` | name of the item |
| unavailable item back to the list | `item_available` | name of the item |
| trip finished | `trip_finished` | names of its items, joined with `, ` |
| past trip added again | `trip_readded` | names of its items, joined with `, ` |
| template used | `template_used` | name of the template |
| user joined | `member_joined` | `null` |
| member left | `member_left` | `null` |
| member removed | `member_removed` | name of the removed person |
| list handed over | `shopper_changed` | name of the new shopper |
| list renamed | `list_renamed` | new title |
| list archived | `list_archived` | `null` |
| list restored | `list_restored` | `null` |

- Each of these requests adds only its own entry: marking an unavailable item as bought adds only `item_bought`, and using a template adds no `item_added`.
- A request that is refused or changes nothing adds no entry, for example joining twice or marking a bought item as bought. Everything not in the table adds no entry.

**UI**:

- The open list shows a list named "Activity" with one list item per entry, newest first, as `Bob: added Milk`: the person, a colon, the text of the action and, if there is one, the subject.
- Texts of the actions, in the order of the table: "added", "deleted", "restored", "bought", "not bought", "not available", "available again", "finished a trip", "added a trip again", "used template", "joined", "left", "removed", "made shopper", "renamed the list to", "archived the list", "restored the list".
- After any action on the page "Activity" is up to date without a page reload.

**Acceptance Scenarios**:

1. **Given** Bob adds Milk, adds it again, deletes it and restores it, **Then** newest first the entries are `item_restored`, `item_deleted`, `item_added`, `item_added`, each with Bob and Milk (US-20.1).
2. **Given** an item, **When** it is marked bought, unavailable, available again, then bought and not bought, **Then** each adds one entry; repeating the last request adds nothing (US-20.2).
3. **Given** Carl joins twice and leaves, Anna removes Bob and, after Bob has joined again, hands the list over to Bob, **Then** there is one `member_joined` for each joining, `member_left` by Carl, `member_removed` by Anna with subject Bob, and `shopper_changed` by Anna with subject Bob (US-20.3).
4. **Given** finishing a trip with Milk and Eggs, re-adding it, using the template "Weekly", renaming, archiving and restoring the list, **Then** each adds exactly one entry, with the subjects from the table (US-20.4).
5. **Given** refused requests (`403`, `409`, `422`), **Then** they add no entry; a user who has not joined gets `403` from the activity; in an archived list it can be read (US-20.5).
6. **Given** 55 added items, **Then** the activity has 50 entries, the last added item first (US-20.6).
7. **Given** Bob adds Milk in the form, **Then** the first line of "Activity" is `Bob: added Milk`; after "Delete" on Milk it is `Bob: deleted Milk`, without a page reload (US-20.7).

---

### Edge Cases

- Name/title/comment/template-name validation: trimming happens before the length check; empty after trimming is invalid (`422`).
- Quantity ceiling: merging two quantities never exceeds 99; 98 + 5 gives 99.
- Merging never crosses authors, units, bought state, unavailable state; a merged item keeps its existing note and category, and its quantity is capped.
- Joining a list you own, or joining twice, succeeds with `200` and changes nothing; on an archived list joining returns `409`.
- Handover: handing to a non-member is `422`; handing to an unknown list is `404`; the former shopper ends up last in `members` and loses shopper rights.
- Bought and unavailable are mutually exclusive; setting one clears the other, and each request records only its own activity entry.
- Unavailable items are excluded from `to_buy`, `bought` and `unpriced` in the summary and are never merged into; finishing a trip clears `unavailable` for items that stay (and a refused `409` trip changes nothing).
- Deleting an item makes every request to it a `404` except restore; restoring merges into an existing to-buy item of the same author, name and unit, deleting the deleted row and its comments for good.
- Templates are private (another user's template is `404`); a template is a snapshot — later list changes do not affect it; a list with nothing to buy cannot be saved (`409`); saving works even when archived, using does not.
- Archived lists: all write operations return `409` (except changing `archived` back, saving a template, and reading anything); reads keep working.
- Urgent items sort before the rest in "To buy" while keeping creation order within each group, including under a category filter; trip re-adds and template uses are never urgent on their own but do make a merge target urgent.
- Activity is capped at the newest 50 entries; refused or no-op requests add nothing.
- Unknown list, item, trip or template ids return `404`; known but not accessible return `403`; wrong tokens return `401`.
- Data survives a server restart.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST let a visitor register with a name (`POST /api/users`, trimmed, 1–40 characters) and receive a random token of at least 16 characters; every other request MUST be authenticated with `Authorization: Bearer <token>` and return `401` for a missing or unknown token.
- **FR-002**: System MUST let a signed-in user create a list (`POST /api/lists`, title trimmed, 1–60 characters) with a random URL-safe id of at least 8 characters; the creator is the shopper.
- **FR-003**: System MUST let a user join a list by its ID (`POST /api/lists/{id}/join`) and become a member with role `member`; joining twice or joining your own list changes nothing; joining an archived list returns `409`.
- **FR-004**: System MUST show each user their lists (owned or joined, creation order) via `GET /api/lists`, including archived ones, and each list's members (shopper first, then members in joining order) with their roles via `GET /api/lists/{id}`.
- **FR-005**: System MUST let the shopper and members add items (`POST /api/lists/{id}/items`) with name (trimmed, 1–100), quantity (1–99, default 1), note (up to 200 characters, default `null`), category (`Produce`, `Dairy`, `Bakery`, `Meat`, `Household`, `Other`; default `Other`), unit (`pcs`, `kg`, `l`, `pack`; default `pcs`), price (0–100000 cents or `null`; default `null`) and urgent (bool, default `false`); and list them in creation order via `GET /api/lists/{id}/items`.
- **FR-006**: System MUST merge a new item request into an existing to-buy item of the same author in the same list when the name (case-insensitive, trimmed) and unit are equal, adding the quantity capped at 99, keeping the note and category, making the result urgent if either was; otherwise it MUST create a new item (`201`). A merge returns `200`.
- **FR-007**: System MUST let only the author change (`PATCH /api/items/{id}`, partial updates, `note`/`price` clearable with `null`) and delete (`DELETE /api/items/{id}`, `204`) an item; everyone else, the shopper included, gets `403`.
- **FR-008**: System MUST let the shopper and helpers set `bought` (`PUT /api/items/{id}/bought`) and `unavailable` (`PUT /api/items/{id}/unavailable`) for any item of the list; the two flags are mutually exclusive; members get `403`; an archived list returns `409`.
- **FR-009**: System MUST let the shopper finish a trip (`POST /api/lists/{id}/trips`): bought items become trip items and leave the list, remaining items have `unavailable` set to `false`; with no bought items the response is `409` and nothing changes. Helpers may also finish trips.
- **FR-010**: System MUST list a list's trips newest first (`GET /api/lists/{id}/trips`); each trip stores `finished_at`, `total` (sum of price × quantity), and items with `name`, `quantity`, `unit`, `note`, `author_name`, `category`, `price`, `comments`.
- **FR-011**: System MUST let the shopper and members re-add a past trip (`POST /api/trips/{id}/readd`) as items of the current user with the merge rule; the re-added items are not urgent.
- **FR-012**: System MUST let only the shopper rename the list, set/clear the budget (1–10000000 cents or `null`) via `PATCH /api/lists/{id}`; members get `403`.
- **FR-013**: System MUST let the shopper remove a member (`DELETE /api/lists/{id}/members/{user_id}`, `204`, `404` if not a member) and let any member leave (`POST /api/lists/{id}/leave`, `204`; the shopper gets `409`); a removed or left user loses access (`403`) and their items stay in the list with their name.
- **FR-014**: System MUST let the shopper hand the list over (`PUT /api/lists/{id}/owner`, `{"user_id": int}`): the new shopper is a current member (`422` otherwise), the former shopper becomes a `member` last in `members`, and all shopper-only rights move; members get `403`.
- **FR-015**: System MUST let the shopper set a member's role to `helper` or `member` (`PUT /api/lists/{id}/members/{user_id}/role`); any other role returns `422`, a non-member or the shopper returns `404`, others get `403`. Helpers may mark items bought, finish trips and set unavailable; a helper who leaves or is removed and rejoins is a `member`.
- **FR-016**: System MUST report a list summary (`GET /api/lists/{id}/summary`) with `to_buy`, `bought`, `unpriced`, `budget`, `over_budget` and `urgent`, computed as specified in US-08, US-15 and US-19; unavailable items count nowhere in the money figures.
- **FR-017**: System MUST report at most 5 "often bought" entries from all trips (`GET /api/lists/{id}/frequent`), grouped case-insensitively by name and unit, with the newest spelling, sorted by trips, then quantity, then name (case-insensitive), then unit.
- **FR-018**: System MUST let only the shopper archive and restore a list (`archived` via `PATCH /api/lists/{id}`); an archived list is read-only: item writes, bought/unavailable changes, trips, trip re-adds, joining, template use and comment writes return `409` and change nothing, while all reads work.
- **FR-019**: System MUST let everyone in the list comment on an item (`POST`/`GET /api/items/{id}/comments`, text trimmed 1–300 characters), show each item's comment count, and store the comments with a trip item when the trip is finished.
- **FR-020**: System MUST keep deleted items recoverable: list them newest-deleted-first (`GET /api/lists/{id}/deleted`, with `deleted_at`), let only the author restore (`POST /api/items/{id}/restore`) with `bought` and `unavailable` `false`, merging into an existing to-buy item of the same name and unit of the same author (result urgent if either was) and then removing the deleted item and its comments for good; every other request to a deleted item returns `404`.
- **FR-021**: System MUST let a user save the to-buy items of any list they belong to as a private named template (trimmed, 1–60 characters; `409` when nothing to buy; works when archived), list their own templates (`GET /api/templates`), use one in a list (`POST /api/lists/{id}/templates/{template_id}/use`, merge rule, items not urgent, `409` when archived) and delete one (`DELETE /api/templates/{id}`, `204`); another user's template returns `404`.
- **FR-022**: System MUST record an activity entry for every successful state change listed in US-20 with its exact `action` and `subject`, expose the newest 50 via `GET /api/lists/{id}/activity` (newest first, readable also when archived, `403` for non-members), and add no entry for refused or no-op requests.
- **FR-023**: The UI MUST implement every label, button text and list name exactly as written in the stories ("Your name", "Start", "List title", "Create list", "List ID", "Join list", "My lists", "Open", "Item name", "Quantity", "Note", "Add", "To buy", "Increase quantity", "Decrease quantity", "Delete", "Bought", "Finish shopping", "History", "Add all again", "Category", "Show category", "All categories", "Price", "Total:", "Budget", "Save budget", "Over budget", "Members", "Remove", "Leave list", "New title", "Rename", "Make shopper", "Often bought", "Add to list", "Archived lists", "Archive list", "Restore list", "This list is archived.", "Make helper", "Make member", "Unit", "Not available", "Back to list", "Comments", "Comment", "Send", "Recently deleted", "Restore", "Template name", "Save as template", "Templates", "Use", "Delete template", "Urgent", "Mark as urgent", "Not urgent", "Activity"), keep the token in `localStorage` under `shopping_token`, and update without a full page reload.
- **FR-024**: All data MUST persist across server restarts.

### Key Entities

- **User**: A person identified by a name (1–40 characters, trimmed) and a secret access token; no passwords.
- **List**: A shared shopping list with a random unguessable string ID, a title (1–60), a shopper (owner), a budget (nullable, cents), an archived flag, and creation order.
- **Membership**: The link between a user and a list, with a role (`shopper`, `helper`, `member`); order matters (shopper first, members in joining order).
- **Item**: A request in a list: name, quantity (1–99), unit, category, price (nullable cents), note (nullable), urgent flag, bought flag, unavailable flag, author, creation time, comment count.
- **DeletedItem**: An item removed from a list, kept with a deletion time until restored or merged away; keeps its comments.
- **Comment**: A discussion message on an item: text (1–300, trimmed), author, creation time.
- **Trip**: A finished shopping trip: finish time, total in cents, and a snapshot of its items (name, quantity, unit, note, author name, category, price, comments at that time).
- **Template**: A private named snapshot of a list's to-buy items (name, quantity, unit, note, category, price) belonging to one user.
- **ActivityEntry**: One recorded action in a list: time, acting user's name, action code and optional subject.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A new family can go from "no account" to a shared list with items added by at least two people in under 5 minutes using only the page, with no reloads required.
- **SC-002**: 100% of the acceptance criteria US-01.1 through US-20.7 are met by the delivered behavior.
- **SC-003**: After a server restart, 100% of lists, items, trips, templates, comments and activity entries are still present and unchanged.
- **SC-004**: A shopper can re-add a whole past trip to a list in one click, and a repeated request for the same item always ends as a single line in "To buy" — no duplicate lines for the same author, name and unit.
- **SC-005**: Over budget is signalled on the page whenever the summed price of the list's priced items exceeds the set budget, visible after a page reload.
- **SC-006**: A deleted item can be restored by its author in one click, with its comments, unless it was merged into an existing line.
- **SC-007**: The activity log answers "who did what" for the last 50 changes in a list, newest first, and never records a refused or no-op request.
- **SC-008**: A member who is removed or leaves can no longer see the list, and rejoining with the list ID restores their access.

## Assumptions

- The stories are the source of truth (constitution principle I); where the template asks to hide implementation details, the story texts win: API paths, status codes, JSON field names and UI labels are specified exactly.
- The feature is delivered as the whole of US-01..US-20 at once, on top of the existing project (`app/` FastAPI backend, `static/` frontend); nothing is assumed to be already implemented beyond the project skeleton, because the current `app/` and `static/` folders are empty.
- Timestamps are ISO 8601 UTC strings; "newest first" and creation order are well defined by insertion order.
- Money is stored in cents; the UI converts (two decimals, dot).
- The "Often bought" grouping in US-14 groups by name and unit together (US-14.4); the alphabetical unit tie-break applies only to entries equal in everything else.
- "Merged into an urgent item, they leave it urgent" (US-19) means the merged result is urgent if either side was (US-19.2, US-19.3); trip and template items themselves start not urgent.
- A user can belong to multiple lists; templates are global to the user and usable in any list they belong to.
- Single-instance deployment with one SQLite database file (`SHOPPING_DB`), per the contract; no concurrency or multi-node requirements.
- No authentication beyond the bearer token; no passwords, no account recovery.
- Browsers used are modern evergreen browsers with `localStorage` support.
