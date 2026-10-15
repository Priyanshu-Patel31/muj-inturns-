"""API tests for registration, login and the auth decorators, against real MySQL."""
import pytest
from flask import jsonify
from sqlalchemy import text

from app.auth.decorators import roles_required
from app.auth.models import UserRole

PASSWORD = "correct-horse-battery"


def student_payload(**overrides):
    payload = {"email": "Priya@Example.com", "password": PASSWORD, "full_name": "Priya Sharma"}
    payload.update(overrides)
    return payload


def company_payload(**overrides):
    payload = {"email": "hr@acme.example", "password": PASSWORD, "company_name": "Acme Pvt Ltd"}
    payload.update(overrides)
    return payload


def db_scalar(engine, sql, **params):
    with engine.connect() as conn:
        return conn.execute(text(sql), params).scalar()


def db_exec(engine, sql, **params):
    with engine.begin() as conn:
        conn.execute(text(sql), params)


@pytest.fixture
def api(flask_db_app, engine):
    yield flask_db_app.test_client()
    db_exec(engine, "DELETE FROM users")  # cascades to students and companies


def register_student(api, **overrides):
    return api.post("/api/auth/register/student", json=student_payload(**overrides))


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_student_returns_token_and_creates_profile(api, engine):
    resp = register_student(api)
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["user"]["email"] == "priya@example.com"
    assert body["user"]["role"] == "student"
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 3600
    assert "password" not in resp.get_data(as_text=True)
    name = db_scalar(
        engine,
        "SELECT s.full_name FROM students s JOIN users u ON u.id = s.user_id WHERE u.email = :e",
        e="priya@example.com",
    )
    assert name == "Priya Sharma"


def test_register_company_creates_company_profile(api, engine):
    resp = api.post("/api/auth/register/company", json=company_payload())
    assert resp.status_code == 201
    assert resp.get_json()["user"]["role"] == "company"
    name = db_scalar(
        engine,
        "SELECT c.name FROM companies c JOIN users u ON u.id = c.user_id WHERE u.email = :e",
        e="hr@acme.example",
    )
    assert name == "Acme Pvt Ltd"


def test_password_is_stored_hashed(api, engine):
    register_student(api)
    stored = db_scalar(engine, "SELECT password_hash FROM users WHERE email = :e", e="priya@example.com")
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


def test_duplicate_email_returns_409_ignoring_case(api):
    assert register_student(api, email="priya@example.com").status_code == 201
    resp = register_student(api, email="PRIYA@EXAMPLE.COM")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "conflict"


def test_extra_fields_are_rejected_so_role_cannot_be_chosen(api, engine):
    resp = register_student(api, role="admin")
    assert resp.status_code == 422
    fields = {d["field"] for d in resp.get_json()["error"]["details"]}
    assert "role" in fields
    assert db_scalar(engine, "SELECT COUNT(*) FROM users") == 0


def test_invalid_input_returns_422_without_echoing_the_password(api):
    resp = register_student(api, email="not-an-email", password="hunter2", full_name="")
    assert resp.status_code == 422
    fields = {d["field"] for d in resp.get_json()["error"]["details"]}
    assert fields == {"email", "password", "full_name"}
    assert "hunter2" not in resp.get_data(as_text=True)


def test_non_json_body_returns_422(api):
    resp = api.post("/api/auth/login", data="email=a", content_type="text/plain")
    assert resp.status_code == 422
    assert resp.get_json()["error"]["code"] == "validation_error"


def test_login_success_normalises_email(api):
    registered = register_student(api).get_json()
    resp = api.post("/api/auth/login", json={"email": "  PRIYA@example.com ", "password": PASSWORD})
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["access_token"]
    assert body["user"]["id"] == registered["user"]["id"]


def test_login_failures_are_indistinguishable(api):
    register_student(api)
    wrong_password = api.post(
        "/api/auth/login", json={"email": "priya@example.com", "password": "wrong-password-123"}
    )
    unknown_email = api.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.get_json()["error"]["message"] == unknown_email.get_json()["error"]["message"]
    assert wrong_password.get_json()["error"]["code"] == unknown_email.get_json()["error"]["code"]


def test_inactive_user_cannot_log_in(api, engine):
    register_student(api)
    db_exec(engine, "UPDATE users SET is_active = 0 WHERE email = :e", e="priya@example.com")
    resp = api.post("/api/auth/login", json={"email": "priya@example.com", "password": PASSWORD})
    assert resp.status_code == 401


def test_me_requires_a_token(api):
    resp = api.get("/api/auth/me")
    assert resp.status_code == 401
    assert resp.headers["WWW-Authenticate"] == "Bearer"


def test_me_returns_the_logged_in_user(api):
    token = register_student(api).get_json()["access_token"]
    resp = api.get("/api/auth/me", headers=bearer(token))
    assert resp.status_code == 200
    assert resp.get_json()["user"]["email"] == "priya@example.com"


def test_malformed_authorization_headers_are_rejected(api):
    for header in ["", "Bearer", "Token abc", "Bearer not-a-jwt"]:
        resp = api.get("/api/auth/me", headers={"Authorization": header})
        assert resp.status_code == 401, header


def test_token_of_a_deleted_user_is_rejected(api, engine):
    token = register_student(api).get_json()["access_token"]
    db_exec(engine, "DELETE FROM users WHERE email = :e", e="priya@example.com")
    assert api.get("/api/auth/me", headers=bearer(token)).status_code == 401


def test_token_of_a_deactivated_user_stops_working(api, engine):
    token = register_student(api).get_json()["access_token"]
    db_exec(engine, "UPDATE users SET is_active = 0 WHERE email = :e", e="priya@example.com")
    assert api.get("/api/auth/me", headers=bearer(token)).status_code == 401


def test_roles_required_allows_only_listed_roles(flask_db_app, api):
    # Routes must be added before the app handles its first request.
    @flask_db_app.get("/api/test/student-only")
    @roles_required(UserRole.STUDENT)
    def student_only():
        return jsonify(ok=True)

    student_token = register_student(api).get_json()["access_token"]
    company_token = api.post("/api/auth/register/company", json=company_payload()).get_json()["access_token"]

    assert api.get("/api/test/student-only").status_code == 401
    assert api.get("/api/test/student-only", headers=bearer(student_token)).status_code == 200
    forbidden = api.get("/api/test/student-only", headers=bearer(company_token))
    assert forbidden.status_code == 403
    assert forbidden.get_json()["error"]["code"] == "forbidden"