# US-01b Users and shared lists: UI

As a shopper, I want to create a shopping list and share its ID with my family, so that only they can add requests to it. The API is already built (US-01a); this story builds the UI on top of it and does not change the API.

## API in place

- `POST /api/users` with `{"name": string}` returns `201` and `{"id", "name", "token"}`.
- `GET /api/me` returns `{"id", "name"}` of the current user.
- `POST /api/lists` with `{"title": string}` returns `201` and the list `{"id", "title", "owner_id", "owner_name"}`.
- `GET /api/lists` returns the lists the current user owns or has joined.
- `POST /api/lists/{id}/join` makes the current user a member and returns the list.
- `GET /api/lists/{id}` returns the list with `"members"`.

## UI

- Without a token the page shows a text field "Your name" and a button "Start". "Start" registers the user and saves the token.
- Signed-in users see their name, a text field "List title" with a button "Create list", a text field "List ID" with a button "Join list", and a list "My lists": a `<ul aria-label="My lists">` with one `<li>` per list, holding its title and a button "Open".
- "Open" shows the list: its title as a heading and its ID as text, so that the shopper can copy it.

## Acceptance criteria

- **US-01.6** A new visitor enters a name, clicks "Start", creates a list and sees it in "My lists"; opening it shows the title and the list ID; after a page reload the user is still signed in and the list is still there.
- **US-01.7** A signed-in user enters a list ID, clicks "Join list" and sees the list in "My lists".
