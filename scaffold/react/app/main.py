"""Shopping list server. Run from the project root: uvicorn app.main:app

The UI is the React build in frontend/dist: run `npm run build` in frontend/ first.
"""

import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

DB_PATH = os.environ.get("SHOPPING_DB", "shopping.db")
DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"

app = FastAPI()


def get_db() -> sqlite3.Connection:
    # FastAPI may open the connection in one worker thread and use it in another.
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# API routes go here, under /api.


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(DIST_DIR / "index.html")


app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets", check_dir=False), name="assets")
