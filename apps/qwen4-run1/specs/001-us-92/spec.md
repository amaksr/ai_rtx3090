# Feature Specification: Family Shopping List (US-01..US-20)

**Feature Branch**: `001-us-92`

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "US-92 Family shopping list: US-01..US-20 — this story is US-01..US-20 in one story: build all of its parts together, in one go. Full story texts: `stories/US-92.md` and `stories/CONTRACT.md`."

Per the project constitution (Principle I: the stories are the source of truth), this specification copies every API path, HTTP status code, JSON field name and UI label from the stories exactly as written, even though they are implementation details. Where a story conflicts with a template instruction, the story wins.

## User Scenarios & Testing *(mandatory)*

This feature is delivered as one combined story: all 20 user stories below are built together, in one go. Priorities reflect dependencies and the order in which the stories create value; each user story is also independently testable through its acceptance criteria.

### User Story 1 - Users and shared lists (US-01) (Priority: P1)

As a shopper, I want to create a shopping list and share its ID with my family, so that only they can add requests to it.

**Why this priority**: Everything else depends on users, lists and membership; this is the foundation of the feature.

**Independent Test**: Register two users, create a list with one, join it with the other via its ID, and verify membership and list access through both the API and the page.

**Acceptance Scenarios**:

1. **US-01.1** `POST /api/users` returns `201` with `id`, trimmed `name` and `token`; a missing or empty name, or one longer than 40 characters, returns `422`.
2. **US-01.2** `GET /api/me` and `GET /api/lists` without a token or with a wrong token return `401`; with a valid token `GET /api/me` returns the user.
3. **US-01.3** `POST /api/lists` returns `201` with a string `id` of at least 8 characters, the trimmed title and the current user as owner; two lists get different ids; an empty title or one longer than 60 characters returns `422`.
4. **US-01.4** `GET /api/lists` returns only the lists the user owns or has joined.
5. **US-01.5** After Bob joins Anna's list, it is in Bob's `GET /api/lists` and its `members` are Anna and Bob, even if Bob joins twice; joining an unknown id returns `404`; a user who has not joined gets `403` from `GET /api/lists/{id}`.
6. **US-01.6** A new visitor enters a name, clicks "Start", creates a list and sees it in "My lists"; opening it shows the title and the list ID; after a page reload the user is still signed in and the list is still there.
7. **US-01.7** A signed-in user enters a list ID, clicks "Join list" and sees the list in "My lists".

---

### User Story 2 - Items in a list (US-02) (Priority: P1)

As a family member, I want to add what I need to the shared list, with quantity and a note, so that the shopper knows what to buy and for whom.

**Why this priority**: Items are the core content of a list; without them a list is useless.

**Independent Test**: A member adds items with quantity and note via the API and via the form, and reads them back in creation order.

**Acceptance Scenarios**:

1. **US-02.1** A member adds an item: `201`, quantity 1, note `null`, the member as author; an item added with quantity 3 and a note returns them.
2. **US-02.2** The name is trimmed; a missing, empty or too long name, quantity 0, 100, 1.5 or "abc", or a note longer than 200 characters, returns `422`.
3. **US-02.3** `GET /api/lists/{id}/items` returns the items of the shopper and of members in creation order, with author names.
4. **US-02.4** A user who has not joined the list gets `403` when reading or adding items; items of another list are not shown; an unknown list returns `404`.
5. **US-02.5** Items survive a server restart.
6. **US-02.6** Opening a list shows `Milk (3)` with its note and author name; an item with quantity 1 is shown without `(1)`.
7. **US-02.7** Adding an item in the form shows it with the user's name, without a page reload, and resets the fields.

---

### User Story 3 - Edit and delete your own items (US-03) (Priority: P1)

As a family member, I want to change the quantity of my requests or remove them, without anyone else being able to touch them.

**Why this priority**: People must be able to correct their own requests; ownership protection is part of the contract.

**Independent Test**: The author changes and deletes their items; another member and the shopper are refused; the UI buttons appear only on the author's items.

**Acceptance Scenarios**:

1. **US-03.1** The author changes the quantity to 5: `200`, the name is unchanged; a new name is trimmed; an empty name or quantity 0 returns `422`.
2. **US-03.2** The author deletes an item: `204`, and it is gone from the list.
3. **US-03.3** The shopper or another member gets `403` when changing or deleting someone else's item, and the item stays as it was.
4. **US-03.4** `PATCH` and `DELETE` with an unknown id return `404`.
5. **US-03.5** "Increase quantity" on `Milk` shows `Milk (2)`, "Decrease quantity" brings back `Milk`; "Decrease quantity" is disabled at 1; the change survives a page reload.
6. **US-03.6** "Delete" removes the item from "To buy"; it is still gone after a page reload.
7. **US-03.7** Items of other people have no "Increase quantity", "Decrease quantity" or "Delete" buttons.

---

### User Story 4 - The shopper marks items as bought (US-04) (Priority: P1)

As the shopper, I want to tick items off in the shop, so that the family sees what is already bought.

**Why this priority**: Marking items bought is the core of the shopping trip; it drives the "Bought" list and finishing a trip.

**Independent Test**: The shopper toggles the bought flag via the API and via checkboxes in the UI; a member is refused.

**Acceptance Scenarios**:

1. **US-04.1** A new item has `bought` `false`.
2. **US-04.2** The shopper marks a member's item as bought: `200` and `bought` `true`, also in the list; `{"bought": false}` reverts it.
3. **US-04.3** A member gets `403`; `{"bought": "maybe"}` returns `422`; an unknown item id returns `404`.
4. **US-04.4** The shopper checks an item, and it moves from "To buy" to "Bought"; this survives a page reload.
5. **US-04.5** The shopper unchecks an item in "Bought", and it moves back to "To buy".
6. **US-04.6** A member sees no checkboxes, and sees an item the shopper bought in "Bought".

---

### User Story 5 - Finish a shopping trip (US-05) (Priority: P1)

As the shopper, I want to finish the trip when I leave the shop, so that bought items leave the list and the family can see what was bought.

**Why this priority**: Finishing a trip completes the core loop: add, buy, keep the result as history.

**Independent Test**: With bought and unbought items, the shopper finishes a trip and verifies the trip contents, the remaining list and the "History" list.

**Acceptance Scenarios**:

1. **US-05.1** With two bought items and one not bought, the shopper finishes the trip: `201` with the two items; the list then has only the item that was not bought.
2. **US-05.2** With no bought items, finishing returns `409` and no trip appears.
3. **US-05.3** A member gets `403` when finishing but can read the trips; a user who has not joined gets `403` for both.
4. **US-05.4** Trips are returned newest first; trip items keep quantity, note and author name.
5. **US-05.5** For the shopper "Finish shopping" is disabled while nothing is bought and enabled after an item is checked; a member does not see the button.
6. **US-05.6** After "Finish shopping", "Bought" is empty and the first item of "History" shows the date and "2 items"; this survives a page reload.

---

### User Story 6 - Merge duplicates and re-add from history (US-06) (Priority: P2)

As a family member, I want my repeated request to become one line, and to put a past trip back on the list in one click, so that weekly shopping is quick to plan.

**Why this priority**: Merging and re-adding make repeat shopping fast; they build on items and trips.

**Independent Test**: Add the same name twice as the same author and verify one merged line; re-add a trip and verify the merge behaviour.

**Acceptance Scenarios**:

