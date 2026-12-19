# Implementation Plan: Family Shopping List (US-01..US-20)

**Branch**: `001-us-92` | **Date**: 2026-12-19 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-us-92/spec.md`, which transcribes `stories/US-92.md` and `stories/CONTRACT.md` exactly (constitution Principle I: the stories are the source of truth).

## Summary

Build the complete family shopping list — all 20 user stories US-01..US-20 delivered together — as a FastAPI JSON API under `/api` plus a no-build vanilla HTML/CSS/JS single page served at `GET /`. The domain: passwordless users identified by bearer tokens; shared lists with an unguessable string id, a shopper (owner), helpers and members; items with quantity, note, category, unit, price, bought/unavailable/urgent flags, author-only edit/delete with soft delete and restore; merging of duplicate requests; finished shopping trips as frozen snapshots feeding history, "often bought" and re-adding; per-user private templates; a budget with an over-budget indicator; item comments; and a 50-entry activity log per list.

Technical approach (from `research.md`): one SQLite database created at startup via the standard-library `sqlite3` module (`SHOPPING_DB`, default `shopping.db`); all endpoints and their shared helpers (auth, access checks, merge rule, activity logging) live in the existing `app/routes.py` module; request bodies are validated with pydantic 2 models so every invalid input returns FastAPI's native `422`; authorization and existence checks are small helper functions returning the exact status codes the stories demand (`401` → `404` → `403` → `409` order); trip items are stored in a `trip_items` table (queryable for "often bought") with comment snapshots as JSON, template items as JSON; the frontend is one `static/app.js` with a state object, a `fetch` wrapper that attaches the token from `localStorage` (`shopping_token`) and render functions per section, so every action updates the page without a reload and every field/list carries the exact label or `aria-label` the stories name.

## Technical Context

**Language/Version**: Python 3.13 with FastAPI 0.136.3, pydantic 2.13.4, uvicorn 0.49.0; frontend is plain HTML/CSS/JavaScript with no build step.

**Primary Dependencies**: only the packages in `requirements.txt` — `fastapi`, `uvicorn`, `pydantic` at runtime; `pytest`, `httpx`, `playwright`, `pytest-playwright` for tests. Standard library: `sqlite3`, `secrets`, `datetime`, `json`, `os`. No ORM, no SQLAlchemy, no new packages.

**Storage**: SQLite file, path from environment variable `SHOPPING_DB` (default `shopping.db`), accessed per request with `get_db()` from `app/db.py`; all tables created at startup if they do not exist (`CREATE TABLE IF NOT EXISTS`).

**Testing**: `pytest` with `fastapi.testclient.TestClient` for API tests and `pytest-playwright` for UI tests (written in the implement stage, not here). Per the constitution, no server is ever started in the foreground; API checks run through `TestClient` in short scripts.

**Target Platform**: Linux server, single `uvicorn app.main:app` process started from the project root; browser for the UI.

**Project Type**: web service (JSON API) with a static web UI served by the same FastAPI app.

**Performance Goals**: none stated in the stories; family scale (a handful of users per list, hundreds of items). Plain SQL queries and a full re-render of the open list after each action are sufficient; no tuning required.

**Constraints**: exact API paths, HTTP status codes, JSON field names, UI labels and list names copied from `stories/` (Principle I); only `requirements.txt` packages; no build step; the page must update without a full reload after any action; every field has a `<label>`/`aria-label` and every named list an `aria-label`; the token lives in `localStorage` under `shopping_token`; timestamps are ISO 8601 UTC strings; all money is integer cents.

**Scale/Scope**: 31 API endpoints, 7 stored entities (user, list, membership, item, comment, trip, template) plus activity entries, and a single-page UI with 12 named lists/sections ("My lists", "Archived lists", "To buy", "Bought", "Not available", "Recently deleted", "Members", "History", "Often bought", "Templates", "Activity", "Comments").

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design — see end of this section.*

- **Principle I — Stories are the source of truth**: `contracts/api.md` and `contracts/ui.md` copy every path, status code, field name and label from `stories/US-92.md` and `stories/CONTRACT.md` verbatim; the plan defers to the stories on any conflict. **PASS**
- **Principle II — Fixed stack**: Python 3.13 + FastAPI + pydantic 2 + standard-library `sqlite3`; frontend is plain HTML/CSS/JS in `static/` with no build step; no packages beyond `requirements.txt`; no pydantic v1 APIs, no ORM. **PASS**
- **Principle III — Keep what works**: the existing skeleton (`app/main.py` with instance `app`, `app/db.py` with `get_db()`, `app/routes.py` with the `/api` router, `static/index.html|app.js|style.css`) is extended, not replaced; no existing behavior is removed. The skeleton currently contains no story endpoints, so all behavior is new code inside the existing structure. **PASS**
- **Principle IV — Simplicity**: no service/repository layers; one routes module with helper functions; JSON snapshot columns where a relational table would add nothing (template items, trip comment snapshots); no caching, no abstraction beyond the merge/access helpers the stories themselves force. **PASS**
- **Principle V — Project structure**: the Project Structure section below uses the constitution's tree (`app/`, `static/`, `tests/`, `specs/`, `stories/`), not the plan template's options. **PASS**

**Gate result**: no violations, no justifications needed. Re-checked after Phase 1 design: `data-model.md`, `contracts/` and `quickstart.md` stay within the fixed stack and structure and copy the story contracts exactly — **PASS**.

## Project Structure

### Documentation (this feature)

```text
specs/001-us-92/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
│   ├── api.md           # REST API contract (paths, statuses, fields)
│   └── ui.md            # UI contract (labels, structure, behavior)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
app/
├── __init__.py
├── main.py      # FastAPI instance `app`; serves GET / and /static; includes the router;
│                # initializes the database schema at startup
├── db.py        # get_db() (existing) + schema SQL: CREATE TABLE IF NOT EXISTS for all tables
└── routes.py    # ALL /api endpoints plus shared helpers: current-user resolution (401),
                 # list access check (404/403), archived check (409), merge rule,
                 # item/list/trip/template serialization, activity logging
static/
├── index.html   # page shell: <main id="app">, links style.css and app.js (existing)
├── app.js       # SPA logic: state (token, lists, open list, UI state), fetch wrapper with
│                # Authorization header, render functions per section, event handlers
└── style.css    # minimal styling (existing file, extended)
tests/           # pytest tests, written by /speckit.implement (none exist yet)
specs/           # Spec Kit documents, one folder per feature
stories/         # stories and CONTRACT.md (read only)
```

**Structure Decision**: the constitution's fixed tree, no `src/` or `backend/` folder. All 31 endpoints live in the single existing `app/routes.py` (Principle IV: smallest change, no extra layers); schema DDL lives in the existing `app/db.py` next to `get_db()`; startup schema initialization is wired in `app/main.py`. The frontend stays the three existing files in `static/`. This is exactly the tree in the constitution's Principle V.

## Complexity Tracking

> No Constitution Check violations — this section is intentionally empty.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| —         | —          | —                                   |