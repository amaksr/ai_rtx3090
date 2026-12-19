# Feature Specification: Family Shopping List (US-01..US-20)

**Feature Branch**: `master` (no feature branch was created; the git extension hook is not configured)

**Created**: 2026-12-19

**Status**: Draft — validated against `checklists/requirements.md`

**Input**: User description: "US-92 Family shopping list: US-01..US-20. This story is US-01..US-20 in one story: build all of its parts together, in one go. Source files: `stories/US-92.md` and `stories/CONTRACT.md`."

Per the project constitution, `stories/CONTRACT.md` and `stories/US-92.md` are the source of truth: every API path, HTTP status code, JSON field name and UI label in this specification is copied from the stories exactly as written. Where a template instruction conflicts with a story, the story wins.

## User Scenarios & Testing *(mandatory)*

This feature delivers the complete family shopping list: shared lists identified by an unguessable ID, item requests with quantity, unit, note, category, price, urgency and comments, a shopping workflow (bought, not available, finish trip), trip history with re-adding and often-bought statistics, list administration (members, roles, handover, rename, archive), recovery of deleted items, per-user templates, and an activity log.

The 20 original stories (US-01..US-20) are kept as independently testable user stories and grouped into priority tiers. US-92 asks for all parts to be built together in one go, so the tiers order the verification effort and emphasize value rather than split the delivery. Each story keeps its original ID so that its acceptance criteria (US-XX.Y) stay traceable to `stories/US-92.md`.

### Priority tiers

- **P1 — Core shopping loop**: create and share a list, add items, manage own items, tick items off, finish the trip (US-01..US-05).
- **P2 — Family management and trust**: duplicate merging, members and roles, handover, archive, not-available marking, recovery of deleted items, activity log (US-06, US-09, US-10, US-12, US-13, US-15, US-17, US-20).
- **P3 — Planning aids and conveniences**: categories, prices and budget, often bought, units, comments, templates, urgent items (US-07, US-08, US-11, US-14, US-16, US-18, US-19).

Later stories extend the behavior defined earlier: categories (US-07) and units (US-14) refine the merge rule (US-06), unavailable marking (US-15) refines the summary (US-08) and trip finishing (US-05), helpers (US-13) extend the shopper's rights (US-04, US-05), and restore (US-17), templates (US-18) and urgent items (US-19) all reuse the merge rule.

---

### User Story 1 — Users and shared lists (US-01) (Priority: P1)

As a shopper, I want to create a shopping list and share its ID with my family, so that only they can add requests to it.

**Why this priority**: Without users and shared lists there is nothing to shop for; every other story builds on a list with an owner and members.

**Independent Test**: Register a user, create a list, join it with a second user and verify both users see the list with the correct members; the sign-in flow works end to end in the page.

**API contract** (US-01):

- `POST /api/users` with `{"name": string}` returns `201` and `{"id": int, "name": string, "token": string}`. It needs no token. The name is trimmed and must be 1 to 40 characters. The token is random and at least 16 characters long.
- `GET /api/me` returns `200` and `{"id": int, "name": string}` of the current user.
- `POST /api/lists` with `{"title": string}` creates a list whose shopper is the current user and returns `201` and the list. The title is trimmed and must be 1 to 60 characters.
- List: `{"id": string, "title": string, "owner_id": int, "owner_name": string}`. The list id is random, URL-safe and at least 8 characters long, so that it cannot be guessed.
- `GET /api/lists` returns `200` and the lists the current user owns or has joined, in creation order.
- `POST /api/lists/{id}/join` makes the current user a member and returns `200` and the list. Joining again, or joining your own list, also returns `200` and changes nothing.
- `GET /api/lists/{id}` returns `200` and the list with `"members": [{"id": int, "name": string}]`: everyone in the list, the shopper first, then members in joining order.

**UI contract** (US-01):

- Without a token the page shows a text field "Your name" and a button "Start". "Start" registers the user and saves the token.
- Signed-in users see their name, a text field "List title" with a button "Create list", a text field "List ID" with a button "Join list", and a list named "My lists" with one list item per list: its title and a button "Open".
- "Open" shows the list: its title as a heading and its ID as text, so that the shopper can copy it.

**Acceptance scenarios** (US-01):

- **US-01.1** `POST /api/users` returns `201` with `id`, trimmed `name` and `token`; a missing or empty name, or one longer than 40 characters, returns `422`.
- **US-01.2** `GET /api/me` and `GET /api/lists` without a token or with a wrong token return `401`; with a valid token `GET /api/me` returns the user.
- **US-01.3** `POST /api/lists` returns `201` with a string `id` of at least 8 characters, the trimmed title and the current user as owner; two lists get different ids; an empty title or one longer than 60 characters returns `422`.
- **US-01.4** `GET /api/lists` returns only the lists the user owns or has joined.
- **US-01.5** After Bob joins Anna's list, it is in Bob's `GET /api/lists` and its `members` are Anna and Bob, even if Bob joins twice; joining an unknown id returns `404`; a user who has not joined gets `403` from `GET /api/lists/{id}`.
- **US-01.6** A new visitor enters a name, clicks "Start", creates a list and sees it in "My lists"; opening it shows the title and the list ID; after a page reload the user is still signed in and the list is still there.
- **US-01.7** A signed-in user enters a list ID, clicks "Join list" and sees the list in "My lists".

---

### User Story 2 — Items in a list (US-02) (Priority: P1)

As a family member, I want to add what I need to the shared list, with quantity and a note, so that the shopper knows what to buy and for whom.

**Why this priority**: Items are the content of the list; without them the shared list has no purpose.

**Independent Test**: Two users add items to one list with quantities and notes, then read the list back in creation order with author names; the add form resets after adding.

**API contract** (US-02):

- `GET /api/lists/{id}/items` returns `200` and all items of the list, from every author, in creation order.
- `POST /api/lists/{id}/items` with `{"name": string, "quantity": int, "note": string}` adds an item by the current user and returns `201` and the item. `quantity` and `note` are optional.
- Item: `{"id": int, "name": string, "quantity": int, "note": string | null, "author_id": int, "author_name": string, "created_at": string}`.
- `name` is trimmed and must be 1 to 100 characters. `quantity` is an integer from 1 to 99, default 1. `note` is up to 200 characters, default `null`.
- Only the shopper and members of the list may read and add items.

**UI contract** (US-02):

- An open list shows a text field "Item name", a number field "Quantity" (default 1), a text field "Note" and a button "Add".
- Inside an open list, the page shows the items under the fixed heading "To buy", which is not the title of the user's list. It is a list element with the accessible name "To buy", with one list item per item, showing the name, the author's name and the note, if any. The name is shown as `Milk (3)` when the quantity is greater than 1, and as `Milk` when it is 1.
- After "Add" the new item appears, "Item name" and "Note" are cleared and "Quantity" goes back to 1.

**Acceptance scenarios** (US-02):

- **US-02.1** A member adds an item: `201`, quantity 1, note `null`, the member as author; an item added with quantity 3 and a note returns them.
- **US-02.2** The name is trimmed; a missing, empty or too long name, quantity 0, 100, 1.5 or "abc", or a note longer than 200 characters, returns `422`.
- **US-02.3** `GET /api/lists/{id}/items` returns the items of the shopper and of members in creation order, with author names.
- **US-02.4** A user who has not joined the list gets `403` when reading or adding items; items of another list are not shown; an unknown list returns `404`.
- **US-02.5** Items survive a server restart.
- **US-02.6** Opening a list shows `Milk (3)` with its note and author name; an item with quantity 1 is shown without `(1)`.
- **US-02.7** Adding an item in the form shows it with the user's name, without a page reload, and resets the fields.

---
### User Story 3 — Edit and delete your own items (US-03) (Priority: P1)

As a family member, I want to change the quantity of my requests or remove them, without anyone else being able to touch them.

**Why this priority**: People mistype quantities and change their minds; ownership protection is part of the trust model of the shared list.

**Independent Test**: The author changes and deletes their own item; the shopper and another member are refused with `403` and the item stays unchanged.

**API contract** (US-03):

- `PATCH /api/items/{id}` with any of `"name"`, `"quantity"`, `"note"` returns `200` and the updated item. Fields not in the body stay unchanged. `"note": null` clears the note. Validation is the same as in US-02.
- `DELETE /api/items/{id}` returns `204`.
- Only the author of the item may change or delete it. Anyone else, the shopper included, gets `403`.
- An unknown item id returns `404`.

**UI contract** (US-03):

- The user's own items in "To buy" have buttons "Increase quantity", "Decrease quantity" and "Delete". "Decrease quantity" is disabled when the quantity is 1.
- Items of other people have none of these buttons.

**Acceptance scenarios** (US-03):

