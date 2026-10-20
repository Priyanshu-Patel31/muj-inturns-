from pathlib import Path

import io
import zipfile
from xml.sax.saxutils import escape

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session
try:
    from testcontainers.community.mysql import MySqlContainer  # newer testcontainers
except ImportError:  # older versions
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

def _build_pdf(pages: list[str]) -> bytes:
    """A minimal valid PDF with one text line (or none) per page. For tests only."""
    objects: list[bytes] = []
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, text in enumerate(pages):
        content_id = 5 + 2 * i
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode() if text else b""
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>".encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_TYPES_XML = (
    '<?xml version="1.0"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'
)


def _build_docx(paragraphs: list[str], document_xml: bytes | None = None) -> bytes:
    """A minimal DOCX. Pass document_xml to craft a hostile or broken document."""
    if document_xml is None:
        body = "".join(f"<w:p><w:r><w:t>{escape(p)}</w:t></w:r></w:p>" for p in paragraphs)
        document_xml = (
            f'<?xml version="1.0"?><w:document xmlns:w="{_W_NS}"><w:body>{body}</w:body></w:document>'
        ).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", _TYPES_XML)
        archive.writestr("word/document.xml", document_xml)
    return buffer.getvalue()


@pytest.fixture
def make_pdf():
    return _build_pdf


@pytest.fixture
def make_docx():
    return _build_docx