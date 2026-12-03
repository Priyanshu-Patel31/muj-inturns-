"""Brute-force protection for sign-in and registration, plus safe handling of proxy headers.

Why this exists: without a limit, anyone can try millions of passwords against one account.
Argon2 makes each guess slow for us, but it does not make guesses impossible.

Three rules, all counted per client address:
  * login failures:   5 wrong passwords per address AND email in 15 minutes, then 429.
                      The key includes the address on purpose: if it were the email alone, a
                      stranger could lock YOUR account just by failing against it.
  * login requests:   60 per address in 5 minutes (stops one address spraying many emails).
  * registrations:    10 per address in an hour (stops mass account creation).

Limits are kept in this process's memory. That is correct for one server process. With several
workers each keeps its own count, so the real limit becomes (limit x workers); a shared store such
as Redis fixes that and belongs with the Docker phase. A restart clears the counts.

Settings (each may be an app.config key or an environment variable of the same name):
  RATE_LIMIT_ENABLED       default: on, except when app.config["TESTING"] is true
  RATE_LIMIT_LOGIN_FAILS, RATE_LIMIT_LOGIN_FAILS_WINDOW, RATE_LIMIT_LOGIN_IP, RATE_LIMIT_LOGIN_IP_WINDOW,
  RATE_LIMIT_REGISTER, RATE_LIMIT_REGISTER_WINDOW   (counts, and windows in seconds)
  TRUSTED_PROXY_COUNT      default 0. How many proxies in front of Flask add X-Forwarded-For.
"""
import logging
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable

from flask import Flask, g, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix

log = logging.getLogger(__name__)

MAX_KEYS = 50_000  # memory bound: an attacker inventing endless emails cannot grow this forever
MAX_EMAIL_CHARS = 254

LOGIN_ENDPOINT = "auth.login"
REGISTER_ENDPOINTS = frozenset({"auth.register_student", "auth.register_company"})

_DEFAULTS = {
    "RATE_LIMIT_LOGIN_FAILS": 5,
    "RATE_LIMIT_LOGIN_FAILS_WINDOW": 15 * 60,
    "RATE_LIMIT_LOGIN_IP": 60,
    "RATE_LIMIT_LOGIN_IP_WINDOW": 5 * 60,
    "RATE_LIMIT_REGISTER": 10,
    "RATE_LIMIT_REGISTER_WINDOW": 60 * 60,
}


class RateLimiter:
    """Fixed-window counters. A key's window starts at its first hit and ends `window` seconds later."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, max_keys: int = MAX_KEYS):
        self._clock = clock
        self._max_keys = max_keys
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, tuple[float, int]] = OrderedDict()  # key -> (window_end, count)

    def _live(self, key: str, now: float) -> tuple[float, int] | None:
        entry = self._entries.get(key)
        if entry is None or entry[0] <= now:
            self._entries.pop(key, None)
            return None
        return entry

    def peek(self, key: str) -> tuple[int, int]:
        """(count, seconds until the window ends) without counting anything."""
        with self._lock:
            now = self._clock()
            entry = self._live(key, now)
            return (0, 0) if entry is None else (entry[1], max(1, int(entry[0] - now + 0.999)))

    def hit(self, key: str, window: int) -> tuple[int, int]:
        """Count one event. Returns (count in this window, seconds until the window ends)."""
        with self._lock:
            now = self._clock()
            entry = self._live(key, now)
            if entry is None:
                if len(self._entries) >= self._max_keys:
                    self._make_room(now)
                entry = (now + window, 0)
            end, count = entry
            self._entries[key] = (end, count + 1)
            return count + 1, max(1, int(end - now + 0.999))

    def clear(self, key: str) -> None:
        with self._lock:
            self._entries.pop(key, None)

    def _make_room(self, now: float) -> None:
        for key in [k for k, (end, _) in self._entries.items() if end <= now]:
            del self._entries[key]
        while len(self._entries) >= self._max_keys:  # still full: drop the oldest keys
            self._entries.popitem(last=False)

    def __len__(self) -> int:
        return len(self._entries)


def _setting(app: Flask, name: str, default):
    value = app.config.get(name, os.environ.get(name))
    if value is None:
        return default
    if isinstance(default, bool):
        return str(value).strip().lower() in {"1", "true", "yes", "on"}
    return int(value)


def _too_many(retry_after: int):
    response = jsonify(
        error={
            "code": "too_many_requests",
            "message": "Too many attempts. Please wait a while and try again.",
            "request_id": getattr(g, "request_id", None),
        }
    )
    response.status_code = 429
    response.headers["Retry-After"] = str(retry_after)
    return response


def _email_of_request() -> str:
    body = request.get_json(silent=True)
    email = body.get("email") if isinstance(body, dict) else None
    return email.strip().lower()[:MAX_EMAIL_CHARS] if isinstance(email, str) else ""


def init_rate_limit(app: Flask) -> None:
    """Attach the trusted-proxy setting and the limits to the app. Call once, in create_app."""
    proxies = _setting(app, "TRUSTED_PROXY_COUNT", 0)
    if proxies > 0:
        # Only trust X-Forwarded-For when we really are behind that many proxies. If it is set too
        # high, a visitor can fake their address and escape the limits.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxies, x_proto=proxies, x_host=proxies)  # type: ignore[method-assign]

    enabled = _setting(app, "RATE_LIMIT_ENABLED", not bool(app.config.get("TESTING")))
    if not enabled:
        log.info("Rate limiting is OFF")
        return

    limits = {name: _setting(app, name, default) for name, default in _DEFAULTS.items()}
    limiter = RateLimiter()
    app.extensions["rate_limiter"] = limiter

    @app.before_request
    def _check():
        endpoint = request.endpoint
        ip = request.remote_addr or "unknown"
        if endpoint == LOGIN_ENDPOINT:
            count, retry = limiter.hit(f"login-ip:{ip}", limits["RATE_LIMIT_LOGIN_IP_WINDOW"])
            if count > limits["RATE_LIMIT_LOGIN_IP"]:
                log.warning("Login rate limit hit (per address) from %r", ip)
                return _too_many(retry)
            g.login_fail_key = f"login-fail:{ip}:{_email_of_request()}"
            fails, retry = limiter.peek(g.login_fail_key)
            if fails >= limits["RATE_LIMIT_LOGIN_FAILS"]:
                log.warning("Login blocked after repeated failures from %r", ip)  # %r escapes control characters; never log the email
                return _too_many(retry)
        elif endpoint in REGISTER_ENDPOINTS:
            count, retry = limiter.hit(f"register:{ip}", limits["RATE_LIMIT_REGISTER_WINDOW"])
            if count > limits["RATE_LIMIT_REGISTER"]:
                log.warning("Registration rate limit hit from %r", ip)
                return _too_many(retry)
        return None

    @app.after_request
    def _record(response):
        key = g.get("login_fail_key")
        if key and request.endpoint == LOGIN_ENDPOINT:
            if response.status_code == 401:
                limiter.hit(key, limits["RATE_LIMIT_LOGIN_FAILS_WINDOW"])
            elif response.status_code == 200:
                limiter.clear(key)  # a correct password ends the streak
        return response