- **US-03.1** The author changes the quantity to 5: `200`, the name is unchanged; a new name is trimmed; an empty name or quantity 0 returns `422`.
- **US-03.2** The author deletes an item: `204`, and it is gone from the list.
- **US-03.3** The shopper or another member gets `403` when changing or deleting someone else's item, and the item stays as it was.
- **US-03.4** `PATCH` and `DELETE` with an unknown id return `404`.
- **US-03.5** "Increase quantity" on `Milk` shows `Milk (2)`, "Decrease quantity" brings back `Milk`; "Decrease quantity" is disabled at 1; the change survives a page reload.
- **US-03.6** "Delete" removes the item from "To buy"; it is still gone after a page reload.
- **US-03.7** Items of other people have no "Increase quantity", "Decrease quantity" or "Delete" buttons.

---

### User Story 4 — The shopper marks items as bought (US-04) (Priority: P1)

As the shopper, I want to tick items off in the shop, so that the family sees what is already bought.

**Why this priority**: Ticking items off is the core of shopping with the list; it separates what is done from what is still open.

**Independent Test**: The shopper marks a member's item as bought and unmarks it again; the item moves between "To buy" and "Bought"; a member is refused with `403` and sees no checkboxes.

**API contract** (US-04):

- Items also contain `"bought": bool`, `false` for new items.
- `PUT /api/items/{id}/bought` with `{"bought": bool}` sets the flag and returns `200` and the item. Only the shopper of the item's list may do this, for any item in it; anyone else gets `403`.

**UI contract** (US-04):

- For the shopper, each item has a checkbox. Checking it moves the item from "To buy" to a second list named "Bought"; unchecking moves it back.
- Members see the "Bought" list too, but no checkboxes.

**Acceptance scenarios** (US-04):

- **US-04.1** A new item has `bought` `false`.
- **US-04.2** The shopper marks a member's item as bought: `200` and `bought` `true`, also in the list; `{"bought": false}` reverts it.
- **US-04.3** A member gets `403`; `{"bought": "maybe"}` returns `422`; an unknown item id returns `404`.
- **US-04.4** The shopper checks an item, and it moves from "To buy" to "Bought"; this survives a page reload.
- **US-04.5** The shopper unchecks an item in "Bought", and it moves back to "To buy".
- **US-04.6** A member sees no checkboxes, and sees an item the shopper bought in "Bought".

---

### User Story 5 — Finish a shopping trip (US-05) (Priority: P1)

As the shopper, I want to finish the trip when I leave the shop, so that bought items leave the list and the family can see what was bought.

**Why this priority**: Finishing the trip closes the shopping loop and creates the history that later stories (re-add, often bought, templates context) rely on.

**Independent Test**: With bought and unbought items, finish the trip and verify the bought items are gone from the list, the trip is recorded and shown in "History", and an empty "Bought" list refuses to finish with `409`.

**API contract** (US-05):

- `POST /api/lists/{id}/trips` finishes a trip: every bought item of the list becomes an item of a new trip and is removed from the list; items that are not bought stay. Returns `201` and the trip. Only the shopper may do this; members get `403`.
- If no item is bought, it returns `409` and changes nothing.
- `GET /api/lists/{id}/trips` returns `200` and all trips of the list, newest first. The shopper and members may read it.
- Trip: `{"id": int, "finished_at": string, "items": [{"name": string, "quantity": int, "note": string | null, "author_name": string}]}`.

**UI contract** (US-05):

- The shopper sees a button "Finish shopping", disabled while "Bought" is empty. Members do not see it.
- Everyone in the list sees a list named "History" with one list item per trip, newest first. Each shows the UTC date of `finished_at` as `YYYY-MM-DD` and the number of items as "1 item" or "N items".
- After "Finish shopping", "Bought" is empty and the new trip is at the top of "History", without a page reload.

**Acceptance scenarios** (US-05):

- **US-05.1** With two bought items and one not bought, the shopper finishes the trip: `201` with the two items; the list then has only the item that was not bought.
- **US-05.2** With no bought items, finishing returns `409` and no trip appears.
- **US-05.3** A member gets `403` when finishing but can read the trips; a user who has not joined gets `403` for both.
- **US-05.4** Trips are returned newest first; trip items keep quantity, note and author name.
- **US-05.5** For the shopper "Finish shopping" is disabled while nothing is bought and enabled after an item is checked; a member does not see the button.
- **US-05.6** After "Finish shopping", "Bought" is empty and the first item of "History" shows the date and "2 items"; this survives a page reload.

---
### User Story 6 — Merge duplicates and re-add from history (US-06) (Priority: P2)

As a family member, I want my repeated request to become one line, and to put a past trip back on the list in one click, so that weekly shopping is quick to plan.

**Why this priority**: Merging keeps the list readable for weekly reuse, but the list is fully usable without it; it sharpens an existing flow.

**Independent Test**: Add the same name twice as the same author and verify one line with the summed quantity (`200`, cap 99), that other authors' and bought items never merge, and that a trip can be re-added with the merge rule.

**API contract** (US-06):

- `POST /api/lists/{id}/items` with a name equal to an item that is not bought, in the same list and by the same author (case-insensitive, after trimming), does not create a new item. It adds the requested quantity to that item (at most 99) and returns `200` and the item; its note stays unchanged.
- Items of other authors and bought items are never merged: the same name creates a new item with `201`.
- `POST /api/trips/{id}/readd` adds every item of the trip to its list as items of the current user, with the same merge rule and the trip item's quantity and note. Returns `200` and all items of the list, as `GET /api/lists/{id}/items` does. The shopper and members may do this; others get `403`. An unknown trip id returns `404`.

**UI contract** (US-06):

- Adding a name the user already has in "To buy" updates that line instead of adding a second one.
- Each item in "History" has a button "Add all again". It puts the trip's items into "To buy" without a page reload.

**Acceptance scenarios** (US-06):

- **US-06.1** "Milk" with quantity 2, then "  milk " with quantity 3 by the same user: the second request returns `200` with the same id and quantity 5; the list has one Milk.
- **US-06.2** Merging quantity 98 and 5 gives 99.
- **US-06.3** If the user's Milk is bought, or Milk was added by someone else, adding Milk returns `201` and a new item.
- **US-06.4** A trip with Milk ×2 and Eggs ×1 is re-added by a member who has Milk ×1 in the list: the member then has Milk ×3 and Eggs ×1; an unknown trip returns `404`; a user who has not joined gets `403`.
- **US-06.5** Adding "milk" in the form while the user's "Milk" is in "To buy" leaves one line, showing `Milk (2)`.
- **US-06.6** "Add all again" in "History" puts the trip's items into "To buy".

---

### User Story 7 — Members and list title (US-09) (Priority: P2)

As the shopper, I want to rename the list and remove people from it, and as a member I want to leave a list, so that the list stays with the people who use it.

**Why this priority**: Families change; the shopper must be able to keep the list tidy and members must be able to free themselves, while their items stay on the list.

**Independent Test**: Rename the list, remove a member and verify the removed user loses access but keeps their items with their name; let a member leave and verify they can join again.

**API contract** (US-09):

- `PATCH /api/lists/{id}` also accepts `"title"`, with the same rules as when creating a list. Only the shopper may change it; members get `403`.
- `DELETE /api/lists/{id}/members/{user_id}`: the shopper removes a member and gets `204`. If the user is not a member of the list, the response is `404`; the shopper cannot be removed this way. Members get `403`.
- `POST /api/lists/{id}/leave`: a member leaves the list and gets `204`. The shopper gets `409`, as a list cannot stay without a shopper.
- A user who was removed or left loses access to the list (`403`), and the list is no longer in their `GET /api/lists`. Their items stay in the list with their name. They may join again with the list ID.

**UI contract** (US-09):

- The open list shows a list named "Members" with one list item per person in the list, in the order of `members` (US-01), each with the person's name.
- For the shopper, every member in "Members" except the shopper has a button "Remove".
- Members see a button "Leave list". After it, the list closes and is no longer in "My lists".
- The shopper sees a text field "New title" with a button "Rename". After it, the heading and "My lists" show the new title.

**Acceptance scenarios** (US-09):

- **US-09.1** The shopper renames the list: `200` with the trimmed title, also in `GET /api/lists/{id}`; a member gets `403`; an empty title returns `422`.
- **US-09.2** The shopper removes Bob: `204`; Bob then gets `403` for the list and its items, the list is not in Bob's lists, and Bob's items are still in the list with Bob's name.
- **US-09.3** Bob leaves: `204`, and Bob is no longer in `members`; the shopper gets `409` when leaving; removing a user who is not a member returns `404`; a member gets `403` when removing someone.
- **US-09.4** A user who was removed joins again with the list ID and can read the items.
- **US-09.5** The shopper sees Anna and Bob in "Members", clicks "Remove" next to Bob, and Bob disappears from "Members".
- **US-09.6** Bob clicks "Leave list", and the list is gone from Bob's "My lists", also after a page reload.
- **US-09.7** The shopper enters "Weekend" in "New title" and clicks "Rename": the heading and "My lists" show "Weekend".

---
### User Story 8 — Hand over the shopper role (US-10) (Priority: P2)

As the shopper, I want to hand the list over to a family member, so that someone else can do the shopping this week.

