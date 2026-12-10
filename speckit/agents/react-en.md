# Project

Family shopping list: FastAPI backend in `app/`, React frontend in `frontend/`. Work follows Spec Kit: its scripts and templates are in `.specify/`, the documents in `specs/`.

## Paths

- The project root is the current working directory. Use paths relative to it, with forward slashes: `app/main.py`, `specs/001-us-01/plan.md`, `.specify/scripts/bash/setup-plan.sh`.
- Never use a path outside the project root: no `..`, no absolute path that leaves it.
- `.specify/` is a hidden folder: a file search may skip it, so open its files by their exact path.
- Run Spec Kit scripts with bash from the project root: `bash .specify/scripts/bash/<script>.sh ...`.
- Run Python as `python`; the packages from `requirements.txt` are installed.

## Layout

```text
app/
  main.py      the FastAPI instance `app`; started as `uvicorn app.main:app` from the project root
  db.py        SQLite connection: get_db()
  routes.py    API routes: APIRouter with prefix /api, included in main.py
frontend/
  src/         React components (App.jsx, main.jsx, style.css)
  dist/        build output of `npm run build`, served by FastAPI
tests/         the project's own tests, if any
specs/         Spec Kit documents, one folder per feature
stories/       the stories and CONTRACT.md (read only)
```

There is no `src/` or `backend/` folder.
