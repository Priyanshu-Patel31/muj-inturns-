"""Phase 3 tests: factory, config safety, errors, headers, CORS, health."""
import re

import pytest
from flask import jsonify, request

from app import create_app
from app.common.errors import NotFoundError

DB_URL = "mysql+pymysql://nobody:x@127.0.0.1:1/none?charset=utf8mb4"
STRONG_SECRET = "x" * 40


def test_liveness_returns_ok(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_responses_carry_request_id_and_security_headers(client):
    resp = client.get("/api/health")
    assert re.fullmatch(r"[0-9a-f]{32}", resp.headers["X-Request-ID"])
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["Cache-Control"] == "no-store"


def test_safe_request_id_is_echoed_unsafe_is_replaced(client):
    ok = client.get("/api/health", headers={"X-Request-ID": "trace-123"})
    assert ok.headers["X-Request-ID"] == "trace-123"
    bad = client.get("/api/health", headers={"X-Request-ID": "bad id with spaces!"})
    assert re.fullmatch(r"[0-9a-f]{32}", bad.headers["X-Request-ID"])


def test_unknown_route_returns_json_404(client):
    resp = client.get("/api/nope")
    body = resp.get_json()
    assert resp.status_code == 404
    assert body["error"]["code"] == "not_found"
    assert body["error"]["request_id"] == resp.headers["X-Request-ID"]


def test_wrong_method_returns_json_405_with_allow_header(client):
    resp = client.post("/api/health")
    assert resp.status_code == 405
    assert resp.get_json()["error"]["code"] == "method_not_allowed"
    assert "GET" in resp.headers["Allow"]


def test_unhandled_exception_returns_generic_500(flask_app, client):
    def boom():
        raise RuntimeError("internal-detail-do-not-leak")

    flask_app.add_url_rule("/api/boom", "boom", boom)
    resp = client.get("/api/boom")
    text = resp.get_data(as_text=True)
    assert resp.status_code == 500
    assert resp.get_json()["error"]["code"] == "internal_error"
    assert "internal-detail-do-not-leak" not in text
    assert "Traceback" not in text


def test_app_error_maps_to_its_status_and_code(flask_app, client):
    def missing():
        raise NotFoundError("Role not found")

    flask_app.add_url_rule("/api/missing", "missing", missing)
    resp = client.get("/api/missing")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["message"] == "Role not found"


def test_oversized_body_returns_413(flask_app, client):
    flask_app.config["MAX_CONTENT_LENGTH"] = 10

    def echo():
        request.get_data()
        return jsonify(ok=True)

    flask_app.add_url_rule("/api/echo", "echo", echo, methods=["POST"])
    resp = client.post("/api/echo", data=b"x" * 100)
    assert resp.status_code == 413
    assert resp.get_json()["error"]["code"] == "payload_too_large"


def test_cors_allows_configured_origin_only(client):
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    denied = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "Access-Control-Allow-Origin" not in denied.headers


def test_db_health_returns_503_when_database_unreachable(client):
    resp = client.get("/api/health/db")
    assert resp.status_code == 503
    assert resp.get_json() == {"status": "unavailable"}


def test_db_health_ok_with_real_mysql(flask_db_app):
    resp = flask_db_app.test_client().get("/api/health/db")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def _production_app(**overrides):
    settings = {
        "DATABASE_URL": DB_URL,
        "JWT_SECRET": STRONG_SECRET,
        "CORS_ORIGINS": ["https://app.example.edu"],
    }
    settings.update(overrides)
    return create_app("production", **settings)


def test_production_rejects_weak_jwt_secret():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        _production_app(JWT_SECRET="change_me")


def test_production_rejects_wildcard_cors():
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        _production_app(CORS_ORIGINS=["*"])


def test_production_accepts_strong_settings():
    assert _production_app().config["APP_ENV"] == "production"


def test_unset_app_env_is_rejected(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    with pytest.raises(RuntimeError, match="APP_ENV"):
        create_app()    