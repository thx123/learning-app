from fastapi import FastAPI
from sqlalchemy import text

from . import accounts, courses, studio, suggestions
from .db import Db

app = FastAPI(title="Learning App API", version="0.1.0")
app.include_router(accounts.router)
app.include_router(courses.router)
app.include_router(studio.router)
app.include_router(suggestions.router)


@app.get("/health")
def health(db: Db) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
