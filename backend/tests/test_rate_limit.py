"""Rate limiting. The limiter is tested on its own, and the hook on a tiny stand-in app that has the
same endpoint names as the real auth blueprint (no database needed)."""
import logging

import pytest
from flask import Blueprint, Flask, jsonify, request

from app.common.rate_limit import MAX_KEYS, RateLimiter, init_rate_limit


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


# ---- the counter -------------------------------------------------------------------------

def test_counts_within_a_window_and_resets_after_it():
    clock = FakeClock()
    limiter = RateLimiter(clock=clock)
    assert [limiter.hit("k", 60)[0] for _ in range(3)] == [1, 2, 3]
    clock.now += 59
    assert limiter.peek("k")[0] == 3
    clock.now += 2  # the window has ended
    assert limiter.peek("k") == (0, 0)
    assert limiter.hit("k", 60)[0] == 1


def test_retry_after_is_the_time_left_and_at_least_one_second():
    clock = FakeClock()
    limiter = RateLimiter(clock=clock)
    limiter.hit("k", 60)
    clock.now += 45
    assert limiter.peek("k")[1] == 15
    clock.now += 14.9999
    assert limiter.peek("k")[1] >= 1


def test_keys_are_independent_and_clear_removes_one():
    limiter = RateLimiter(clock=FakeClock())
    limiter.hit("a", 60)
    limiter.hit("a", 60)
    limiter.hit("b", 60)
    limiter.clear("a")
    assert limiter.peek("a")[0] == 0
    assert limiter.peek("b")[0] == 1


def test_memory_is_bounded_even_if_every_key_is_new():
    limiter = RateLimiter(clock=FakeClock(), max_keys=100)
    for i in range(1000):
        limiter.hit(f"attacker-{i}", 3600)
    assert len(limiter) <= 100
    assert MAX_KEYS >= 1000  # the production bound is generous for real use


# ---- the hook ----------------------------------------------------------------------------

def make_app(**config):
    """A stand-in with the real endpoint names: auth.login, auth.register_student, auth.register_company."""
    app = Flask(__name__)
    app.config.update(config)
    bp = Blueprint("auth", __name__, url_prefix="/api/auth")

    @bp.post("/login")
    def login():
        body = request.get_json(silent=True)
        if isinstance(body, dict) and body.get("password") == "right-password":
            return jsonify(ok=True)
        return jsonify(error={"code": "invalid_credentials", "message": "Invalid email or password."}), 401

    @bp.post("/register/student")
    def register_student():
        return jsonify(ok=True), 201

    @bp.post("/register/company")
    def register_company():
        return jsonify(ok=True), 201

    @bp.get("/me")
    def me():
        return jsonify(addr=request.remote_addr)

    app.register_blueprint(bp)
    init_rate_limit(app)
    return app


def login(client, email="a@example.com", password="wrong", ip="10.0.0.1"):
    return client.post("/api/auth/login", json={"email": email, "password": password}, environ_overrides={"REMOTE_ADDR": ip})


def test_sixth_wrong_password_for_one_email_is_refused_with_retry_after():
    client = make_app(RATE_LIMIT_ENABLED=True).test_client()
    assert [login(client).status_code for _ in range(5)] == [401] * 5
    blocked = login(client, password="right-password")  # even the CORRECT password is refused while blocked
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    assert blocked.get_json()["error"]["code"] == "too_many_requests"


def test_another_email_or_another_address_is_not_affected():
    client = make_app(RATE_LIMIT_ENABLED=True).test_client()
    for _ in range(5):
        login(client)
    assert login(client, email="b@example.com").status_code == 401  # other account
    assert login(client, ip="10.0.0.2").status_code == 401  # the real owner on another address


def test_email_case_and_spaces_do_not_dodge_the_limit():
    client = make_app(RATE_LIMIT_ENABLED=True).test_client()
    for variant in ["A@Example.com", " a@example.com", "a@EXAMPLE.com", "a@example.com", "A@example.com "]:
        login(client, email=variant)
    assert login(client, email="a@example.com").status_code == 429


def test_a_correct_password_resets_the_streak():
    client = make_app(RATE_LIMIT_ENABLED=True).test_client()
    for _ in range(4):
        login(client)
    assert login(client, password="right-password").status_code == 200
    assert [login(client).status_code for _ in range(4)] == [401] * 4  # the count started again


def test_one_address_cannot_spray_many_emails():
    client = make_app(RATE_LIMIT_ENABLED=True, RATE_LIMIT_LOGIN_IP=10).test_client()
    codes = [login(client, email=f"user{i}@example.com").status_code for i in range(12)]
    assert codes[:10] == [401] * 10
    assert codes[10:] == [429, 429]


