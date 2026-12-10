"""Shopping list server: the FastAPI instance `app`.

Run from the project root: uvicorn app.main:app (the tests start it this way).
The UI is the React build in frontend/dist: run `npm run build` in frontend/ first.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.routes import router

DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"

app = FastAPI()
app.include_router(router)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(DIST_DIR / "index.html")


app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets", check_dir=False), name="assets")