1. **US-06.1** "Milk" with quantity 2, then "  milk " with quantity 3 by the same user: the second request returns `200` with the same id and quantity 5; the list has one Milk.
2. **US-06.2** Merging quantity 98 and 5 gives 99.
3. **US-06.3** If the user's Milk is bought, or Milk was added by someone else, adding Milk returns `201` and a new item.
4. **US-06.4** A trip with Milk ×2 and Eggs ×1 is re-added by a member who has Milk ×1 in the list: the member then has Milk ×3 and Eggs ×1; an unknown trip returns `404`; a user who has not joined gets `403`.
5. **US-06.5** Adding "milk" in the form while the user's "Milk" is in "To buy" leaves one line, showing `Milk (2)`.
6. **US-06.6** "Add all again" in "History" puts the trip's items into "To buy".

---

### User Story 7 - Categories (US-07) (Priority: P2)

As the shopper, I want every item to have a category and to see one category at a time, so that I can walk the shop aisle by aisle.

**Why this priority**: Categories organise the shop visit; they extend items without changing the core loop.

**Independent Test**: Add items with different categories, filter "To buy" by category, and verify the add form's category select.

**Acceptance Scenarios**:

1. **US-07.1** A new item has category `Other`; an item added with `Dairy` returns it; `PATCH` changes it to `Bakery`; `Fish` or `dairy` returns `422` on adding and on changing.
2. **US-07.2** Trip items keep their category, and re-adding a trip gives the items the same category.
3. **US-07.3** Adding "Milk" with category `Dairy` to the user's "Milk" with category `Other` merges them; the item keeps category `Other`.
4. **US-07.4** Adding "Milk" with category "Dairy" in the form shows "Dairy" in its line in "To buy", and "Category" goes back to "Other".
5. **US-07.5** With Milk in Dairy and Bread in Bakery, choosing "Bakery" in "Show category" leaves only Bread in "To buy"; choosing "All categories" shows both again.

---

### User Story 8 - Prices and budget (US-08) (Priority: P2)

As the shopper, I want to note the expected price of items and set a budget for the list, so that I know before the shop whether the money is enough.

**Why this priority**: Money planning is a distinct shopper need on top of the item list.

**Independent Test**: Add priced items, read the summary, set a budget and verify "Over budget" in the UI.

**Acceptance Scenarios**:

1. **US-08.1** A new item has price `null`; an item added with price 125 returns it; `PATCH` changes it and `"price": null` clears it; a price of -1, 100001, 1.5 or "abc" returns `422`.
2. **US-08.2** With Milk ×2 at 125 not bought, Bread ×1 at 200 bought and Eggs without a price, the summary is `to_buy` 250, `bought` 200, `unpriced` 1, `budget` `null`, `over_budget` `false`.
3. **US-08.3** The shopper sets a budget of 400: the list returns it and the summary has `over_budget` `true`; `null` clears it; a member gets `403`; a budget of 0 returns `422`.
4. **US-08.4** Trip items keep their price, and the trip `total` is the sum of price × quantity.
5. **US-08.5** Adding "Milk" with quantity 2 and price 1.25 in the form shows `@ 1.25` in its line and `Total: 2.50` on the page.
6. **US-08.6** The shopper enters 2.00 in "Budget" and clicks "Save budget" with Milk ×2 at 1.25 in the list: the page shows "Over budget", also after a page reload; a member sees no "Budget" field.

---

### User Story 9 - Members and list title (US-09) (Priority: P2)

As the shopper, I want to rename the list and remove people from it, and as a member I want to leave a list, so that the list stays with the people who use it.

**Why this priority**: Managing who is in the list keeps shared lists trustworthy and usable over time.

**Independent Test**: Rename the list, remove a member, let a member leave, and verify access changes and UI updates.

**Acceptance Scenarios**:

1. **US-09.1** The shopper renames the list: `200` with the trimmed title, also in `GET /api/lists/{id}`; a member gets `403`; an empty title returns `422`.
2. **US-09.2** The shopper removes Bob: `204`; Bob then gets `403` for the list and its items, the list is not in Bob's lists, and Bob's items are still in the list with Bob's name.
3. **US-09.3** Bob leaves: `204`, and Bob is no longer in `members`; the shopper gets `409` when leaving; removing a user who is not a member returns `404`; a member gets `403` when removing someone.
4. **US-09.4** A user who was removed joins again with the list ID and can read the items.
5. **US-09.5** The shopper sees Anna and Bob in "Members", clicks "Remove" next to Bob, and Bob disappears from "Members".
6. **US-09.6** Bob clicks "Leave list", and the list is gone from Bob's "My lists", also after a page reload.
7. **US-09.7** The shopper enters "Weekend" in "New title" and clicks "Rename": the heading and "My lists" show "Weekend".

---

### User Story 10 - Hand over the shopper role (US-10) (Priority: P2)

As the shopper, I want to hand the list over to a family member, so that someone else can do the shopping this week.

**Why this priority**: Families share shopping duties; handover moves all shopper powers cleanly.

**Independent Test**: Hand the list to another member and verify the new shopper can buy and finish, the former shopper cannot, and the members order changes.

**Acceptance Scenarios**:

1. **US-10.1** Anna hands the list over to Bob: `200` with `owner_id` of Bob; `members` are Bob, then Carl, then Anna.
2. **US-10.2** After the handover Anna gets `403` when marking an item as bought and when finishing a trip, and Bob can do both; Anna's items keep their author.
3. **US-10.3** Handing over to a user who is not a member returns `422`; a member gets `403`; an unknown list returns `404`.
4. **US-10.4** "Members" shows `Anna (shopper)` first and Bob without "(shopper)".
5. **US-10.5** Anna clicks "Make shopper" next to Bob: her page shows no checkboxes and no "Finish shopping", but shows "Leave list"; Bob, opening the list, sees "Finish shopping".

---

### User Story 11 - Often bought (US-11) (Priority: P3)

As a family member, I want to see what we buy most often and put it on the list in one click, so that I do not forget the usual things.

**Why this priority**: A convenience feature built entirely on trip history.

**Independent Test**: Finish trips containing repeated items and verify the "Often bought" entries, their order and the "Add to list" button.

**Acceptance Scenarios**:

1. **US-11.1** With Milk in three trips (once spelled "milk"), Bread in two and Eggs in one, the entries are Milk, Bread, Eggs with their trip counts and total quantities; the newest trip's spelling is used.
2. **US-11.2** At most 5 entries are returned; with equal trips the larger quantity comes first, and with equal quantities the name decides.
3. **US-11.3** A list without trips returns an empty list; a user who has not joined gets `403`.
4. **US-11.4** After two trips with Milk and one with Bread, "Often bought" shows `Milk: 2 trips` first and `Bread: 1 trip` second.
5. **US-11.5** "Add to list" next to Milk adds Milk to "To buy"; clicking it again shows `Milk (2)` in one line.
6. **US-11.6** After the shopper finishes a trip with Eggs, "Often bought" shows Eggs without a page reload.

---

### User Story 12 - Archive a list (US-12) (Priority: P3)

As the shopper, I want to archive a list we no longer use, so that it leaves my lists but its history is kept.

**Why this priority**: Housekeeping for finished lists; read-only mode with restore.

**Independent Test**: Archive a list, verify all write requests are refused with `409` while reads keep working, then restore it and add an item again.

**Acceptance Scenarios**:

1. **US-12.1** A new list has `archived` `false`; the shopper archives it: `200` with `archived` `true`; a member gets `403`; `"archived": "yes"` returns `422`.
2. **US-12.2** In an archived list, adding, changing and deleting an item, marking it as bought, finishing a trip, re-adding a trip and joining return `409`; the items and trips can still be read.
3. **US-12.3** After the list is restored, adding an item returns `201` again.
4. **US-12.4** The shopper clicks "Archive list": the list leaves "My lists" and appears in "Archived lists".
5. **US-12.5** Opening the archived list shows "This list is archived.", no "Item name" field and no "Increase quantity" button on an item; "Restore list" moves the list back to "My lists".

---

### User Story 13 - Helpers (US-13) (Priority: P3)

As the shopper, I want to make a family member my helper, so that we can split up in the shop and both tick items off.

**Why this priority**: A middle role between member and shopper for the shopping trip itself.

**Independent Test**: Make a member a helper, verify they can mark items bought and finish trips but not change the budget or rename the list, then demote them back.

**Acceptance Scenarios**:

1. **US-13.1** Anna's role is `shopper` and Bob's is `member`; the shopper makes Bob a `helper` and back a `member`, each time `200` with the new role in `members`; role `shopper` returns `422`, a user who is not in the list `404`, and a member who tries it gets `403`.
2. **US-13.2** A helper marks someone else's item as bought and finishes the trip; once a `member` again, the same person gets `403` for both.
3. **US-13.3** A helper gets `403` when setting the budget, renaming or archiving the list, removing a member, handing the list over, and changing or deleting someone else's item.
4. **US-13.4** Anna hands the list over to her helper Bob: Bob is `shopper`, Anna is `member` and gets `403` when marking an item as bought. A helper who was removed and joins again is a `member`.
5. **US-13.5** The shopper clicks "Make helper" next to Bob: "Members" shows `Bob (helper)` and the button "Make member"; clicking that shows Bob without "(helper)".
6. **US-13.6** A helper checks an item, and it moves to "Bought"; the helper clicks "Finish shopping", and the trip is in "History". The helper sees no "Budget" field.

---

### User Story 14 - Units (US-14) (Priority: P3)

As a family member, I want to ask for a kilogram of flour or two litres of milk, so that the shopper does not have to guess what the number means.

**Why this priority**: Units make quantities meaningful; they also refine the merge rule and "Often bought".

**Independent Test**: Add items in different units, verify merging only within the same unit, and check unit display everywhere an item is shown.

**Acceptance Scenarios**:

1. **US-14.1** A new item has unit `pcs`; an item added with `kg` returns it; `PATCH` changes it to `pack`; `g` or `KG` returns `422` on adding and on changing.
2. **US-14.2** With Milk ×2 in `l`, adding Milk in `pcs` returns `201` and a second item; adding Milk ×3 in `l` returns `200` and quantity 5 of the first one.
3. **US-14.3** Trip items keep their unit; re-adding a trip with Flour ×2 in `kg` to a list where the user has Flour ×1 in `kg` and Flour ×1 in `pcs` gives Flour ×3 in `kg` and leaves the other one at 1.
4. **US-14.4** After two trips with Flour in `kg` and one with Flour in `pcs`, often bought has two entries for Flour: `kg` with 2 trips, then `pcs` with 1 trip.
5. **US-14.5** Adding "Flour" with quantity 2 and unit "kg" in the form shows `Flour (2 kg)`, and "Unit" goes back to "pcs".
6. **US-14.6** An item of 1 kg is shown as `Flour (1 kg)`, "Increase quantity" makes it `Flour (2 kg)`; in "Often bought" Flour from one earlier trip is `Flour, kg: 1 trip`, and "Add to list" adds it to the same line, which then shows `Flour (3 kg)`.

---

### User Story 15 - Not available (US-15) (Priority: P3)

As the shopper, I want to note that the shop does not have an item, so that the family knows I looked for it and it stays on the list for the next trip.

**Why this priority**: A shop-reality flag with its own list, summary treatment and trip interaction.

**Independent Test**: Mark items unavailable, verify the "Not available" list, the summary exclusions, no merging into them, and the reset when a trip is finished.

**Acceptance Scenarios**:

1. **US-15.1** A new item has `unavailable` `false`; the shopper sets it, a helper clears it: `200` each time; a member gets `403`, `{"unavailable": "maybe"}` returns `422`, an unknown item id `404`.
2. **US-15.2** Marking a bought item as unavailable makes `bought` `false`; marking it as bought again makes `unavailable` `false`.
3. **US-15.3** With Milk ×2 at 125 to buy, Bread at 200 unavailable and Eggs without a price unavailable, the summary has `to_buy` 250, `bought` 0, `unpriced` 0.
4. **US-15.4** While Bob's Milk is unavailable, Bob's new request for Milk returns `201`. After a trip with another item is finished, all items left in the list have `unavailable` `false`.
5. **US-15.5** The shopper clicks "Not available" on Milk: it moves from "To buy" to "Not available"; "Back to list" moves it back.
6. **US-15.6** A member sees Milk in "Not available" without a button "Back to list". After the shopper clicks "Finish shopping", Milk is in the shopper's "To buy" again, without a page reload.

---

### User Story 16 - Comments on items (US-16) (Priority: P3)

As a family member, I want to discuss an item right in the list, so that the shopper can ask "which one?" and get an answer.

**Why this priority**: Communication on the item itself; comments are snapshotted into trips.

**Independent Test**: Comment on an item, verify ordering, the comment count on the item line, the comments panel in the UI and the snapshot in a finished trip.

**Acceptance Scenarios**:

1. **US-16.1** Bob comments on Anna's item: `201` with the trimmed text and Bob as author; an empty text or one longer than 300 characters returns `422`.
2. **US-16.2** The comments of an item are returned oldest first, and the item in the list has `comments` 2 after two comments; a new item has 0.
3. **US-16.3** A user who has not joined gets `403` when reading and writing; an unknown item returns `404`; in an archived list writing returns `409` and reading works.
4. **US-16.4** After a trip is finished, its item contains both comments with text and author name, oldest first.
5. **US-16.5** Clicking "Comments" on Milk shows Bob's comment; the user enters an answer and clicks "Send": both comments are in "Comments", the field is empty, and the line of Milk shows `2 comments`.

---

### User Story 17 - Restore deleted items (US-17) (Priority: P3)

As a family member, I want to get back an item I deleted by mistake, so that I do not have to enter it again.

**Why this priority**: Undo for accidental deletion, including the merge case when restoring.

**Independent Test**: Delete items, verify they appear in "Recently deleted" and nowhere else, then restore and verify the item or the merge result.

**Acceptance Scenarios**:

1. **US-17.1** Bob deletes Milk and then Bread: both are in `deleted`, Bread first, and neither is in the items or counted in the summary.
2. **US-17.2** Changing a deleted item, marking it as bought, commenting on it and deleting it again return `404`.
3. **US-17.3** Bob restores Milk: `200` with the same id, quantity, unit, category, price and number of comments; it is in the items again and no longer in `deleted`.
4. **US-17.4** Bob deletes Milk ×2, adds Milk ×3 and restores the first one: the response is the second item with quantity 5, the list has one Milk, and `deleted` is empty.
5. **US-17.5** The shopper gets `403` when restoring Bob's item; restoring an item that is not deleted returns `404`; in an archived list Bob gets `409`.
6. **US-17.6** The user clicks "Delete" on Milk: it is in "Recently deleted"; "Restore" moves it back to "To buy". Items of other people in "Recently deleted" have no button "Restore".

