# Implementation Plan: Family Shopping List (US-01..US-20)

**Branch**: `001-us-92` (feature id; no feature branch was created — git runs on `master`, the git extension hook is not configured) | **Date**: 2026-12-19 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-us-92/spec.md`, which copies every API path, HTTP status code, JSON field name and UI label verbatim from `stories/US-92.md` and `stories/CONTRACT.md` (constitution principle I: the stories are the source of truth).

## Summary

Build the complete family shopping list in one delivery (US-92 asks for US-01..US-20 together): a FastAPI backend in `app/` backed by SQLite via the standard library `sqlite3` module, and a plain HTML/CSS/JS single-page UI in `static/`. Users register without a password and get a bearer token; they create shared lists with unguessable IDs, join lists by ID, add item requests (quantity, unit, note, category, price, urgency, comments), shop (bought / not available / finish trip), browse trip history (re-add, often-bought statistics), administer lists (members, roles, handover, rename, archive), recover deleted items, save private per-user templates, and read an activity log. The existing skeleton (`app/main.py`, `app/db.py`, `app/routes.py`, `static/`) is extended, not rewritten (constitution principle III); the code is deliberately simple with no ORM and no extra layers (principle IV).

## Technical Context

**Language/Version**: Python 3.13 (3.13.18 installed); plain HTML/CSS/JavaScript (ES2020+, no build step)

**Primary Dependencies**: FastAPI 0.136.3, pydantic 2.13.4, uvicorn 0.49.0 (from `requirements.txt`; no other packages, no ORM, no pydantic v1 APIs)

**Storage**: SQLite via the standard library `sqlite3` module; database file from `SHOPPING_DB` (default `shopping.db`); tables created at startup if they do not exist; schema in [data-model.md](./data-model.md)

**Testing**: pytest 9.1.0 with `fastapi.testclient.TestClient` for API verification (constitution: never start a server in the foreground); playwright 1.65.3 / pytest-playwright available for UI checks

**Target Platform**: Linux server, started from the project root as `uvicorn app.main:app`; UI served at `GET /`

**Project Type**: web service + single-page web UI in one repository

**Performance Goals**: none stated by the stories; a small family uses one or a few lists, no pagination (spec Assumptions)

**Constraints**: fixed stack (constitution II); only packages in `requirements.txt`; labels, button texts, list names, API paths, status codes and JSON field names exactly as written in the stories; UI accessible names via `<label>`/`aria-label` and list `aria-label`s (CONTRACT.md); page updates without full reload after any action; all data survives a server restart

**Scale/Scope**: ~25 API endpoints, 9 entities (10 tables), one page with ~11 named sections; 120 acceptance criteria (US-01.1..US-20.7)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Requirement | Status |
|---|---|---|
| I. Stories are the source of truth | Every API path, status code, JSON field name and UI label copied verbatim from `stories/US-92.md` / `stories/CONTRACT.md` into spec, plan, contracts and code | PASS — spec quotes the stories verbatim; `contracts/api.md` and `contracts/ui.md` carry the same texts forward |
| II. Fixed stack | Python 3.13, FastAPI, pydantic 2, stdlib `sqlite3`; plain HTML/CSS/JS in `static/`; only `requirements.txt` packages; no ORM, no pydantic v1 | PASS — research.md D1–D5 stay inside the stack; no new packages |
| III. Keep what works | Extend existing code; do not rewrite; do not remove existing behavior | PASS — `main.py` (instance `app`, `/` route, static mount), `db.py` (`get_db()`) and the `static/` skeleton are kept as-is; `routes.py` grows from its empty router |
| IV. Simplicity | Smallest change; no extra layers, services or abstractions | PASS — one router module, one SQLite schema, one JS file; no service/repository layer (research.md D6) |
| V. Project structure | Root layout `app/`, `static/`, `tests/`, `specs/`, `stories/`; no `src/`/`backend/`; `app/main.py` defines `app` | PASS — Project Structure below uses the constitution tree |

No violations; Complexity Tracking is intentionally empty. **Gate result: PASS** (re-checked post-design, see end of Phase 1 note below).

## Project Structure

### Documentation (this feature)

```text
specs/001-us-92/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
│   ├── api.md           # every endpoint: paths, status codes, JSON shapes, rules
│   └── ui.md            # page contract: labels, sections, role-gated controls
├── checklists/
│   └── requirements.md  # (already written by /speckit.specify)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

Per constitution principle V (this tree, not the plan template options):

```text
app/
  main.py      # FastAPI instance `app`; started as `uvicorn app.main:app` from the project root;
               # serves / and /static; kept as-is, gains only the startup schema init
  db.py        # SQLite connection: get_db(); kept as-is
  routes.py    # all /api routes on the existing APIRouter, plus schema creation helpers
static/
  index.html   # page shell (kept), unchanged structure
  app.js       # the whole UI: state, API calls, rendering (extended from the skeleton)
  style.css    # minimal styling (extended from the skeleton)
tests/
  test_api.py  # pytest + TestClient coverage of the acceptance criteria (written by /speckit.implement)
specs/         # Spec Kit documents, one folder per feature
stories/       # the stories and CONTRACT.md (read only)
```

**Structure Decision**: Single-project web app following the constitution tree exactly. All API logic lives in `app/routes.py` (its comment invites more modules in `app/` if needed, but one module keeps the change smallest — principle IV). Table creation happens at app startup via a small helper in `routes.py` using `get_db()`; no migration tooling (the app starts empty, spec Assumptions). The UI stays one page rendered by `app.js` into `<main id="app">`.

## Complexity Tracking

> No Constitution Check violations — this section is intentionally empty.