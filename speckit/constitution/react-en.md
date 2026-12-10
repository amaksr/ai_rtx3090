# Family Shopping List Constitution

## Core Principles

### I. The stories are the source of truth

`stories/CONTRACT.md` and the story files in `stories/` define the required behavior. Copy every API path, HTTP status code, JSON field name and UI label from them into the spec, the plan and the code exactly as written, even though they are implementation details. Where a story conflicts with a template instruction, the story wins.

### II. Fixed stack

- Backend: Python 3.13, FastAPI, pydantic 2, the standard library `sqlite3` module. `app/main.py` defines the FastAPI instance `app`.
- Frontend: React 19 with Vite, JavaScript (JSX), no TypeScript. Source in `frontend/src/`; FastAPI serves the build output `frontend/dist/`.
- Use only the packages in `requirements.txt` and `frontend/package.json`. Do not install packages. Do not change `package.json`, `package-lock.json` or `vite.config.js`. No router, state library or CSS framework. Do not use pydantic v1 APIs, SQLAlchemy or any ORM.

### III. Keep what works

Earlier stories are already implemented. Extend the existing code; do not rewrite it and do not remove existing behavior.

### IV. Simplicity

Make the smallest change that satisfies the story. No extra layers, services or abstractions.

## Development Workflow

- Each `/speckit.*` command does only its own stage. `/speckit.specify`, `/speckit.plan` and `/speckit.tasks` write only into the feature folder under `specs/`; application code and tests are written only by `/speckit.implement`. When the stage's documents are written, report and stop.
- Runs are non-interactive: never ask questions and never wait for confirmation. Make informed guesses and record them under Assumptions.
- Work only inside this project directory.
- Never start a server in the foreground: a command that does not exit blocks the session. To check the API, use `fastapi.testclient.TestClient` in a short script or a pytest test. To check the frontend, run `npm run build` in `frontend/`.
- Run Python as `python`.

## Governance

This constitution overrides templates and defaults. It is not amended during a run.

**Version**: 1.1.0 | **Ratified**: 2026-12-09 | **Last Amended**: 2026-12-10