---

### User Story 18 - Templates (US-18) (Priority: P3)

As a family member, I want to save a list of items as a template, so that I can fill any of my lists with the same items in one click.

**Why this priority**: Speeds up repeat planning across lists; templates are private per user.

**Independent Test**: Save the items of a list as a template, use it in another list, and verify merge behaviour, privacy and deletion.

**Acceptance Scenarios**:

1. **US-18.1** In a list with Milk ×2 in `l` at 125 in `Dairy`, Bread that is bought and Eggs that are unavailable, Bob saves the template "Weekly": `201` with the trimmed name and only Milk with all its fields; an empty name returns `422`.
2. **US-18.2** Saving a list with nothing to buy returns `409`; a user who has not joined gets `403`; `GET /api/templates` returns Bob's templates to Bob and none of them to Anna.
3. **US-18.3** Bob uses the template in another list of his: the items appear there with Bob as author and with the quantity, unit, category, price and note of the template.
4. **US-18.4** Using a template with Milk ×2 where the user has Milk ×1 in the same unit gives one Milk ×3; using or deleting Anna's template returns `404` for Bob; an archived list returns `409`; a deleted template is gone.
5. **US-18.5** With Milk and Bread in "To buy", the user enters "Weekly" in "Template name" and clicks "Save as template": "Templates" shows `Weekly: 2 items`; "Delete template" removes it.
6. **US-18.6** "Use" next to the template adds its items to "To buy" without a page reload.

---

### User Story 19 - Urgent items (US-19) (Priority: P3)

As a family member, I want to mark what we need today, so that the shopper gets it even on a short trip.

**Why this priority**: A priority flag that changes ordering, merging and the summary.

**Independent Test**: Mark items urgent, verify they sort first in "To buy", the summary count, and the merge behaviour for trips and templates.

**Acceptance Scenarios**:

1. **US-19.1** A new item has `urgent` `false`; an item added with `true` returns it; the author changes it with `PATCH`; `"maybe"` or `null` returns `422`; someone else gets `403`.
2. **US-19.2** Adding an urgent Milk to the user's Milk makes it urgent; adding a Milk that is not urgent to it leaves it urgent; restoring an urgent Bread into a Bread that is not urgent makes that one urgent.
3. **US-19.3** With one urgent item to buy, one bought, one unavailable and one item that is not urgent, the summary has `urgent` 1; re-adding a trip with an urgent item gives an item that is not urgent.
4. **US-19.4** With Milk, Bread and Eggs in "To buy", the user clicks "Mark as urgent" on Eggs: the order is Eggs, Milk, Bread, and Eggs shows "Urgent"; "Not urgent" brings back the order Milk, Bread, Eggs.
5. **US-19.5** Another person's urgent item is first in "To buy" and shows "Urgent", but has neither of the two buttons.

---

### User Story 20 - Activity (US-20) (Priority: P3)

As a family member, I want to see who did what in the list, so that nobody has to ask who removed the milk.

**Why this priority**: Transparency log of all list actions; read-only view of stored events.

**Independent Test**: Perform the actions from the table and verify the activity entries, their order, subjects, the 50-entry limit, and that refused or no-op requests add nothing.

**Acceptance Scenarios**:

1. **US-20.1** Bob adds Milk, adds it again, deletes it and restores it: newest first, the entries are `item_restored`, `item_deleted`, `item_added`, `item_added`, each with Bob and Milk.
2. **US-20.2** Marking an item as bought, as unavailable and as available again, then as bought and as not bought adds one entry each; repeating the last request adds nothing.
3. **US-20.3** Carl joins twice and leaves, Anna removes Bob and, after Bob has joined again, hands the list over to Bob: `member_joined` once for each joining, `member_left` by Carl, `member_removed` by Anna with subject Bob, `shopper_changed` by Anna with subject Bob.
4. **US-20.4** Finishing a trip with Milk and Eggs, re-adding it, using the template "Weekly", renaming, archiving and restoring the list add exactly one entry each, with the subjects from the table.
5. **US-20.5** Refused requests (`403`, `409`, `422`) add no entry; a user who has not joined gets `403` from the activity; in an archived list it can be read.
6. **US-20.6** After 55 added items the activity has 50 entries, the last added item first.
7. **US-20.7** Bob adds Milk in the form: the first line of "Activity" is `Bob: added Milk`; after "Delete" on Milk it is `Bob: deleted Milk`, without a page reload.

---

### Edge Cases