**Why this priority**: Shopping duty rotates in families; a handover keeps the list working when the regular shopper is busy, and helpers (US-13) build on it.

**Independent Test**: Hand the list over to a member, verify the new owner's rights (bought, finish trip, budget, rename, remove) and that the former shopper becomes a member placed last, keeping their items and `bought` flags.

**API contract** (US-10):

- `PUT /api/lists/{id}/owner` with `{"user_id": int}`: the shopper makes a member the new shopper and gets `200` and the list. The former shopper becomes a member and comes last in `members`, as if they had just joined.
- If `user_id` is not a member of the list, the response is `422`. Only the shopper may do this; members get `403`.
- Everything only the shopper may do moves to the new shopper: marking items as bought, finishing trips, the budget, renaming the list and removing members. Items keep their authors and their `bought` flag.

**UI contract** (US-10):

- In "Members" the shopper is shown as `Anna (shopper)`.
- For the shopper, every member in "Members" also has a button "Make shopper". After it, the page shows the list as a member sees it: no checkboxes, no "Finish shopping", and the button "Leave list".

**Acceptance scenarios** (US-10):

- **US-10.1** Anna hands the list over to Bob: `200` with `owner_id` of Bob; `members` are Bob, then Carl, then Anna.
- **US-10.2** After the handover Anna gets `403` when marking an item as bought and when finishing a trip, and Bob can do both; Anna's items keep their author.
- **US-10.3** Handing over to a user who is not a member returns `422`; a member gets `403`; an unknown list returns `404`.
- **US-10.4** "Members" shows `Anna (shopper)` first and Bob without "(shopper)".
- **US-10.5** Anna clicks "Make shopper" next to Bob: her page shows no checkboxes and no "Finish shopping", but shows "Leave list"; Bob, opening the list, sees "Finish shopping".

---

### User Story 9 — Archive a list (US-12) (Priority: P2)

As the shopper, I want to archive a list we no longer use, so that it leaves my lists but its history is kept.

**Why this priority**: Old lists clutter "My lists"; archiving tidies the overview without losing history, and defines the read-only behavior other writes must respect.

**Independent Test**: Archive a list and verify every write is refused with `409` while all reads still work; restore it and verify writes work again; check the list moves between "My lists" and "Archived lists".

**API contract** (US-12):

- Lists also contain `"archived": bool`, `false` for new lists. `PATCH /api/lists/{id}` also accepts `"archived"`. Only the shopper may change it; members get `403`.
- An archived list is read-only. Adding, changing and deleting items, marking items as bought, finishing a trip, "Add all again" from its trips and joining the list return `409` and change nothing. Reading the list, its items, trips, summary and often bought items works as before.
- Setting `"archived": false` restores the list, and everything works again.
- `GET /api/lists` still returns archived lists.

**UI contract** (US-12):

- "My lists" shows only lists that are not archived. Archived lists are in a list named "Archived lists", also with a button "Open".
- The shopper of an open list sees a button "Archive list", or "Restore list" if it is archived. After it, the list moves between "My lists" and "Archived lists" without a page reload.
- An open archived list shows the text "This list is archived." It has no "Item name" field, no checkboxes, no buttons on items, in "History" or in "Often bought", and no "Finish shopping".

**Acceptance scenarios** (US-12):

- **US-12.1** A new list has `archived` `false`; the shopper archives it: `200` with `archived` `true`; a member gets `403`; `"archived": "yes"` returns `422`.
- **US-12.2** In an archived list, adding, changing and deleting an item, marking it as bought, finishing a trip, re-adding a trip and joining return `409`; the items and trips can still be read.
- **US-12.3** After the list is restored, adding an item returns `201` again.
- **US-12.4** The shopper clicks "Archive list": the list leaves "My lists" and appears in "Archived lists".
- **US-12.5** Opening the archived list shows "This list is archived.", no "Item name" field and no "Increase quantity" button on an item; "Restore list" moves the list back to "My lists".

---
### User Story 10 — Helpers (US-13) (Priority: P2)

As the shopper, I want to make a family member my helper, so that we can split up in the shop and both tick items off.

**Why this priority**: Two shoppers halve the shopping time on big lists; helpers extend the rights defined in US-04 and US-05 without giving away list administration.

**Independent Test**: Make a member a helper and verify they can mark any item bought and finish trips but get `403` for every shopper-only action; demote them and verify the rights are gone; check roles after a handover and after re-joining.

**API contract** (US-13):

- Every entry of `members` also contains `"role"`: `"shopper"`, `"helper"` or `"member"`. Whoever joins a list is a `"member"`.
- `PUT /api/lists/{id}/members/{user_id}/role` with `{"role": "helper"}` or `{"role": "member"}` changes the role and returns `200` and the list with `members`. Any other role returns `422`. Only the shopper may do this; everyone else gets `403`. If the user is not in the list, or is its shopper, the response is `404`.
- From now on helpers, like the shopper, may mark any item of the list as bought (US-04) and finish trips (US-05). Everything else only the shopper may do stays with the shopper, and helpers change and delete only their own items.
- After a handover (US-10) the new shopper has the role `"shopper"`, and the former shopper is a `"member"`. A helper who leaves or is removed and joins again is a `"member"`.

**UI contract** (US-13):

- In "Members" a helper is shown as `Bob (helper)`.
- For the shopper, every member in "Members" also has a button "Make helper", or "Make member" if the person is a helper.
- Helpers see the checkboxes and "Finish shopping" as the shopper does. They see no other controls of the shopper, and like members they see "Leave list".

**Acceptance scenarios** (US-13):

- **US-13.1** Anna's role is `shopper` and Bob's is `member`; the shopper makes Bob a `helper` and back a `member`, each time `200` with the new role in `members`; role `shopper` returns `422`, a user who is not in the list `404`, and a member who tries it gets `403`.
- **US-13.2** A helper marks someone else's item as bought and finishes the trip; once a `member` again, the same person gets `403` for both.
- **US-13.3** A helper gets `403` when setting the budget, renaming or archiving the list, removing a member, handing the list over, and changing or deleting someone else's item.
- **US-13.4** Anna hands the list over to her helper Bob: Bob is `shopper`, Anna is `member` and gets `403` when marking an item as bought. A helper who was removed and joins again is a `member`.
- **US-13.5** The shopper clicks "Make helper" next to Bob: "Members" shows `Bob (helper)` and the button "Make member"; clicking that shows Bob without "(helper)".
- **US-13.6** A helper checks an item, and it moves to "Bought"; the helper clicks "Finish shopping", and the trip is in "History". The helper sees no "Budget" field.

---

### User Story 11 — Not available (US-15) (Priority: P2)

As the shopper, I want to note that the shop does not have an item, so that the family knows I looked for it and it stays on the list for the next trip.

**Why this priority**: Missing items are the most common shop surprise; recording them prevents duplicate requests and lost information, and they interact with the summary, merging and trip finishing.

**Independent Test**: Mark an item unavailable and verify it leaves "To buy" for "Not available", is excluded from the summary and is never merged into; verify the bought/unavailable mutual exclusion and that finishing a trip resets `unavailable` for items that stay.

**API contract** (US-15):

- Items also contain `"unavailable": bool`, `false` for new items. `PUT /api/items/{id}/unavailable` with `{"unavailable": bool}` sets it and returns `200` and the item. The shopper and helpers may do this for any item of the list; members get `403`. An archived list returns `409`.
- An item is never bought and unavailable at once: marking it as unavailable sets `bought` to `false`, and marking it as bought sets `unavailable` to `false`.
- Unavailable items do not count in the summary (US-08): not in `to_buy`, `bought` or `unpriced`.
- A new request is never merged into an unavailable item; it creates a new item with `201`.
- Finishing a trip (US-05) sets `unavailable` to `false` for all items that stay in the list, so that they are to be bought again. If the trip is refused with `409`, nothing changes.

**UI contract** (US-15):

- Unavailable items are in a list named "Not available" and not in "To buy". Everyone in the list sees it.
- For the shopper and helpers, every item in "To buy" has a button "Not available", and every item in "Not available" has a button "Back to list". Items in "Not available" have no checkbox and no other buttons.

**Acceptance scenarios** (US-15):

- **US-15.1** A new item has `unavailable` `false`; the shopper sets it, a helper clears it: `200` each time; a member gets `403`, `{"unavailable": "maybe"}` returns `422`, an unknown item id `404`.
- **US-15.2** Marking a bought item as unavailable makes `bought` `false`; marking it as bought again makes `unavailable` `false`.
- **US-15.3** With Milk ×2 at 125 to buy, Bread at 200 unavailable and Eggs without a price unavailable, the summary has `to_buy` 250, `bought` 0, `unpriced` 0.
- **US-15.4** While Bob's Milk is unavailable, Bob's new request for Milk returns `201`. After a trip with another item is finished, all items left in the list have `unavailable` `false`.
- **US-15.5** The shopper clicks "Not available" on Milk: it moves from "To buy" to "Not available"; "Back to list" moves it back.
- **US-15.6** A member sees Milk in "Not available" without a button "Back to list". After the shopper clicks "Finish shopping", Milk is in the shopper's "To buy" again, without a page reload.