def test_registration_is_limited_per_address():
    client = make_app(RATE_LIMIT_ENABLED=True, RATE_LIMIT_REGISTER=3).test_client()
    statuses = [client.post("/api/auth/register/student", json={}, environ_overrides={"REMOTE_ADDR": "10.1.1.1"}).status_code for _ in range(4)]
    assert statuses == [201, 201, 201, 429]
    # student and company registration share one budget per address
    assert client.post("/api/auth/register/company", json={}, environ_overrides={"REMOTE_ADDR": "10.1.1.1"}).status_code == 429
    assert client.post("/api/auth/register/student", json={}, environ_overrides={"REMOTE_ADDR": "10.1.1.2"}).status_code == 201


def test_other_endpoints_are_never_limited():
    client = make_app(RATE_LIMIT_ENABLED=True, RATE_LIMIT_LOGIN_IP=1).test_client()
    assert all(client.get("/api/auth/me").status_code == 200 for _ in range(30))


def test_limits_are_off_when_disabled_and_automatically_off_in_testing():
    for config in ({"RATE_LIMIT_ENABLED": False}, {"TESTING": True}):
        client = make_app(**config).test_client()
        assert all(login(client).status_code == 401 for _ in range(20))


def test_explicit_enable_wins_over_testing():
    client = make_app(TESTING=True, RATE_LIMIT_ENABLED=True).test_client()
    codes = [login(client).status_code for _ in range(6)]
    assert codes[-1] == 429


# ---- proxy trust -------------------------------------------------------------------------

def test_forwarded_header_is_ignored_unless_proxies_are_trusted():
    client = make_app(RATE_LIMIT_ENABLED=True).test_client()  # TRUSTED_PROXY_COUNT = 0
    for i in range(5):  # a client lying about its address must not get a fresh budget each time
        client.post("/api/auth/login", json={"email": "a@example.com", "password": "x"}, headers={"X-Forwarded-For": f"9.9.9.{i}"}, environ_overrides={"REMOTE_ADDR": "10.0.0.1"})
    blocked = client.post("/api/auth/login", json={"email": "a@example.com", "password": "x"}, headers={"X-Forwarded-For": "9.9.9.99"}, environ_overrides={"REMOTE_ADDR": "10.0.0.1"})
    assert blocked.status_code == 429


def test_forwarded_header_is_used_when_one_proxy_is_trusted():
    client = make_app(RATE_LIMIT_ENABLED=True, TRUSTED_PROXY_COUNT=1).test_client()
    seen = client.get("/api/auth/me", headers={"X-Forwarded-For": "203.0.113.7"}, environ_overrides={"REMOTE_ADDR": "127.0.0.1"})
    assert seen.get_json()["addr"] == "203.0.113.7"
    for i in range(5):  # two real users behind the same proxy get separate budgets
        client.post("/api/auth/login", json={"email": "a@example.com", "password": "x"}, headers={"X-Forwarded-For": "203.0.113.7"}, environ_overrides={"REMOTE_ADDR": "127.0.0.1"})
    other = client.post("/api/auth/login", json={"email": "a@example.com", "password": "x"}, headers={"X-Forwarded-For": "198.51.100.9"}, environ_overrides={"REMOTE_ADDR": "127.0.0.1"})
    assert other.status_code == 401


def test_malformed_body_does_not_crash_the_hook():
    client = make_app(RATE_LIMIT_ENABLED=True).test_client()
    assert client.post("/api/auth/login", data="not json", content_type="application/json").status_code == 401
    assert client.post("/api/auth/login", json=["a", "list"]).status_code == 401
    assert client.post("/api/auth/login", json={"email": 12345, "password": "x"}).status_code == 401


# ---- what gets logged --------------------------------------------------------------------

@pytest.fixture
def captured_logs():
    """Collect this module's log lines with our OWN handler.

    pytest's caplog listens on the root logger, but the project's configure_logging() sets
    propagate=False on the "app" logger, so caplog would see nothing. A handler attached to the
    logger itself works either way.
    """
    lines: list[str] = []

    class Collect(logging.Handler):
        def emit(self, record):
            lines.append(self.format(record))

    logger = logging.getLogger("app.common.rate_limit")
    handler, old_level = Collect(), logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    yield lines
    logger.removeHandler(handler)
    logger.setLevel(old_level)


def test_log_lines_never_contain_the_email_or_password(captured_logs):
    client = make_app(RATE_LIMIT_ENABLED=True).test_client()
    for _ in range(6):
        login(client, email="secret.person@example.com", password="hunter2-password")
    text = "\n".join(captured_logs)
    assert "blocked after repeated failures" in text  # something WAS logged
    assert "secret.person" not in text
    assert "hunter2" not in text


def test_a_forged_address_cannot_inject_a_fake_log_line(captured_logs):
    client = make_app(RATE_LIMIT_ENABLED=True, RATE_LIMIT_LOGIN_IP=1).test_client()
    for _ in range(2):
        login(client, ip="1.2.3.4\nERROR forged line")
    assert captured_logs, "expected a warning to be logged"
    for line in captured_logs:
        assert "\n" not in line  # the newline is escaped, so the forged text stays on ONE log line
    assert any("forged line" in line for line in captured_logs)
