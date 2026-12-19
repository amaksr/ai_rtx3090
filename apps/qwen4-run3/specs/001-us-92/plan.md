# Implementation Plan: US-92 Family shopping list (US-01..US-20)

**Branch**: `001-us-92` | **Date**: 2026-12-19 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-us-92/spec.md`, sourced from `stories/US-92.md` and `stories/CONTRACT.md`.

## Summary

Build the whole family shopping list feature (US-01..US-20) as one delivery on top of the existing skeleton: a FastAPI backend in `app/` backed by SQLite through the standard library `sqlite3`, and a build-free vanilla frontend in `static/`. The backend implements 31 JSON endpoints under `/api`: users with bearer tokens, shared lists with shopper/helper/member roles, items with a merge rule, bought/unavailable flags, shopping trips with history and re-add, categories, units, prices and budget, comments, private templates, urgent items, soft-deleted items with restore, and a per-list activity log. The single-page UI exposes every label exactly as written in the stories and updates without a full reload.

Per constitution principle I, every API path, HTTP status code, JSON field name and UI label is copied verbatim from the stories into the contracts (`contracts/api.md`, `contracts/ui.md`). Phase 0 research resolved the remaining design choices (validation/error strategy, soft delete, ordering, activity logging, snapshots, frontend structure) — see `research.md`. Phase 1 produced `data-model.md`, the endpoint and UI contracts, and `quickstart.md`.

## Technical Context

**Language/Version**: Python 3.13 (constitution II); frontend: plain HTML/CSS/JS, no build step.

**Primary Dependencies**: FastAPI 0.136.3, pydantic 2.13.4, uvicorn 0.49.0; stdlib `sqlite3`, `secrets`, `json`, `datetime`. Testing per `requirements.txt`: pytest 9.1.0, httpx 0.28.1, playwright 1.65.3, pytest-playwright 0.10.0. No ORM, no pydantic v1 APIs, no new packages.

**Storage**: One SQLite database file; path from environment variable `SHOPPING_DB` (default `shopping.db`); tables created at startup if they do not exist (`stories/CONTRACT.md`).

**Testing**: pytest with httpx `TestClient` for the API; pytest-playwright for UI acceptance criteria. Tests are written by the implement stage, not this stage.

**Target Platform**: Single-instance server, started as `uvicorn app.main:app` from the project root; modern evergreen browsers.

**Project Type**: Web service (JSON API under `/api`) plus a static web UI served at `GET /`.

**Performance Goals**: NEEDS CLARIFICATION → resolved in `research.md` (R8): no targets are stated anywhere; single family, one SQLite file, no concurrency requirement — ordinary per-request handling suffices.

**Constraints**: The exact story contract: `401` missing/unknown token; `404` unknown id; `403` known but not accessible; `422` invalid input; `409` state conflict; ISO 8601 UTC timestamps; extra fields ignored; money in integer cents; quantity 1–99 with a cap on merge; activity log capped at the newest 50 entries; UI labels and accessible names verbatim.

**Scale/Scope**: NEEDS CLARIFICATION → resolved in `research.md` (R8): a handful of users and lists, hundreds of items, modest activity history; 31 endpoints; one page with ~14 named lists/sections.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Check | Verdict |
|---|-----------|-------|---------|
| I | The stories are the source of truth | All paths, status codes, field names and labels are taken verbatim from `stories/US-92.md` and `stories/CONTRACT.md` into the spec, this plan and `contracts/`. Where the plan template conflicts (e.g. hiding implementation details), the story wins. | Pass |
| II | Fixed stack | FastAPI + pydantic 2 + stdlib `sqlite3`; plain `static/` frontend with no build step; only packages from `requirements.txt`; nothing installed. | Pass |
| III | Keep what works | The scaffold is extended, not rewritten: `app/main.py` and `static/index.html` stay as they are; `app/db.py` gains schema creation; `app/routes.py` gains the endpoints; `static/app.js` and `style.css` gain the UI. No existing behavior removed. | Pass |
| IV | Simplicity | No extra layers, services or abstractions: route handlers live in `app/routes.py` (further `app/` modules only if clearly needed), the whole UI is one `static/app.js`. The merge rule is one shared helper because four endpoints need identical semantics. | Pass |
| V | Project structure | The tree below is the constitution tree; there is no `src/` or `backend/` folder. | Pass |

**Gate verdict: PASS — no violations, nothing to justify.**

**Post-design re-check (after Phase 1)**: `data-model.md`, `contracts/api.md`, `contracts/ui.md` and `quickstart.md` were reviewed against the same gates: the data model stays within one SQLite file with plain tables; the contracts add no dependencies or layers; the quickstart uses `TestClient`/short scripts per the constitution (no foreground server). Verdict: **still PASS**.

## Project Structure

### Documentation (this feature)

```text
specs/001-us-92/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   ├── api.md
│   └── ui.md
├── checklists/
│   └── requirements.md  # from the specify stage
└── tasks.md             # Phase 2 output (/speckit.tasks — NOT created by this stage)
```

### Source Code (repository root)

```text
app/
├── __init__.py
├── main.py      # FastAPI instance `app`; mounts the router and static/ (exists — keep unchanged)
├── db.py        # get_db() (exists); gains CREATE TABLE IF NOT EXISTS schema init (extend)
└── routes.py    # APIRouter with prefix /api (exists, empty); gains all 31 endpoints (extend)
static/
├── index.html   # shell with <main id="app"> (exists — keep unchanged)
├── app.js       # the whole single-page UI (extend)
└── style.css    # page styles (extend)
```

**Structure Decision**: The constitution principle V tree. The scaffold from the `scaffold` commit is kept as-is where it works (`main.py`, `db.py`'s `get_db()`, `index.html`). The plan adds: schema creation in `db.py`; all request handlers in `routes.py` — splitting into further `app/` modules is allowed by the constitution but not planned up front; and the entire UI in `static/app.js` with one render function per view. No new top-level directories, no frontend build.

## Complexity Tracking

> No constitution violations to justify — this section is intentionally empty.