# US-01a Users and shared lists: API

As a shopper, I want to create a shopping list and share its ID with my family, so that only they can add requests to it. This story builds the API only; the UI comes in US-01b.

## API

- `POST /api/users` with `{"name": string}` returns `201` and `{"id": int, "name": string, "token": string}`. It needs no token. The name is trimmed and must be 1 to 40 characters. The token is random and at least 16 characters long.
- `GET /api/me` returns `200` and `{"id": int, "name": string}` of the current user.
- `POST /api/lists` with `{"title": string}` creates a list whose shopper is the current user and returns `201` and the list. The title is trimmed and must be 1 to 60 characters.
- List: `{"id": string, "title": string, "owner_id": int, "owner_name": string}`. The list id is random, URL-safe and at least 8 characters long, so that it cannot be guessed.
- `GET /api/lists` returns `200` and the lists the current user owns or has joined, in creation order.
- `POST /api/lists/{id}/join` makes the current user a member and returns `200` and the list. Joining again, or joining your own list, also returns `200` and changes nothing.
- `GET /api/lists/{id}` returns `200` and the list with `"members": [{"id": int, "name": string}]`: everyone in the list, the shopper first, then members in joining order.

## Acceptance criteria

- **US-01.1** `POST /api/users` returns `201` with `id`, trimmed `name` and `token`; a missing or empty name, or one longer than 40 characters, returns `422`.
- **US-01.2** `GET /api/me` and `GET /api/lists` without a token or with a wrong token return `401`; with a valid token `GET /api/me` returns the user.
- **US-01.3** `POST /api/lists` returns `201` with a string `id` of at least 8 characters, the trimmed title and the current user as owner; two lists get different ids; an empty title or one longer than 60 characters returns `422`.
- **US-01.4** `GET /api/lists` returns only the lists the user owns or has joined.
- **US-01.5** After Bob joins Anna's list, it is in Bob's `GET /api/lists` and its `members` are Anna and Bob, even if Bob joins twice; joining an unknown id returns `404`; a user who has not joined gets `403` from `GET /api/lists/{id}`.
