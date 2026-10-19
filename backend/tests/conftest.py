from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session
from testcontainers.mysql import MySqlContainer
from sqlalchemy import text

from app import create_app
from app.config import build_database_url
from app.extensions import create_db_engine

BACKEND_DIR = Path(__file__).resolve().parents[1]
# Nothing listens on port 1, so connections are refused immediately.
UNREACHABLE_DB_URL = "mysql+pymysql://nobody:x@127.0.0.1:1/none?charset=utf8mb4"


@pytest.fixture(scope="session")
def engine():
    with MySqlContainer(
        "mysql:8.4", username="test_user", password="test_pass", dbname="test_db"
    ) as mysql:
        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("DB_HOST", mysql.get_container_host_ip())
            mp.setenv("DB_PORT", str(mysql.get_exposed_port(3306)))
            mp.setenv("DB_NAME", "test_db")
            mp.setenv("DB_USER", "test_user")
            mp.setenv("DB_PASSWORD", "test_pass")

            cfg = Config(str(BACKEND_DIR / "alembic.ini"))
            cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
            command.upgrade(cfg, "head")

            eng = create_db_engine(build_database_url())
            yield eng
            eng.dispose()


@pytest.fixture
def session(engine):
    with Session(engine) as db:
        yield db
        db.rollback()  # undo everything the test wrote


@pytest.fixture
def flask_app():
    """App whose database is unreachable: fast, and enough for non-DB tests."""
    return create_app("testing", DATABASE_URL=UNREACHABLE_DB_URL)


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


@pytest.fixture
def flask_db_app(engine):
    """App connected to the real throwaway MySQL container."""
    url = engine.url.render_as_string(hide_password=False)
    return create_app("testing", DATABASE_URL=url)
@pytest.fixture
def api(flask_db_app, engine):
    """Test client on the real-MySQL app. Deletes all users afterwards (cascades)."""
    yield flask_db_app.test_client()
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))


@pytest.fixture
def make_account(api):
    """Factory: register an account and return ready-to-use auth headers."""

    def _make(email="priya@example.com", kind="student"):
        if kind == "student":
            url = "/api/auth/register/student"
            body = {"email": email, "password": "correct-horse-battery", "full_name": "Priya Sharma"}
        else:
            url = "/api/auth/register/company"
            body = {"email": email, "password": "correct-horse-battery", "company_name": "Acme Pvt Ltd"}
        resp = api.post(url, json=body)
        assert resp.status_code == 201
        return {"Authorization": f"Bearer {resp.get_json()['access_token']}"}

    return _make