"""API routes. Paths are relative to the /api prefix: @router.post("/users") serves POST /api/users."""

from fastapi import APIRouter

from app.db import get_db  # noqa: F401

router = APIRouter(prefix="/api")

# API routes go here, or in more modules in app/ included from app/main.py.