---
### User Story 12 — Restore deleted items (US-17) (Priority: P2)

As a family member, I want to get back an item I deleted by mistake, so that I do not have to enter it again.

**Why this priority**: Deletion is destructive; a recovery path removes the fear of clicking "Delete" and keeps comments that were attached to the item.

**Independent Test**: Delete an item, find it in "Recently deleted", restore it (or merge it into an identical open item) and verify its fields, comments and the list state; verify only the author can restore.

**API contract** (US-17):

- `DELETE /api/items/{id}` works as before, but the item can be restored. A deleted item is no longer an item of the list: it is not in the list's items, in the summary or in a trip, nothing is merged into it, and every request to it except restoring returns `404`.
- `GET /api/lists/{id}/deleted` returns `200` and the deleted items of the list, the last deleted first. They have the fields of an item and `"deleted_at": string`. The shopper and everyone in the list may read it.
- `POST /api/items/{id}/restore` puts a deleted item back with everything it had, its comments included, but with `bought` and `unavailable` `false`. It returns `200` and the item.
- If the author already has an item to buy with the same name and unit, the restored quantity is added to that item by the merge rule (US-06, US-14), and the response is `200` and that item. The deleted item and its comments are then gone for good.
- Only the author may restore an item; everyone else gets `403`. An id that is unknown or not deleted returns `404`. An archived list returns `409`.

**UI contract** (US-17):

- The open list shows a list named "Recently deleted" with one list item per deleted item, the last deleted first: name with quantity, and the author's name. Everyone in the list sees it.
- The user's own items in it have a button "Restore". It puts the item back without a page reload. An archived list has no "Restore" buttons.

**Acceptance scenarios** (US-17):

- **US-17.1** Bob deletes Milk and then Bread: both are in `deleted`, Bread first, and neither is in the items or counted in the summary.
- **US-17.2** Changing a deleted item, marking it as bought, commenting on it and deleting it again return `404`.
- **US-17.3** Bob restores Milk: `200` with the same id, quantity, unit, category, price and number of comments; it is in the items again and no longer in `deleted`.
- **US-17.4** Bob deletes Milk ×2, adds Milk ×3 and restores the first one: the response is the second item with quantity 5, the list has one Milk, and `deleted` is empty.
- **US-17.5** The shopper gets `403` when restoring Bob's item; restoring an item that is not deleted returns `404`; in an archived list Bob gets `409`.
- **US-17.6** The user clicks "Delete" on Milk: it is in "Recently deleted"; "Restore" moves it back to "To buy". Items of other people in "Recently deleted" have no button "Restore".

---

### User Story 13 — Activity (US-20) (Priority: P2)

As a family member, I want to see who did what in the list, so that nobody has to ask who removed the milk.

**Why this priority**: Shared lists raise questions ("who removed the milk?"); the activity log answers them after the fact and makes every change transparent, but the list works without it.

**Independent Test**: Perform each logged action and verify exactly one entry with the right actor, action and subject; verify refused and no-change requests add nothing, the log is capped at the last 50 entries newest first, and "Activity" updates on the page without a reload.

**API contract** (US-20):

- `GET /api/lists/{id}/activity` returns `200` and the last 50 entries of the list, newest first: `{"id": int, "at": string, "user_name": string, "action": string, "subject": string | null}`. `user_name` is the person who did it. The shopper and everyone in the list may read it, also in an archived list; others get `403`.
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

**UI contract** (US-20):

- The open list shows a list named "Activity" with one list item per entry, newest first, as `Bob: added Milk`: the person, a colon, the text of the action and, if there is one, the subject.
- Texts of the actions, in the order of the table: "added", "deleted", "restored", "bought", "not bought", "not available", "available again", "finished a trip", "added a trip again", "used template", "joined", "left", "removed", "made shopper", "renamed the list to", "archived the list", "restored the list".
- After any action on the page "Activity" is up to date without a page reload.

**Acceptance scenarios** (US-20):

- **US-20.1** Bob adds Milk, adds it again, deletes it and restores it: newest first, the entries are `item_restored`, `item_deleted`, `item_added`, `item_added`, each with Bob and Milk.
- **US-20.2** Marking an item as bought, as unavailable and as available again, then as bought and as not bought adds one entry each; repeating the last request adds nothing.
- **US-20.3** Carl joins twice and leaves, Anna removes Bob and, after Bob has joined again, hands the list over to Bob: `member_joined` once for each joining, `member_left` by Carl, `member_removed` by Anna with subject Bob, `shopper_changed` by Anna with subject Bob.
- **US-20.4** Finishing a trip with Milk and Eggs, re-adding it, using the template "Weekly", renaming, archiving and restoring the list add exactly one entry each, with the subjects from the table.
- **US-20.5** Refused requests (`403`, `409`, `422`) add no entry; a user who has not joined gets `403` from the activity; in an archived list it can be read.
- **US-20.6** After 55 added items the activity has 50 entries, the last added item first.
- **US-20.7** Bob adds Milk in the form: the first line of "Activity" is `Bob: added Milk`; after "Delete" on Milk it is `Bob: deleted Milk`, without a page reload.

---
### User Story 14 — Categories (US-07) (Priority: P3)

As the shopper, I want every item to have a category and to see one category at a time, so that I can walk the shop aisle by aisle.

**Why this priority**: Categories make big lists walkable aisle by aisle, but the list is fully usable without them; they refine display, merging and trips.

**Independent Test**: Add items with different categories, filter "To buy" by category, and verify the filter, the defaults (`Other`), the validation (`422` for wrong case or unknown values) and that a merge keeps the existing category.

**API contract** (US-07):

