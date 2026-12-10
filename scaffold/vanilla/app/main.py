"""Shopping list server: the FastAPI instance `app`.

Run from the project root: uvicorn app.main:app (the tests start it this way).
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.routes import router

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app = FastAPI()
app.include_router(router)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
