from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.infrastructure.database import (
    create_database,
    create_session_factory,
    create_sqlite_engine,
)


def create_app(database_url: str | None = None) -> FastAPI:
    """
    Factory used by uvicorn and tests alike.

    Tests pass an in-memory SQLite URL; production defaults to the file-based DB.
    """
    app = FastAPI(title="Clinic Inbox", version="0.1.0")

    db_url = database_url or os.environ.get("DATABASE_URL")
    engine = create_sqlite_engine(db_url) if db_url else create_sqlite_engine()
    create_database(engine)
    app.state.session_factory = create_session_factory(engine)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:4200"],
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    app.include_router(router)
    return app


app = create_app()