- Unknown list, item or trip id: `404`. Unknown template: `404` (also for another user's template, to keep templates private).
- Existing resource but the user is neither the shopper nor a member of its list: `403` on every list-scoped request, including items, trips, summary, often bought, deleted, activity and templates use.
- Missing or unknown bearer token: `401` on every request except `POST /api/users`.
- Invalid input returns `422`: missing/empty/over-long names and titles, quantity 0, 100, 1.5 or "abc", note over 200 characters, category or unit outside the allowed values (including wrong case), price -1, 100001, 1.5 or "abc", budget 0 or over 10000000, comment text over 300 characters, `bought`/`unavailable`/`urgent` values that are not booleans (`"maybe"`, `null`), role `shopper`.
- Archived list: every write request (adding, changing, deleting items, marking bought or unavailable, finishing a trip, re-adding a trip, joining, using a template, restoring, commenting) returns `409` and changes nothing; reading the list, its items, trips, summary, often bought, deleted items, comments and activity works as before; saving a template works.
- Joining twice, or joining your own list: `200`, nothing changes, and no activity entry is added for the second join.
- Merging: only within the same list and same author, onto an item that is not bought, not unavailable and has the same unit; name match is case-insensitive after trimming; merged quantity is capped at 99.
- An item is never bought and unavailable at once: setting one flag clears the other; marking a bought item unavailable logs only `item_unavailable`, and marking an unavailable item bought logs only `item_bought`.
- Finishing a trip with no bought items: `409`, no trip, no changes at all (unavailable flags stay).
- Quantity bounds: 1 to 99; "Decrease quantity" is disabled at 1; merged quantity caps at 99.
- Price bounds: 0 to 100000 cents; budget bounds: 1 to 10000000 cents.
- Activity keeps only the last 50 entries, newest first.
- Handover: the former shopper becomes a member and comes last in `members`, as if they had just joined; items keep their authors and `bought` flags.
- A helper who leaves or is removed and joins again is a `member`, not a helper.
- A removed or left user loses access (`403`) and the list leaves their `GET /api/lists`, but their items stay in the list with their name; they may join again with the list ID.
- Restoring a deleted item that merges into an existing item: the merged item's `urgent` is true if either was urgent, and the deleted item and its comments are gone for good.
- Items from a past trip or from a template are never urgent; merged into an urgent item they leave it urgent.
- Trip items are a snapshot: later changes to the list do not change a trip, and saving a template copies the items at save time.
- Only one item's comments are open at a time in the UI; in an archived list the "Comments" button stays but there is no "Comment" field and no "Send" button.
- "To buy" shows urgent items first, keeping the previous order within urgent and non-urgent items, also when one category is shown.
- Unavailable items are excluded from `to_buy`, `bought` and `unpriced` in the summary, and from merging.
- A user may not remove the shopper; the shopper cannot leave (`409`); removing a non-member returns `404`.

## Requirements *(mandatory)*

### Functional Requirements

The functional requirements below transcribe the API and UI contracts of the stories exactly as written. The stories' acceptance criteria (above and in `stories/US-92.md`) are the testable outcomes of these requirements.

#### Contract basics (stories/CONTRACT.md)

- **FR-001**: All endpoints are under `/api` and exchange JSON. The UI is served at `GET /`.
- **FR-002**: There are no passwords. Every request except `POST /api/users` carries the header `Authorization: Bearer <token>`. A missing or unknown token returns `401`.
- **FR-003**: If a list, item or trip does not exist, the response is `404`. If it exists but the user is neither the shopper nor a member of its list, the response is `403`. Invalid input returns `422`.
- **FR-004**: Timestamps are ISO 8601 strings in UTC.
- **FR-005**: Objects may contain fields not listed in a story; consumers ignore extra fields.
- **FR-006**: The UI keeps the token in `localStorage` under the key `shopping_token`. Labels, button texts and list names are exactly as written in the story.
- **FR-007**: Every field has a `<label>` (or `aria-label`) and every named list an `aria-label`, so elements can be found by accessible name and role. The page updates without a full reload after any action.

#### US-01 Users and shared lists

- **FR-008**: `POST /api/users` with `{"name": string}` returns `201` and `{"id": int, "name": string, "token": string}`. It needs no token. The name is trimmed and must be 1 to 40 characters. The token is random and at least 16 characters long.
- **FR-009**: `GET /api/me` returns `200` and `{"id": int, "name": string}` of the current user.
- **FR-010**: `POST /api/lists` with `{"title": string}` creates a list whose shopper is the current user and returns `201` and the list. The title is trimmed and must be 1 to 60 characters.
- **FR-011**: List: `{"id": string, "title": string, "owner_id": int, "owner_name": string}`. The list id is random, URL-safe and at least 8 characters long, so that it cannot be guessed.
- **FR-012**: `GET /api/lists` returns `200` and the lists the current user owns or has joined, in creation order.
- **FR-013**: `POST /api/lists/{id}/join` makes the current user a member and returns `200` and the list. Joining again, or joining your own list, also returns `200` and changes nothing.
- **FR-014**: `GET /api/lists/{id}` returns `200` and the list with `"members": [{"id": int, "name": string}]`: everyone in the list, the shopper first, then members in joining order.
- **FR-015** (UI): Without a token the page shows a text field "Your name" and a button "Start". "Start" registers the user and saves the token.
- **FR-016** (UI): Signed-in users see their name, a text field "List title" with a button "Create list", a text field "List ID" with a button "Join list", and a list named "My lists" with one list item per list: its title and a button "Open".
- **FR-017** (UI): "Open" shows the list: its title as a heading and its ID as text, so that the shopper can copy it.

#### US-02 Items in a list

- **FR-018**: `GET /api/lists/{id}/items` returns `200` and all items of the list, from every author, in creation order.
- **FR-019**: `POST /api/lists/{id}/items` with `{"name": string, "quantity": int, "note": string}` adds an item by the current user and returns `201` and the item. `quantity` and `note` are optional.
- **FR-020**: Item: `{"id": int, "name": string, "quantity": int, "note": string | null, "author_id": int, "author_name": string, "created_at": string}`.
- **FR-021**: `name` is trimmed and must be 1 to 100 characters. `quantity` is an integer from 1 to 99, default 1. `note` is up to 200 characters, default `null`.
- **FR-022**: Only the shopper and members of the list may read and add items.
- **FR-023** (UI): An open list shows a text field "Item name", a number field "Quantity" (default 1), a text field "Note" and a button "Add".
- **FR-024** (UI): Inside an open list, the page shows the items under the fixed heading "To buy", which is not the title of the user's list. It is a list element with the accessible name "To buy", with one list item per item, showing the name, the author's name and the note, if any. The name is shown as `Milk (3)` when the quantity is greater than 1, and as `Milk` when it is 1.
- **FR-025** (UI): After "Add" the new item appears, "Item name" and "Note" are cleared and "Quantity" goes back to 1.

#### US-03 Edit and delete your own items

- **FR-026**: `PATCH /api/items/{id}` with any of `"name"`, `"quantity"`, `"note"` returns `200` and the updated item. Fields not in the body stay unchanged. `"note": null` clears the note. Validation is the same as in US-02.
- **FR-027**: `DELETE /api/items/{id}` returns `204`.
- **FR-028**: Only the author of the item may change or delete it. Anyone else, the shopper included, gets `403`. An unknown item id returns `404`.
- **FR-029** (UI): The user's own items in "To buy" have buttons "Increase quantity", "Decrease quantity" and "Delete". "Decrease quantity" is disabled when the quantity is 1. Items of other people have none of these buttons.

#### US-04 The shopper marks items as bought

- **FR-030**: Items also contain `"bought": bool`, `false` for new items.
- **FR-031**: `PUT /api/items/{id}/bought` with `{"bought": bool}` sets the flag and returns `200` and the item. Only the shopper of the item's list may do this, for any item in it; anyone else gets `403`. (From US-13, helpers may do this too.)
- **FR-032** (UI): For the shopper, each item has a checkbox. Checking it moves the item from "To buy" to a second list named "Bought"; unchecking moves it back. Members see the "Bought" list too, but no checkboxes.

#### US-05 Finish a shopping trip

- **FR-033**: `POST /api/lists/{id}/trips` finishes a trip: every bought item of the list becomes an item of a new trip and is removed from the list; items that are not bought stay. Returns `201` and the trip. Only the shopper may do this; members get `403`. (From US-13, helpers may do this too.) If no item is bought, it returns `409` and changes nothing.
- **FR-034**: `GET /api/lists/{id}/trips` returns `200` and all trips of the list, newest first. The shopper and members may read it.
- **FR-035**: Trip: `{"id": int, "finished_at": string, "items": [{"name": string, "quantity": int, "note": string | null, "author_name": string}]}`.
- **FR-036** (UI): The shopper sees a button "Finish shopping", disabled while "Bought" is empty. Members do not see it. (From US-13, helpers see it too.)
- **FR-037** (UI): Everyone in the list sees a list named "History" with one list item per trip, newest first. Each shows the UTC date of `finished_at` as `YYYY-MM-DD` and the number of items as "1 item" or "N items".
- **FR-038** (UI): After "Finish shopping", "Bought" is empty and the new trip is at the top of "History", without a page reload.

#### US-06 Merge duplicates and re-add from history

- **FR-039**: `POST /api/lists/{id}/items` with a name equal to an item that is not bought, in the same list and by the same author (case-insensitive, after trimming), does not create a new item. It adds the requested quantity to that item (at most 99) and returns `200` and the item; its note stays unchanged.
- **FR-040**: Items of other authors and bought items are never merged: the same name creates a new item with `201`.
- **FR-041**: `POST /api/trips/{id}/readd` adds every item of the trip to its list as items of the current user, with the same merge rule and the trip item's quantity and note. Returns `200` and all items of the list, as `GET /api/lists/{id}/items` does. The shopper and members may do this; others get `403`. An unknown trip id returns `404`.
- **FR-042** (UI): Adding a name the user already has in "To buy" updates that line instead of adding a second one.
- **FR-043** (UI): Each item in "History" has a button "Add all again". It puts the trip's items into "To buy" without a page reload.

#### US-07 Categories

- **FR-044**: Items also contain `"category": string`, one of `"Produce"`, `"Dairy"`, `"Bakery"`, `"Meat"`, `"Household"`, `"Other"`. Any other value, including another case, returns `422`.
- **FR-045**: `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept `category`. A new item without it gets `"Other"`. When a new request is merged into an existing item (US-06), the existing item keeps its category.
- **FR-046**: Trip items also contain `category`. "Add all again" (`POST /api/trips/{id}/readd`) adds items with the trip item's category.
- **FR-047** (UI): The add form has a select "Category" with the six categories in the order above, "Other" selected by default. After "Add" it goes back to "Other".
- **FR-048** (UI): Every item in "To buy" and "Bought" shows its category.
- **FR-049** (UI): Above "To buy" there is a select "Show category" with the option "All categories" first, then the six categories. Choosing a category leaves only items of that category in "To buy"; "All categories" shows all of them again. "Bought" always shows all bought items.

#### US-08 Prices and budget

- **FR-050**: Items also contain `"price": int | null`: the expected price of one unit in cents, from 0 to 100000. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept `price`; a new item without it gets `null`, and `"price": null` in `PATCH` clears it.
- **FR-051**: Lists also contain `"budget": int | null` in cents, `null` for new lists. `PATCH /api/lists/{id}` with `{"budget": int | null}` sets or clears it and returns `200` and the list. The budget is from 1 to 10000000. Only the shopper may do this; members get `403`.
- **FR-052**: `GET /api/lists/{id}/summary` returns `200` and `{"to_buy": int, "bought": int, "unpriced": int, "budget": int | null, "over_budget": bool}`. `to_buy` and `bought` are the sums of price × quantity of the items that are not bought and that are bought; items without a price count as 0. `unpriced` is the number of items in the list without a price. `over_budget` is `true` when there is a budget and `to_buy + bought` is greater than it. The shopper and members may read it. (From US-15 and US-19 the summary also excludes unavailable items and adds `"urgent"`.)
- **FR-053**: Trip items also contain `price`, and a trip also contains `"total": int`, the sum of price × quantity of its items.
- **FR-054** (UI): The add form has a number field "Price" for the price of one unit, in currency units with two decimals (`1.25` is 125 cents). It is empty by default, and empty means no price. After "Add" it is cleared.
- **FR-055** (UI): An item with a price shows it as `@ 1.25`.
- **FR-056** (UI): The open list shows the text `Total: 2.50`, the sum of `to_buy` and `bought`, always with two decimals and a dot.
- **FR-057** (UI): The shopper sees a number field "Budget" with a button "Save budget"; an empty field clears the budget. Members do not see them. If the list is over budget, the page shows the text "Over budget".

#### US-09 Members and list title

- **FR-058**: `PATCH /api/lists/{id}` also accepts `"title"`, with the same rules as when creating a list. Only the shopper may change it; members get `403`.
- **FR-059**: `DELETE /api/lists/{id}/members/{user_id}`: the shopper removes a member and gets `204`. If the user is not a member of the list, the response is `404`; the shopper cannot be removed this way. Members get `403`.
- **FR-060**: `POST /api/lists/{id}/leave`: a member leaves the list and gets `204`. The shopper gets `409`, as a list cannot stay without a shopper.
- **FR-061**: A user who was removed or left loses access to the list (`403`), and the list is no longer in their `GET /api/lists`. Their items stay in the list with their name. They may join again with the list ID.
- **FR-062** (UI): The open list shows a list named "Members" with one list item per person in the list, in the order of `members` (US-01), each with the person's name.
- **FR-063** (UI): For the shopper, every member in "Members" except the shopper has a button "Remove". Members see a button "Leave list". After it, the list closes and is no longer in "My lists".
- **FR-064** (UI): The shopper sees a text field "New title" with a button "Rename". After it, the heading and "My lists" show the new title.

#### US-10 Hand over the shopper role

- **FR-065**: `PUT /api/lists/{id}/owner` with `{"user_id": int}`: the shopper makes a member the new shopper and gets `200` and the list. The former shopper becomes a member and comes last in `members`, as if they had just joined. If `user_id` is not a member of the list, the response is `422`. Only the shopper may do this; members get `403`.
- **FR-066**: Everything only the shopper may do moves to the new shopper: marking items as bought, finishing trips, the budget, renaming the list and removing members. Items keep their authors and their `bought` flag.
- **FR-067** (UI): In "Members" the shopper is shown as `Anna (shopper)`.
- **FR-068** (UI): For the shopper, every member in "Members" also has a button "Make shopper". After it, the page shows the list as a member sees it: no checkboxes, no "Finish shopping", and the button "Leave list".

#### US-11 Often bought

- **FR-069**: `GET /api/lists/{id}/frequent` returns `200` and at most 5 entries `{"name": string, "trips": int, "quantity": int}`, made from all trips of the list. Trip items are grouped by name, case-insensitively; `name` is spelled as in the newest trip that has it. `trips` is the number of trips with the name, `quantity` the total quantity in them. Entries are sorted by `trips`, most first; then by `quantity`, most first; then by name, alphabetically and case-insensitively. The shopper and members may read it. (From US-14 the grouping is by name and unit and entries also contain `unit`.)
- **FR-070** (UI): The open list shows a list named "Often bought" with one list item per entry, in that order, as `Milk: 3 trips` or `Milk: 1 trip`, and a button "Add to list".
- **FR-071** (UI): "Add to list" adds the item with quantity 1 for the current user, with the same merge rule as adding it in the form (US-06). After "Finish shopping", "Often bought" is updated without a page reload.

#### US-12 Archive a list

- **FR-072**: Lists also contain `"archived": bool`, `false` for new lists. `PATCH /api/lists/{id}` also accepts `"archived"`. Only the shopper may change it; members get `403`.
- **FR-073**: An archived list is read-only. Adding, changing and deleting items, marking items as bought, finishing a trip, "Add all again" from its trips and joining the list return `409` and change nothing. Reading the list, its items, trips, summary and often bought items works as before.
- **FR-074**: Setting `"archived": false` restores the list, and everything works again. `GET /api/lists` still returns archived lists.
- **FR-075** (UI): "My lists" shows only lists that are not archived. Archived lists are in a list named "Archived lists", also with a button "Open".
- **FR-076** (UI): The shopper of an open list sees a button "Archive list", or "Restore list" if it is archived. After it, the list moves between "My lists" and "Archived lists" without a page reload.
- **FR-077** (UI): An open archived list shows the text "This list is archived." It has no "Item name" field, no checkboxes, no buttons on items, in "History" or in "Often bought", and no "Finish shopping".

#### US-13 Helpers

- **FR-078**: Every entry of `members` also contains `"role"`: `"shopper"`, `"helper"` or `"member"`. Whoever joins a list is a `"member"`.
- **FR-079**: `PUT /api/lists/{id}/members/{user_id}/role` with `{"role": "helper"}` or `{"role": "member"}` changes the role and returns `200` and the list with `members`. Any other role returns `422`. Only the shopper may do this; everyone else gets `403`. If the user is not in the list, or is its shopper, the response is `404`.
- **FR-080**: From now on helpers, like the shopper, may mark any item of the list as bought (US-04) and finish trips (US-05). Everything else only the shopper may do stays with the shopper, and helpers change and delete only their own items.
- **FR-081**: After a handover (US-10) the new shopper has the role `"shopper"`, and the former shopper is a `"member"`. A helper who leaves or is removed and joins again is a `"member"`.
- **FR-082** (UI): In "Members" a helper is shown as `Bob (helper)`.
- **FR-083** (UI): For the shopper, every member in "Members" also has a button "Make helper", or "Make member" if the person is a helper.
- **FR-084** (UI): Helpers see the checkboxes and "Finish shopping" as the shopper does. They see no other controls of the shopper, and like members they see "Leave list".

#### US-14 Units

- **FR-085**: Items also contain `"unit"`: `"pcs"`, `"kg"`, `"l"` or `"pack"`. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept it; a new item without it gets `"pcs"`. Any other value returns `422`.
- **FR-086**: Items are merged (US-06) only if the unit is the same too. The same name with another unit creates a new item with `201`.
- **FR-087**: Trip items also contain `unit`. Re-adding a trip uses the unit of the trip item, with the same merge rule.
- **FR-088**: Often bought (US-11) groups trip items by name and unit, and its entries also contain `unit`. Entries that are equal in everything else are sorted by unit, alphabetically.
- **FR-089** (UI): The add form has a select "Unit" with the options "pcs", "kg", "l", "pack" in this order, "pcs" selected by default. After "Add" it goes back to "pcs".
- **FR-090** (UI): Items in "pcs" are shown as before: `Milk`, `Milk (3)`. Items in another unit always show quantity and unit: `Flour (1 kg)`, `Flour (2 kg)`. This applies wherever an item is shown with its quantity.
- **FR-091** (UI): In "Often bought" an entry in another unit than "pcs" is shown as `Flour, kg: 2 trips`. "Add to list" adds the item in the unit of the entry.

#### US-15 Not available

- **FR-092**: Items also contain `"unavailable": bool`, `false` for new items. `PUT /api/items/{id}/unavailable` with `{"unavailable": bool}` sets it and returns `200` and the item. The shopper and helpers may do this for any item of the list; members get `403`. An archived list returns `409`.
- **FR-093**: An item is never bought and unavailable at once: marking it as unavailable sets `bought` to `false`, and marking it as bought sets `unavailable` to `false`.
- **FR-094**: Unavailable items do not count in the summary (US-08): not in `to_buy`, `bought` or `unpriced`.
- **FR-095**: A new request is never merged into an unavailable item; it creates a new item with `201`.
- **FR-096**: Finishing a trip (US-05) sets `unavailable` to `false` for all items that stay in the list, so that they are to be bought again. If the trip is refused with `409`, nothing changes.
- **FR-097** (UI): Unavailable items are in a list named "Not available" and not in "To buy". Everyone in the list sees it.
- **FR-098** (UI): For the shopper and helpers, every item in "To buy" has a button "Not available", and every item in "Not available" has a button "Back to list". Items in "Not available" have no checkbox and no other buttons.

#### US-16 Comments on items

- **FR-099**: `POST /api/items/{id}/comments` with `{"text": string}` adds a comment and returns `201` and `{"id": int, "text": string, "author_id": int, "author_name": string, "created_at": string}`. The text is trimmed and must be 1 to 300 characters.
- **FR-100**: `GET /api/items/{id}/comments` returns `200` and the comments of the item, oldest first.
- **FR-101**: The shopper and everyone in the list may read and write comments; others get `403`. In an archived list writing returns `409`, reading works.
- **FR-102**: Items also contain `"comments": int`, the number of their comments. Trip items also contain `"comments": [{"text": string, "author_name": string}]`, the comments the item had when the trip was finished, oldest first.
- **FR-103** (UI): Every item in "To buy" and "Bought" has a button "Comments", for everyone in the list. It opens the comments of that item on the same page: a list named "Comments" with one list item per comment, oldest first, with its text and the author's name, a text field "Comment" and a button "Send". Only one item's comments are open at a time.
- **FR-104** (UI): After "Send" the comment is in the list, and "Comment" is empty.
- **FR-105** (UI): An item with comments shows their number in its line as `1 comment` or `2 comments`; an item without comments shows nothing.
- **FR-106** (UI): In an archived list the button "Comments" stays and shows the comments, but there is no field "Comment" and no button "Send".

#### US-17 Restore deleted items

- **FR-107**: `DELETE /api/items/{id}` works as before, but the item can be restored. A deleted item is no longer an item of the list: it is not in the list's items, in the summary or in a trip, nothing is merged into it, and every request to it except restoring returns `404`.
- **FR-108**: `GET /api/lists/{id}/deleted` returns `200` and the deleted items of the list, the last deleted first. They have the fields of an item and `"deleted_at": string`. The shopper and everyone in the list may read it.
- **FR-109**: `POST /api/items/{id}/restore` puts a deleted item back with everything it had, its comments included, but with `bought` and `unavailable` `false`. It returns `200` and the item.
- **FR-110**: If the author already has an item to buy with the same name and unit, the restored quantity is added to that item by the merge rule (US-06, US-14), and the response is `200` and that item. The deleted item and its comments are then gone for good.
- **FR-111**: Only the author may restore an item; everyone else gets `403`. An id that is unknown or not deleted returns `404`. An archived list returns `409`.
- **FR-112** (UI): The open list shows a list named "Recently deleted" with one list item per deleted item, the last deleted first: name with quantity, and the author's name. Everyone in the list sees it.
- **FR-113** (UI): The user's own items in it have a button "Restore". It puts the item back without a page reload. An archived list has no "Restore" buttons.

#### US-18 Templates

- **FR-114**: `POST /api/lists/{id}/templates` with `{"name": string}` saves the items of the list that are still to be bought (not bought, not unavailable), from all authors, as a template of the current user, and returns `201` and the template. The name is trimmed and must be 1 to 60 characters. If there is nothing to buy, it returns `409`. Saving works in an archived list too.
- **FR-115**: Template: `{"id": int, "name": string, "items": [{"name": string, "quantity": int, "unit": string, "note": string | null, "category": string, "price": int | null}]}`, items in the order of the list. Later changes of the list do not change the template.
- **FR-116**: `GET /api/templates` returns `200` and the templates of the current user, in creation order.
- **FR-117**: `POST /api/lists/{id}/templates/{template_id}/use` adds all items of the template to the list as items of the current user, with the merge rule (US-06, US-14), and returns `200` and all items of the list, as `GET /api/lists/{id}/items` does. An archived list returns `409`.
- **FR-118**: `DELETE /api/templates/{id}` deletes a template and returns `204`.
- **FR-119**: The shopper and members of a list may save its items and use their templates in it; others get `403`. Templates are private: an unknown template and a template of another user both return `404`.
- **FR-120** (UI): The open list shows a text field "Template name" with a button "Save as template", and a list named "Templates" with one list item per template of the user, as `Weekly: 2 items` or `Weekly: 1 item`.
- **FR-121** (UI): Every template has a button "Use", which adds its items to the open list, and a button "Delete template". After each of these actions the page updates without a reload. An archived list has no "Use" buttons.

#### US-19 Urgent items

- **FR-122**: Items also contain `"urgent": bool`. `POST /api/lists/{id}/items` and `PATCH /api/items/{id}` accept it; a new item without it gets `false`.
- **FR-123**: When items are merged, by a new request or by restoring (US-17), the result is urgent if either of them was. Items that come from a past trip or from a template are not urgent. Merged into an urgent item, they leave it urgent.
- **FR-124**: The summary also contains `"urgent": int`, the number of urgent items still to be bought (not bought, not unavailable).
- **FR-125** (UI): An urgent item shows the text "Urgent" in its line.
- **FR-126** (UI): In "To buy" urgent items come first; within urgent and other items the order stays as it was. This also applies when one category is shown.
- **FR-127** (UI): The user's own items in "To buy" have a button "Mark as urgent", or "Not urgent" if the item is urgent. Items of other people have neither.

#### US-20 Activity

- **FR-128**: `GET /api/lists/{id}/activity` returns `200` and the last 50 entries of the list, newest first: `{"id": int, "at": string, "user_name": string, "action": string, "subject": string | null}`. `user_name` is the person who did it. The shopper and everyone in the list may read it, also in an archived list; others get `403`.
- **FR-129**: These actions add one entry each:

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

- **FR-130**: Each of these requests adds only its own entry: marking an unavailable item as bought adds only `item_bought`, and using a template adds no `item_added`.
- **FR-131**: A request that is refused or changes nothing adds no entry, for example joining twice or marking a bought item as bought. Everything not in the table adds no entry.
- **FR-132** (UI): The open list shows a list named "Activity" with one list item per entry, newest first, as `Bob: added Milk`: the person, a colon, the text of the action and, if there is one, the subject.
- **FR-133** (UI): Texts of the actions, in the order of the table: "added", "deleted", "restored", "bought", "not bought", "not available", "available again", "finished a trip", "added a trip again", "used template", "joined", "left", "removed", "made shopper", "renamed the list to", "archived the list", "restored the list".
- **FR-134** (UI): After any action on the page "Activity" is up to date without a page reload.

### Key Entities

- **User**: a person without a password, identified by a secret token. Attributes: `id`, `name` (trimmed, 1–40 characters), `token` (random, at least 16 characters).
- **List**: a shared shopping list with an unguessable string `id` (URL-safe, at least 8 characters), `title` (trimmed, 1–60 characters), `owner_id`/`owner_name` (the shopper), `budget` (cents or `null`), `archived` (bool). Membership: the shopper first, then members in joining order, each with `id`, `name` and `role` (`"shopper"`, `"helper"` or `"member"`). A list holds items, trips, templates' sources and an activity log.
- **Item**: one requested product in a list. Attributes: `id`, `name` (trimmed, 1–100 characters), `quantity` (1–99), `note` (up to 200 characters or `null`), `author_id`/`author_name`, `created_at`, `bought` (bool), `unavailable` (bool), `category` (one of `"Produce"`, `"Dairy"`, `"Bakery"`, `"Meat"`, `"Household"`, `"Other"`), `price` (cents per unit or `null`, 0–100000), `unit` (`"pcs"`, `"kg"`, `"l"`, `"pack"`), `urgent` (bool), `comments` (count). An item belongs to exactly one list and one author; it can be deleted (then restorable) and is shown in the lists "To buy", "Bought", "Not available" or "Recently deleted" depending on its state.
- **Comment**: a discussion message on one item: `id`, `text` (trimmed, 1–300 characters), `author_id`/`author_name`, `created_at`. Copied as a snapshot into trip items when a trip is finished.
- **Trip**: a finished shopping trip: `id`, `finished_at` (UTC), `total` (sum of price × quantity in cents), and snapshot `items` with `name`, `quantity`, `note`, `author_name`, `category`, `price`, `unit` and `comments` (`[{text, author_name}]`). Trips feed "History", "Often bought", re-adding and the summary of what was bought.
- **Template**: a private, reusable snapshot of a user's list items: `id`, `name` (trimmed, 1–60 characters), `items` with `name`, `quantity`, `unit`, `note`, `category`, `price`. Saved from the items still to be bought (not bought, not unavailable) of one list, in list order.
- **Deleted item**: an item removed from its list but kept for restoring: all item fields plus `deleted_at`. Excluded from items, summary, trips and merging until restored or merged away for good.
- **Activity entry**: one logged action in a list: `id`, `at` (UTC), `user_name` (the person who did it), `action` (one of the 17 codes in FR-129), `subject` (or `null`). Only the last 50 per list are returned.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every acceptance criterion US-01.1 through US-20.7 listed in `stories/US-92.md` passes exactly as written — 100% of the numbered criteria (120 criteria across the 20 stories).
- **SC-002**: A new visitor can go from an empty page to a shared, populated list without any instruction beyond the page itself: enter a name, click "Start", create a list, and a second person joins with only the list ID — each step achievable from the visible fields and buttons alone.
- **SC-003**: 100% of lists, items, trips, templates, budgets, deleted items and activity entries survive a server restart (verified by restarting the server and re-reading all data).
- **SC-004**: After the initial page load, every action on the page (add, edit, delete, buy, finish trip, join, leave, rename, archive, template use, comment, restore, urgent toggle) is reflected in the page without a full reload; a family member performs a full shopping cycle (add, tick, finish) with 0 manual reloads.
- **SC-005**: Access control holds for 100% of requests from a user who has not joined a list: every list-scoped request returns `401` or `403` and reveals no list data; a removed or left user immediately loses access.
- **SC-006**: Duplicate requests by the same author for the same name and unit collapse into a single line with quantity at most 99, consistently across adding in the form, re-adding a trip, using a template and restoring a deleted item.
- **SC-007**: A family can rebuild a weekly shopping list in at most a handful of interactions: one click per "Often bought" entry or one click per "Use" of a template restores its whole set of items.
- **SC-008**: The activity log answers "who did what": after any sequence of list actions, the newest-first activity shows exactly the actions from the FR-129 table — no missing entries for performed actions and no entries for refused or no-op requests.

## Assumptions

- The texts of US-01..US-20 in `stories/US-92.md` and `stories/CONTRACT.md` are complete and authoritative; this run is non-interactive, so no clarifications were requested and none were needed.
- The feature is one combined delivery: all 20 parts are built together, as the story states; priorities in this spec only document dependencies.
- Frontend: the vanilla variant per `stories/CONTRACT.md` and the project constitution — plain HTML, CSS and JavaScript in `static/` (`index.html`, `app.js`, `style.css`), no build step, UI served at `GET /`.
- Backend stack is fixed by the constitution: Python 3.13, FastAPI, pydantic 2, standard-library `sqlite3`; the database file path comes from `SHOPPING_DB` (default `shopping.db`), tables created at startup; only packages from `requirements.txt` are used.
- Authentication: no passwords; registration by name yields a bearer token; every request except `POST /api/users` uses `Authorization: Bearer <token>`; the token is stored in `localStorage` under `shopping_token` and survives page reloads.
- Timestamps are ISO 8601 strings in UTC; "History" shows only the UTC date part as `YYYY-MM-DD`; ordering by "creation order" and "joining order" follows the stored insertion order.
- Money is integer cents end to end; the UI shows currency with two decimals and a dot (`1.25` = 125 cents), an empty "Price"/"Budget" field means no price / cleared budget.
- Merged quantity is capped at 99: the result of merging is the sum, at most 99 (US-06.2: 98 + 5 = 99).
- The merge rule for restoring (US-17) and for template use (US-18) is the same as for adding: same list, same author, not bought, not unavailable, same unit, name case-insensitive after trimming.
- The activity log keeps the last 50 entries per list; older entries are not required to be retrievable.
- Trip items, template items and trip comment snapshots are frozen at creation time; later list changes do not alter them.
- Only the author may change, delete or restore an item; only the shopper (and, for bought/unavailable flags and finishing trips, helpers) may act on items of others — as stated per story.
- This stage writes only the specification documents in `specs/001-us-92/`; application code and tests are written only by `/speckit.implement`.
