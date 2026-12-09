# Contract for all stories

Every story builds on this contract. The acceptance tests rely on it.

## Project layout

Paths are relative to the implementation root (for example `local/gpt-oss/vanilla/`).

- `app/main.py` defines the FastAPI instance `app`. The tests start it with `uvicorn app.main:app` from the implementation root.
- The SQLite database file path comes from the environment variable `SHOPPING_DB` (default `shopping.db`). Create tables at startup if they do not exist. Use only the standard library `sqlite3` module.
- The UI is served at `GET /`.
  - `vanilla` variant: static files in `static/` (`index.html`, `app.js`, `style.css`), no build step.
  - `react` variant: source in `frontend/src/`, build output in `frontend/dist/`, served by FastAPI. The tests run after `npm run build`.

## Users and access

- There are no passwords. A user registers with a name and gets a secret token.
- Every request except `POST /api/users` carries the header `Authorization: Bearer <token>`. A missing or unknown token returns `401`.
- The user who creates a list is its shopper. Other users join a list by its ID and become its members.
- If a list, item or trip does not exist, the response is `404`. If it exists but the user is neither the shopper nor a member of its list, the response is `403`.
- Members and the shopper may change and delete only the items they added themselves.

## API

- All endpoints are under `/api` and exchange JSON.
- Invalid input returns `422`.
- Timestamps are ISO 8601 strings in UTC.
- Objects may contain fields not listed in a story; the tests ignore extra fields.

## UI

- The UI keeps the token in `localStorage` under the key `shopping_token`.
- Labels, button texts and list names are exactly as written in the story.
- The tests find elements by accessible name and role: give every field a `<label>` (or `aria-label`), and every named list an `aria-label`.
- The page updates without a full reload after any action.

## Packages

Use only the Python packages from `requirements.txt` and, for `react`, the packages already in `frontend/package.json`. Do not install anything else.
