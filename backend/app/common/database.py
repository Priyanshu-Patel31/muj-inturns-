"""Per-request database session handling."""
from flask import Flask, current_app, g
from sqlalchemy.orm import Session

from app.config import build_database_url
from app.extensions import create_db_engine, create_session_factory


def init_db(app: Flask) -> None:
    url = app.config.get("DATABASE_URL") or build_database_url()
    engine = create_db_engine(url)  # lazy: does not connect yet
    app.extensions["db_engine"] = engine
    app.extensions["db_session_factory"] = create_session_factory(engine)
    app.teardown_appcontext(close_db)


def get_db() -> Session:
    """Return this request's session, creating it on first use."""
    if "db_session" not in g:
        g.db_session = current_app.extensions["db_session_factory"]()
    return g.db_session


def close_db(_exc: BaseException | None = None) -> None:
    """Runs after every request. close() rolls back any uncommitted transaction."""
    session = g.pop("db_session", None)
    if session is not None:
        session.close()