- Items also contain `"category": string`, one of `"Produce"`, `"Dairy"`, `"Bakery"`, `"Meat"`, `"Household"`, `"Other"`. Any other value, including another case, returns `422`.
- `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept `category`. A new item without it gets `"Other"`.
- When a new request is merged into an existing item (US-06), the existing item keeps its category.
- Trip items also contain `category`. "Add all again" (`POST /api/trips/{id}/readd`) adds items with the trip item's category.

**UI contract** (US-07):

- The add form has a select "Category" with the six categories in the order above, "Other" selected by default. After "Add" it goes back to "Other".
- Every item in "To buy" and "Bought" shows its category.
- Above "To buy" there is a select "Show category" with the option "All categories" first, then the six categories. Choosing a category leaves only items of that category in "To buy"; "All categories" shows all of them again. "Bought" always shows all bought items.

**Acceptance scenarios** (US-07):

- **US-07.1** A new item has category `Other`; an item added with `Dairy` returns it; `PATCH` changes it to `Bakery`; `Fish` or `dairy` returns `422` on adding and on changing.
- **US-07.2** Trip items keep their category, and re-adding a trip gives the items the same category.
- **US-07.3** Adding "Milk" with category `Dairy` to the user's "Milk" with category `Other` merges them; the item keeps category `Other`.
- **US-07.4** Adding "Milk" with category "Dairy" in the form shows "Dairy" in its line in "To buy", and "Category" goes back to "Other".
- **US-07.5** With Milk in Dairy and Bread in Bakery, choosing "Bakery" in "Show category" leaves only Bread in "To buy"; choosing "All categories" shows both again.

---

### User Story 15 — Prices and budget (US-08) (Priority: P3)

As the shopper, I want to note the expected price of items and set a budget for the list, so that I know before the shop whether the money is enough.

**Why this priority**: Money matters, but the shopping itself works without prices; the summary and budget awareness are a planning aid on top of the core loop.

**Independent Test**: Add priced items, check the summary numbers (including unpriced items), set a budget and verify `over_budget`; check the trip total keeps prices and the page shows `@ 1.25`, `Total: 2.50` and "Over budget".

**API contract** (US-08):

- Items also contain `"price": int | null`: the expected price of one unit in cents, from 0 to 100000. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept `price`; a new item without it gets `null`, and `"price": null` in `PATCH` clears it.
- Lists also contain `"budget": int | null` in cents, `null` for new lists. `PATCH /api/lists/{id}` with `{"budget": int | null}` sets or clears it and returns `200` and the list. The budget is from 1 to 10000000. Only the shopper may do this; members get `403`.
- `GET /api/lists/{id}/summary` returns `200` and `{"to_buy": int, "bought": int, "unpriced": int, "budget": int | null, "over_budget": bool}`. `to_buy` and `bought` are the sums of price × quantity of the items that are not bought and that are bought; items without a price count as 0. `unpriced` is the number of items in the list without a price. `over_budget` is `true` when there is a budget and `to_buy + bought` is greater than it. The shopper and members may read it.
- Trip items also contain `price`, and a trip also contains `"total": int`, the sum of price × quantity of its items.

**UI contract** (US-08):

- The add form has a number field "Price" for the price of one unit, in currency units with two decimals (`1.25` is 125 cents). It is empty by default, and empty means no price. After "Add" it is cleared.
- An item with a price shows it as `@ 1.25`.
- The open list shows the text `Total: 2.50`, the sum of `to_buy` and `bought`, always with two decimals and a dot.
- The shopper sees a number field "Budget" with a button "Save budget"; an empty field clears the budget. Members do not see them.
- If the list is over budget, the page shows the text "Over budget".

**Acceptance scenarios** (US-08):

- **US-08.1** A new item has price `null`; an item added with price 125 returns it; `PATCH` changes it and `"price": null` clears it; a price of -1, 100001, 1.5 or "abc" returns `422`.
- **US-08.2** With Milk ×2 at 125 not bought, Bread ×1 at 200 bought and Eggs without a price, the summary is `to_buy` 250, `bought` 200, `unpriced` 1, `budget` `null`, `over_budget` `false`.
- **US-08.3** The shopper sets a budget of 400: the list returns it and the summary has `over_budget` `true`; `null` clears it; a member gets `403`; a budget of 0 returns `422`.
- **US-08.4** Trip items keep their price, and the trip `total` is the sum of price × quantity.
- **US-08.5** Adding "Milk" with quantity 2 and price 1.25 in the form shows `@ 1.25` in its line and `Total: 2.50` on the page.
- **US-08.6** The shopper enters 2.00 in "Budget" and clicks "Save budget" with Milk ×2 at 1.25 in the list: the page shows "Over budget", also after a page reload; a member sees no "Budget" field.

---
### User Story 16 — Often bought (US-11) (Priority: P3)

As a family member, I want to see what we buy most often and put it on the list in one click, so that I do not forget the usual things.

**Why this priority**: A convenience built entirely on trip history; it saves typing for regular shops but nothing depends on it.

**Independent Test**: Create trips with repeated items and verify the entries, their order, the 5-entry cap, the newest spelling, and that "Add to list" uses the merge rule; verify "Often bought" updates after finishing a trip.

**API contract** (US-11):

- `GET /api/lists/{id}/frequent` returns `200` and at most 5 entries `{"name": string, "trips": int, "quantity": int}`, made from all trips of the list. Trip items are grouped by name, case-insensitively; `name` is spelled as in the newest trip that has it. `trips` is the number of trips with the name, `quantity` the total quantity in them.
- Entries are sorted by `trips`, most first; then by `quantity`, most first; then by name, alphabetically and case-insensitively.
- The shopper and members may read it.

**UI contract** (US-11):

- The open list shows a list named "Often bought" with one list item per entry, in that order, as `Milk: 3 trips` or `Milk: 1 trip`, and a button "Add to list".
- "Add to list" adds the item with quantity 1 for the current user, with the same merge rule as adding it in the form (US-06).
- After "Finish shopping", "Often bought" is updated without a page reload.

**Acceptance scenarios** (US-11):

- **US-11.1** With Milk in three trips (once spelled "milk"), Bread in two and Eggs in one, the entries are Milk, Bread, Eggs with their trip counts and total quantities; the newest trip's spelling is used.
- **US-11.2** At most 5 entries are returned; with equal trips the larger quantity comes first, and with equal quantities the name decides.
- **US-11.3** A list without trips returns an empty list; a user who has not joined gets `403`.
- **US-11.4** After two trips with Milk and one with Bread, "Often bought" shows `Milk: 2 trips` first and `Bread: 1 trip` second.
- **US-11.5** "Add to list" next to Milk adds Milk to "To buy"; clicking it again shows `Milk (2)` in one line.
- **US-11.6** After the shopper finishes a trip with Eggs, "Often bought" shows Eggs without a page reload.

---

### User Story 17 — Units (US-14) (Priority: P3)

As a family member, I want to ask for a kilogram of flour or two litres of milk, so that the shopper does not have to guess what the number means.

**Why this priority**: Units remove ambiguity for weighed and measured goods; they refine merging, trip items and often-bought grouping, but the default "pcs" keeps everything usable without them.

**Independent Test**: Add items in different units, verify a new item defaults to `pcs`, that merging requires the same unit, that trip items keep their unit, and the display rules (`Flour (1 kg)` vs `Milk (3)`).

**API contract** (US-14):

- Items also contain `"unit"`: `"pcs"`, `"kg"`, `"l"` or `"pack"`. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept it; a new item without it gets `"pcs"`. Any other value returns `422`.
- Items are merged (US-06) only if the unit is the same too. The same name with another unit creates a new item with `201`.
- Trip items also contain `unit`. Re-adding a trip uses the unit of the trip item, with the same merge rule.
- Often bought (US-11) groups trip items by name and unit, and its entries also contain `unit`. Entries that are equal in everything else are sorted by unit, alphabetically.

**UI contract** (US-14):

- The add form has a select "Unit" with the options "pcs", "kg", "l", "pack" in this order, "pcs" selected by default. After "Add" it goes back to "pcs".
- Items in "pcs" are shown as before: `Milk`, `Milk (3)`. Items in another unit always show quantity and unit: `Flour (1 kg)`, `Flour (2 kg)`. This applies wherever an item is shown with its quantity.
- In "Often bought" an entry in another unit than "pcs" is shown as `Flour, kg: 2 trips`. "Add to list" adds the item in the unit of the entry.

**Acceptance scenarios** (US-14):

- **US-14.1** A new item has unit `pcs`; an item added with `kg` returns it; `PATCH` changes it to `pack`; `g` or `KG` returns `422` on adding and on changing.
- **US-14.2** With Milk ×2 in `l`, adding Milk in `pcs` returns `201` and a second item; adding Milk ×3 in `l` returns `200` and quantity 5 of the first one.
- **US-14.3** Trip items keep their unit; re-adding a trip with Flour ×2 in `kg` to a list where the user has Flour ×1 in `kg` and Flour ×1 in `pcs` gives Flour ×3 in `kg` and leaves the other one at 1.
- **US-14.4** After two trips with Flour in `kg` and one with Flour in `pcs`, often bought has two entries for Flour: `kg` with 2 trips, then `pcs` with 1 trip.
- **US-14.5** Adding "Flour" with quantity 2 and unit "kg" in the form shows `Flour (2 kg)`, and "Unit" goes back to "pcs".
- **US-14.6** An item of 1 kg is shown as `Flour (1 kg)`, "Increase quantity" makes it `Flour (2 kg)`; in "Often bought" Flour from one earlier trip is `Flour, kg: 1 trip`, and "Add to list" adds it to the same line, which then shows `Flour (3 kg)`.

---
### User Story 18 — Comments on items (US-16) (Priority: P3)

As a family member, I want to discuss an item right in the list, so that the shopper can ask "which one?" and get an answer.

**Why this priority**: Clarification usually happens in chat anyway; keeping it on the item is a convenience, and the comments travel into trip records.

**Independent Test**: Comment on someone else's item, verify the comment count on the item, oldest-first ordering, the archived-list write refusal (`409`) and that finished trips keep the item's comments.

**API contract** (US-16):

- `POST /api/items/{id}/comments` with `{"text": string}` adds a comment and returns `201` and `{"id": int, "text": string, "author_id": int, "author_name": string, "created_at": string}`. The text is trimmed and must be 1 to 300 characters.
- `GET /api/items/{id}/comments` returns `200` and the comments of the item, oldest first.
- The shopper and everyone in the list may read and write comments; others get `403`. In an archived list writing returns `409`, reading works.
- Items also contain `"comments": int`, the number of their comments.
- Trip items also contain `"comments": [{"text": string, "author_name": string}]`, the comments the item had when the trip was finished, oldest first.

**UI contract** (US-16):

- Every item in "To buy" and "Bought" has a button "Comments", for everyone in the list. It opens the comments of that item on the same page: a list named "Comments" with one list item per comment, oldest first, with its text and the author's name, a text field "Comment" and a button "Send". Only one item's comments are open at a time.
- After "Send" the comment is in the list, and "Comment" is empty.
- An item with comments shows their number in its line as `1 comment` or `2 comments`; an item without comments shows nothing.
- In an archived list the button "Comments" stays and shows the comments, but there is no field "Comment" and no button "Send".

**Acceptance scenarios** (US-16):

- **US-16.1** Bob comments on Anna's item: `201` with the trimmed text and Bob as author; an empty text or one longer than 300 characters returns `422`.
- **US-16.2** The comments of an item are returned oldest first, and the item in the list has `comments` 2 after two comments; a new item has 0.
- **US-16.3** A user who has not joined gets `403` when reading and writing; an unknown item returns `404`; in an archived list writing returns `409` and reading works.
- **US-16.4** After a trip is finished, its item contains both comments with text and author name, oldest first.
- **US-16.5** Clicking "Comments" on Milk shows Bob's comment; the user enters an answer and clicks "Send": both comments are in "Comments", the field is empty, and the line of Milk shows `2 comments`.

---

### User Story 19 — Templates (US-18) (Priority: P3)

As a family member, I want to save a list of items as a template, so that I can fill any of my lists with the same items in one click.

**Why this priority**: Templates speed up repeated shopping across lists, but often-bought and manual entry already cover the need; templates are private per user.

**Independent Test**: Save the to-buy items of one list as a template, use it in another list, verify merging, privacy (`404` for another user's template), the archived-list refusal (`409`) and deletion.

**API contract** (US-18):

- `POST /api/lists/{id}/templates` with `{"name": string}` saves the items of the list that are still to be bought (not bought, not unavailable), from all authors, as a template of the current user, and returns `201` and the template. The name is trimmed and must be 1 to 60 characters. If there is nothing to buy, it returns `409`. Saving works in an archived list too.
- Template: `{"id": int, "name": string, "items": [{"name": string, "quantity": int, "unit": string, "note": string | null, "category": string, "price": int | null}]}`, items in the order of the list. Later changes of the list do not change the template.
- `GET /api/templates` returns `200` and the templates of the current user, in creation order.
- `POST /api/lists/{id}/templates/{template_id}/use` adds all items of the template to the list as items of the current user, with the merge rule (US-06, US-14), and returns `200` and all items of the list, as `GET /api/lists/{id}/items` does. An archived list returns `409`.
- `DELETE /api/templates/{id}` deletes a template and returns `204`.
- The shopper and members of a list may save its items and use their templates in it; others get `403`. Templates are private: an unknown template and a template of another user both return `404`.

**UI contract** (US-18):

- The open list shows a text field "Template name" with a button "Save as template", and a list named "Templates" with one list item per template of the user, as `Weekly: 2 items` or `Weekly: 1 item`.
- Every template has a button "Use", which adds its items to the open list, and a button "Delete template".
- After each of these actions the page updates without a reload. An archived list has no "Use" buttons.

**Acceptance scenarios** (US-18):

- **US-18.1** In a list with Milk ×2 in `l` at 125 in `Dairy`, Bread that is bought and Eggs that are unavailable, Bob saves the template "Weekly": `201` with the trimmed name and only Milk with all its fields; an empty name returns `422`.
- **US-18.2** Saving a list with nothing to buy returns `409`; a user who has not joined gets `403`; `GET /api/templates` returns Bob's templates to Bob and none of them to Anna.
- **US-18.3** Bob uses the template in another list of his: the items appear there with Bob as author and with the quantity, unit, category, price and note of the template.
- **US-18.4** Using a template with Milk ×2 where the user has Milk ×1 in the same unit gives one Milk ×3; using or deleting Anna's template returns `404` for Bob; an archived list returns `409`; a deleted template is gone.
- **US-18.5** With Milk and Bread in "To buy", the user enters "Weekly" in "Template name" and clicks "Save as template": "Templates" shows `Weekly: 2 items`; "Delete template" removes it.
- **US-18.6** "Use" next to the template adds its items to "To buy" without a page reload.

---

### User Story 20 — Urgent items (US-19) (Priority: P3)

As a family member, I want to mark what we need today, so that the shopper gets it even on a short trip.

**Why this priority**: Urgency reorders an existing list for short trips; it is a prioritization aid, not new shopping functionality.

**Independent Test**: Mark an item urgent, verify it sorts first in "To buy" (also under a category filter), shows "Urgent", that merging keeps urgency if either side had it, that trip/template items are not urgent, and the summary `urgent` count.

**API contract** (US-19):

- Items also contain `"urgent": bool`. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept it; a new item without it gets `false`.
- When items are merged, by a new request or by restoring (US-17), the result is urgent if either of them was.
- Items that come from a past trip or from a template are not urgent. Merged into an urgent item, they leave it urgent.
- The summary also contains `"urgent": int`, the number of urgent items still to be bought (not bought, not unavailable).

**UI contract** (US-19):

- An urgent item shows the text "Urgent" in its line.
- In "To buy" urgent items come first; within urgent and other items the order stays as it was. This also applies when one category is shown.
- The user's own items in "To buy" have a button "Mark as urgent", or "Not urgent" if the item is urgent. Items of other people have neither.

**Acceptance scenarios** (US-19):

- **US-19.1** A new item has `urgent` `false`; an item added with `true` returns it; the author changes it with `PATCH`; `"maybe"` or `null` returns `422`; someone else gets `403`.
- **US-19.2** Adding an urgent Milk to the user's Milk makes it urgent; adding a Milk that is not urgent to it leaves it urgent; restoring an urgent Bread into a Bread that is not urgent makes that one urgent.
- **US-19.3** With one urgent item to buy, one bought, one unavailable and one item that is not urgent, the summary has `urgent` 1; re-adding a trip with an urgent item gives an item that is not urgent.
- **US-19.4** With Milk, Bread and Eggs in "To buy", the user clicks "Mark as urgent" on Eggs: the order is Eggs, Milk, Bread, and Eggs shows "Urgent"; "Not urgent" brings back the order Milk, Bread, Eggs.
- **US-19.5** Another person's urgent item is first in "To buy" and shows "Urgent", but has neither of the two buttons.

---

### Edge Cases

- **Unknown and unauthorized access**: an unknown list, item, trip or template id returns `404`; a user who has not joined a list gets `403` from every endpoint of that list; a missing or wrong token returns `401` (CONTRACT.md).
- **Invalid input returns `422`**: empty or too long names (user 40, list title 60, item 100, comment 300, template 60), quantity 0, 100, 1.5 or "abc", note over 200 characters, comment text empty or over 300, unknown category (`Fish`) or wrong case (`dairy`), unknown unit (`g`) or wrong case (`KG`), price -1, 100001, 1.5 or "abc", budget 0, `{"bought": "maybe"}`, `{"unavailable": "maybe"}`, `{"urgent": "maybe"}` or `null`, `{"role": "shopper"}`, `{"archived": "yes"}`, handover to a user who is not a member, and a missing or empty name on `POST /api/users`.
- **Merging boundaries**: summed quantity is capped at 99 (98 + 5 → 99); merging never crosses authors, never touches bought or unavailable items, and requires the same unit (US-14); the merged item keeps its category (US-07) and becomes urgent if either side was urgent (US-19); trip and template items are never urgent on their own.
- **Conflicting flags**: an item is never bought and unavailable at once — each marking clears the other flag (US-15); marking an already-bought item as bought, or joining twice, changes nothing and adds no activity entry (US-20).
- **Archived lists**: every write returns `409` and changes nothing (items add/change/delete, bought, unavailable, finish trip, re-add trip, restore, use template, join, comment), while all reads — list, items, deleted items, trips, summary, often bought, activity, comments — keep working; saving a template still works (US-18); the shopper can restore the list at any time.
- **Ownership changes**: after a handover the former shopper is last in `members` with role `"member"`; a helper who leaves or is removed and joins again is a `"member"`; a removed or left user's items stay in the list with their name and they may join again (US-09, US-10, US-13).
- **Restore merge**: restoring into an identical open item sums the quantities (cap 99) and deletes the deleted item and its comments for good (US-17); the restored item comes back with `bought` and `unavailable` `false`.
- **Trip finishing**: with no bought items it returns `409` and changes nothing, including the `unavailable` flags (US-05, US-15); items that stay in the list get `unavailable` `false`.
- **Display boundaries**: quantity 1 in `pcs` shows no `(1)`; any other unit always shows quantity and unit; `Total:` always shows two decimals with a dot; singular/plural forms "1 item"/"N items", "1 trip"/"N trips", "1 comment"/"N comments".
- **Activity cap**: only the last 50 entries are returned, newest first, after any number of actions (US-20.6).
- **Ordering**: lists in creation order; items in creation order; trips newest first; deleted items last deleted first; comments oldest first; members shopper first then joining order; often bought by trips, then quantity, then name (case-insensitive), then unit (alphabetical); "To buy" puts urgent items first while keeping the previous order inside both groups.

---
## Requirements *(mandatory)*

### Functional Requirements

The detailed API contracts, UI contracts and acceptance scenarios for every requirement are the verbatim story texts in the User Scenarios section above; each FR cites its story.

**Users and access**

- **FR-001**: The system MUST let a visitor register with a name via `POST /api/users` (no token needed) and return `201` with `id`, trimmed `name` (1–40 characters) and a random `token` of at least 16 characters (US-01).
- **FR-002**: Every request except `POST /api/users` MUST carry the header `Authorization: Bearer <token>`; a missing or unknown token returns `401`. `GET /api/me` returns `200` with the current user's `id` and `name` (CONTRACT.md, US-01).
- **FR-003**: The page MUST keep the token in `localStorage` under the key `shopping_token` so that the user is still signed in after a page reload (CONTRACT.md, US-01.6).

**Lists**

- **FR-004**: The system MUST let a signed-in user create a list via `POST /api/lists` with a trimmed title of 1–60 characters, returning `201` and the list `{"id": string, "title": string, "owner_id": int, "owner_name": string}`; the list `id` is random, URL-safe and at least 8 characters long; the creator is the shopper (US-01).
- **FR-005**: `GET /api/lists` MUST return `200` and only the lists the current user owns or has joined (including archived ones), in creation order (US-01, US-12).
- **FR-006**: `POST /api/lists/{id}/join` MUST make the current user a member and return `200` and the list; joining again or joining your own list returns `200` and changes nothing; an unknown id returns `404`; an archived list returns `409` (US-01, US-12).
- **FR-007**: `GET /api/lists/{id}` MUST return `200` and the list with `members`: everyone in the list, the shopper first, then members in joining order, each with `id`, `name` and `role` (`"shopper"`, `"helper"` or `"member"`); a user who has not joined gets `403` (US-01, US-13).
- **FR-008**: `PATCH /api/lists/{id}` MUST accept `"title"` (trimmed, 1–60 characters), `"budget"` (`int | null`, 1–10000000 when set) and `"archived"` (bool), returning `200` and the list; only the shopper may change any of them, members get `403` (US-08, US-09, US-12).
- **FR-009**: The shopper MUST be able to remove a member via `DELETE /api/lists/{id}/members/{user_id}` returning `204`; a user who is not a member returns `404`; the shopper cannot be removed this way; members get `403` (US-09).
- **FR-010**: A member MUST be able to leave a list via `POST /api/lists/{id}/leave` returning `204`; the shopper gets `409`. A removed or left user loses access (`403`) and the list leaves their `GET /api/lists`, but their items stay in the list with their name, and they may join again (US-09).
- **FR-011**: The shopper MUST be able to hand the list over via `PUT /api/lists/{id}/owner` with `{"user_id": int}`, returning `200` and the list; the new shopper is a member, the former shopper becomes a `"member"` and comes last in `members`; a non-member `user_id` returns `422`, a member gets `403`, an unknown list `404`; all shopper-only rights move to the new shopper and items keep their authors and `bought` flag (US-10).
- **FR-012**: The shopper MUST be able to set a member's role via `PUT /api/lists/{id}/members/{user_id}/role` with `{"role": "helper"}` or `{"role": "member"}`, returning `200` and the list with `members`; any other role returns `422`; only the shopper may do this (everyone else gets `403`); a user not in the list or the shopper returns `404`; a helper joins the shopper in marking any item bought and finishing trips, nothing else (US-13).
- **FR-013**: An archived list MUST be read-only: adding, changing and deleting items, marking bought, marking unavailable, finishing a trip, re-adding a trip, restoring an item, using a template and joining return `409` and change nothing, while reading the list, its items, deleted items, trips, summary, often bought items, activity and comments works as before; setting `"archived": false` restores it (US-12, US-15, US-16, US-17, US-18).

**Items**

- **FR-014**: The shopper and members MUST be able to add items via `POST /api/lists/{id}/items` with `{"name": string, "quantity": int, "note": string}` (`quantity` and `note` optional), returning `201` and the item `{"id": int, "name": string, "quantity": int, "note": string | null, "author_id": int, "author_name": string, "created_at": string}`; `name` is trimmed, 1–100 characters; `quantity` is an integer 1–99, default 1; `note` is up to 200 characters, default `null`; a non-member gets `403`, an unknown list `404` (US-02).
- **FR-015**: `GET /api/lists/{id}/items` MUST return `200` and all items of the list from every author in creation order (US-02).
- **FR-016**: Only the author of an item MUST be able to change it via `PATCH /api/items/{id}` (any of `"name"`, `"quantity"`, `"note"`, plus the fields of FR-019) returning `200` and the updated item, with fields not in the body unchanged and `"note": null` clearing the note; anyone else, the shopper included, gets `403`; an unknown id returns `404`; validation is as in US-02 and the field stories (US-03).
- **FR-017**: Only the author MUST be able to delete an item via `DELETE /api/items/{id}` returning `204`; the item then becomes a restorable deleted item (US-03, US-17).
- **FR-018**: Adding a name equal (case-insensitive, after trimming) to a not-bought, not-unavailable item of the same list, same author and same unit MUST merge into that item: the requested quantity is added (at most 99) and `200` with the item is returned, its note unchanged; otherwise a new item is created with `201` (US-06, US-14, US-15).
- **FR-019**: Items MUST also contain `"category"` (one of `"Produce"`, `"Dairy"`, `"Bakery"`, `"Meat"`, `"Household"`, `"Other"`, default `"Other"`), `"unit"` (one of `"pcs"`, `"kg"`, `"l"`, `"pack"`, default `"pcs"`), `"price": int | null` (cents, 0–100000, default `null`, `"price": null` in `PATCH` clears it), `"bought": bool` (default `false`), `"unavailable": bool` (default `false`), `"urgent": bool` (default `false`) and `"comments": int` (number of comments); any invalid value, including wrong case, returns `422` (US-04, US-07, US-08, US-14, US-15, US-16, US-19).
- **FR-020**: The shopper and helpers MUST be able to mark any item of the list bought or unavailable via `PUT /api/items/{id}/bought` and `PUT /api/items/{id}/unavailable` with `{"bought": bool}` / `{"unavailable": bool}`, returning `200` and the item; members get `403`; an unknown item id returns `404`; an archived list returns `409`; the two flags are never true at once — each marking sets the other to `false` (US-04, US-13, US-15).
- **FR-021**: Finishing a trip MUST set `unavailable` to `false` for all items that stay in the list; if the trip is refused with `409`, nothing changes (US-15).
- **FR-022**: Everyone in the list MUST be able to comment via `POST /api/items/{id}/comments` with `{"text": string}` (trimmed, 1–300 characters) returning `201` and `{"id": int, "text": string, "author_id": int, "author_name": string, "created_at": string}`, and to read the comments via `GET /api/items/{id}/comments` oldest first; others get `403`; in an archived list writing returns `409`, reading works (US-16).
- **FR-023**: A deleted item MUST no longer be an item of the list: not in the items, the summary or a trip, never merged into, and every request to it except restoring returns `404`; `GET /api/lists/{id}/deleted` MUST return `200` and the deleted items with the item fields plus `"deleted_at": string`, last deleted first, for the shopper and everyone in the list (US-17).
- **FR-024**: Only the author MUST be able to restore a deleted item via `POST /api/items/{id}/restore`, returning `200` and the item with everything it had (comments included) but `bought` and `unavailable` `false`; if the author has an item to buy with the same name and unit, the quantity is merged by FR-018's rule and that item is returned, and the deleted item and its comments are gone for good; anyone else gets `403`; an unknown or not-deleted id returns `404`; an archived list returns `409` (US-17).

**Trips**

- **FR-025**: The shopper and helpers MUST be able to finish a trip via `POST /api/lists/{id}/trips`, returning `201` and the trip `{"id": int, "finished_at": string, "items": [...]}`: every bought item becomes a trip item and is removed from the list, unbought items stay; with no bought items the response is `409` and nothing changes; members get `403`, an archived list `409` (US-05, US-13, US-12).
- **FR-026**: `GET /api/lists/{id}/trips` MUST return `200` and all trips of the list, newest first, for the shopper and members; trip items keep quantity, note, author name, category, unit, price, and the comments the item had when the trip was finished, oldest first; the trip contains `"total": int`, the sum of price × quantity of its items (US-05, US-07, US-08, US-14, US-16).
- **FR-027**: The shopper and members MUST be able to re-add a past trip via `POST /api/trips/{id}/readd`, which adds every trip item to its list as an item of the current user with the merge rule and the trip item's quantity, note, category, unit and price (never urgent), returning `200` and all items of the list; others get `403`, an unknown trip `404`, an archived list `409` (US-06, US-07, US-08, US-14, US-19, US-12).

**Views and statistics**

- **FR-028**: `GET /api/lists/{id}/summary` MUST return `200` and `{"to_buy": int, "bought": int, "unpriced": int, "urgent": int, "budget": int | null, "over_budget": bool}` for the shopper and members: `to_buy`/`bought` are the sums of price × quantity of items not bought / bought (unpriced count as 0, unavailable items excluded), `unpriced` counts items in the list without a price excluding unavailable items, `urgent` counts urgent items still to be bought (not bought, not unavailable), and `over_budget` is true when there is a budget and `to_buy + bought` exceeds it (US-08, US-15, US-19).
- **FR-029**: `GET /api/lists/{id}/frequent` MUST return `200` and at most 5 entries `{"name": string, "trips": int, "quantity": int, "unit": string}` from all trips, grouped by name (case-insensitive) and unit, named as in the newest trip that has it, sorted by `trips` then `quantity` (most first) then name (case-insensitive) then unit (alphabetical), for the shopper and members (US-11, US-14).
- **FR-030**: `GET /api/lists/{id}/activity` MUST return `200` and the last 50 entries, newest first, as `{"id": int, "at": string, "user_name": string, "action": string, "subject": string | null}`, for the shopper and everyone in the list, also in an archived list; others get `403`; exactly the actions and subjects in the US-20 table add one entry each, only for requests that succeed and change something (US-20).

**Templates**

- **FR-031**: The shopper and members of a list MUST be able to save its still-to-buy items (not bought, not unavailable, all authors, in list order) as a private template via `POST /api/lists/{id}/templates` with `{"name": string}` (trimmed, 1–60 characters), returning `201` and the template `{"id": int, "name": string, "items": [{"name": string, "quantity": int, "unit": string, "note": string | null, "category": string, "price": int | null}]}`; with nothing to buy the response is `409`; saving works in an archived list; others get `403` (US-18).
- **FR-032**: `GET /api/templates` MUST return `200` and only the current user's templates, in creation order; templates are private: an unknown template and another user's template both return `404` (US-18).
- **FR-033**: The shopper and members MUST be able to use their own template in a list via `POST /api/lists/{id}/templates/{template_id}/use`, which adds all template items as items of the current user with the merge rule (never urgent), returning `200` and all items of the list; an archived list returns `409` (US-18, US-19, US-12).
- **FR-034**: A user MUST be able to delete their own template via `DELETE /api/templates/{id}` returning `204`; another user's or an unknown template returns `404` (US-18).

**Page (UI)**

- **FR-035**: Without a token the page MUST show a text field "Your name" and a button "Start" that registers the user and saves the token; signed-in users see their name, "List title"/"Create list", "List ID"/"Join list", and "My lists" (non-archived) plus "Archived lists", each list item with its title and an "Open" button that shows the list title as heading and its ID as text (US-01, US-12).
- **FR-036**: An open list MUST show the add form ("Item name", "Quantity" default 1, "Note", "Category" default "Other", "Unit" default "pcs", "Price" empty) and the sections "To buy" (fixed heading, accessible name "To buy", with the "Show category" filter, urgent items first), "Bought", "Not available", "Recently deleted", "History", "Often bought", "Templates", "Members" and "Activity", each a list element with that accessible name and one list item per entry (US-02, US-04, US-05, US-06, US-07, US-11, US-12, US-15, US-17, US-18, US-19, US-20).
- **FR-037**: Item lines MUST show the name with its quantity (`Milk`, `Milk (3)` for `pcs`; always quantity and unit otherwise, e.g. `Flour (1 kg)`), the author's name, the note if any, the category, the price as `@ 1.25` if any, "Urgent" if urgent, and the comment count as `1 comment`/`N comments` if any; the page shows `Total: 2.50` (sum of `to_buy` and `bought`, two decimals with a dot) and "Over budget" when the list is over budget; an archived list shows "This list is archived." (US-02, US-07, US-08, US-14, US-16, US-19, US-12).
- **FR-038**: Controls MUST follow the viewer's role: checkboxes, "Not available"/"Back to list", "Finish shopping" and the budget controls for the shopper and helpers only; "Increase quantity", "Decrease quantity" (disabled at quantity 1), "Delete", "Mark as urgent"/"Not urgent" and "Restore" on the user's own items only; "Make shopper", "Make helper"/"Make member", "Remove", "Rename", "Archive list"/"Restore list" for the shopper only; "Leave list" and "Comments" for everyone in the list; archived lists hide all write controls but keep "Comments" readable (US-03, US-04, US-05, US-08, US-09, US-10, US-12, US-13, US-15, US-16, US-17, US-19).
- **FR-039**: Labels, button texts and list names MUST be exactly as written in the stories; every field MUST have a `<label>` (or `aria-label`) and every named list an `aria-label`, so that tests can find elements by accessible name and role (CONTRACT.md, all UI contracts above).
- **FR-040**: After any action the page MUST update without a full reload: added/merged/deleted/restored items, bought and unavailable changes, finished and re-added trips, template save/use/delete, renames, archive/restore, role changes, handover, comments, and the refreshed "History", "Often bought", "Templates", "Members" and "Activity" (CONTRACT.md and the UI contracts above).

### Key Entities

- **User**: a person without a password; `id`, `name` (trimmed, 1–40 characters), secret `token` (random, at least 16 characters) sent as `Authorization: Bearer <token>`.
- **List**: a shared shopping list; `id` (random, URL-safe, at least 8 characters), `title` (trimmed, 1–60 characters), `owner_id`/`owner_name` (the shopper), `budget` (cents or `null`), `archived` (bool). Created by its shopper; joined by its ID.
- **Membership**: the link between a user and a list; `members` entries carry `id`, `name` and `role` (`"shopper"`, `"helper"`, `"member"`); order is the shopper first, then members in joining order; joining always makes a `"member"`.
- **Item**: a request in a list; `id`, `name` (trimmed, 1–100), `quantity` (1–99), `note` (`null` or up to 200 characters), `author_id`/`author_name`, `created_at`, `category`, `unit`, `price` (cents or `null`), `bought`, `unavailable`, `urgent` (bools), `comments` (count). Belongs to one list and one author; mergeable per FR-018.
- **Comment**: a discussion message on an item; `id`, `text` (trimmed, 1–300), `author_id`/`author_name`, `created_at`; copied into trip items as `{"text", "author_name"}`.
- **DeletedItem**: an item removed by its author; the item's fields plus `deleted_at`; restorable by its author, merged or discarded permanently.
- **Trip**: a finished shopping trip; `id`, `finished_at` (UTC), `total` (cents), and `items`: snapshots with `name`, `quantity`, `note`, `author_name`, `category`, `unit`, `price` and `comments`; created by finishing, read newest first, re-addable.
- **Template**: a private, reusable set of item lines for one user; `id`, `name` (trimmed, 1–60), `items` with `name`, `quantity`, `unit`, `note`, `category`, `price`; a snapshot that later list changes do not alter.
- **ActivityEntry**: one logged event of a list; `id`, `at`, `user_name` (who did it), `action` (one of the US-20 action codes), `subject` (or `null`); the last 50 per list are readable.

---
## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All 120 acceptance criteria of the feature (US-01.1 through US-20.7, counted from `stories/US-92.md`) pass when verified, with no criterion skipped or weakened.
- **SC-002**: A new visitor can go from typing a name to a created list with a copyable ID shown in "My lists" in under one minute, and a family member can join with that ID in under half a minute, without reading any documentation.
- **SC-003**: A family member can add an item to the shared list and see it appear under "To buy" with their name in under 10 seconds, without the page reloading.
- **SC-004**: Every piece of list data — lists, memberships and roles, items, comments, deleted items, trips, templates and activity — is still present and unchanged after the application is stopped and started again.
- **SC-005**: No user can read or change a list they have not joined: for every endpoint of the feature, such a request is refused with `403`, and every request with a missing or wrong token is refused with `401`; no test in the suite finds a leak.
- **SC-006**: A shopper can complete the whole shop-and-close loop — tick items, mark what is missing, finish the trip — so that after finishing, "Bought" is empty, the trip is at the top of "History", and every item left in the list is ready to be bought again.
- **SC-007**: Before shopping, the shopper can see whether the money is enough: whenever the sum of `to_buy` and `bought` exceeds the budget, the page shows "Over budget", and the shown totals always use two decimals.
- **SC-008**: For the 50 most recent events of any list, a family member can tell who did what (for example "Bob: deleted Milk") from the "Activity" list alone, without asking anyone.

## Assumptions

- **One delivery**: US-92 explicitly asks for US-01..US-20 to be built together in one go; the priority tiers in this spec order the verification effort and emphasize value, they do not split the delivery.
- **Source of truth**: `stories/US-92.md` and `stories/CONTRACT.md` define all required behavior; where this spec's summaries and the story texts differ, the story texts win. Per the constitution, API paths, status codes, JSON field names and UI labels are copied from the stories even though they are implementation details.
- **Access model**: no passwords; registration with a name yields a secret token sent as `Authorization: Bearer <token>`; the token is kept in `localStorage` under `shopping_token`. Unknown list/item/trip/template ids return `404`, non-members `403`, invalid input `422`, timestamps are ISO 8601 strings in UTC, and responses may carry extra fields that clients ignore (CONTRACT.md).
- **Persistence**: all data is stored so that it survives a server restart (US-02.5); the application starts empty and creates what it needs at startup.
- **Scale**: a small family uses one or a few lists; no pagination is required — items, trips, templates and deleted items are returned in full, and activity is capped at the last 50 entries.
- **Money**: one currency, handled as integer cents; the page enters and shows currency units with two decimals (`1.25` = 125 cents); no currency conversion or localization.
- **Date shown in "History"**: the UTC date of `finished_at` as `YYYY-MM-DD` (US-05).
- **Retention**: deleted items are kept until restored or merged away; lists are never deleted, only archived; templates live until deleted; no automatic cleanup is specified by the stories, so none is assumed.
- **Merge cap**: the quantity cap of 99 applies to every merge source — a new request (US-06), a re-added trip (US-06), a restored item (US-17) and a used template (US-18).
- **Spelling and grouping**: often-bought entries use the newest trip's spelling of the name and group case-insensitively by name and unit (US-11, US-14).
- **UI shape**: a single page serves everything; only one item's "Comments" panel is open at a time (US-16); after any action the page updates without a full reload (CONTRACT.md).
- **Out of scope**: accounts with passwords or recovery, push notifications, multiple currencies, list deletion, export/print, and mobile-specific layouts — none of the stories asks for them.