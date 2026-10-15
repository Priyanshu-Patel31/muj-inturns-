"""Unit tests for hashing, tokens and secret validation."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import create_app
from app.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.common.errors import UnauthorizedError

SECRET = "unit-test-secret-" + "k" * 32
DB_URL = "mysql+pymysql://nobody:x@127.0.0.1:1/none?charset=utf8mb4"


def _claims(**extra):
    now = datetime.now(timezone.utc)
    return {"sub": "1", "iat": now, "exp": now + timedelta(minutes=5), **extra}


def test_password_hash_roundtrip():
    stored = hash_password("correct-horse-battery")
    assert stored.startswith("$argon2id$")
    assert verify_password(stored, "correct-horse-battery") is True
    assert verify_password(stored, "wrong-password-123") is False


def test_verify_rejects_malformed_hash():
    assert verify_password("not-a-hash", "anything") is False


def test_token_roundtrip():
    token = create_access_token(42, secret=SECRET, expires_minutes=5)
    assert decode_access_token(token, secret=SECRET) == 42


def test_decode_rejects_expired_token():
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    token = create_access_token(1, secret=SECRET, expires_minutes=5, now=past)
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, secret=SECRET)


def test_decode_rejects_wrong_secret():
    token = create_access_token(1, secret="another-secret-" + "z" * 32, expires_minutes=5)
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, secret=SECRET)


def test_decode_rejects_unsigned_alg_none_token():
    forged = jwt.encode(_claims(), "", algorithm="none")
    with pytest.raises(UnauthorizedError):
        decode_access_token(forged, secret=SECRET)


def test_decode_rejects_garbage_and_bad_subject():
    with pytest.raises(UnauthorizedError):
        decode_access_token("not.a.jwt", secret=SECRET)
    bad_subject = jwt.encode(_claims(sub="abc"), SECRET, algorithm="HS256")
    with pytest.raises(UnauthorizedError):
        decode_access_token(bad_subject, secret=SECRET)


def test_development_rejects_weak_jwt_secret():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_app("development", JWT_SECRET="change_me", DATABASE_URL=DB_URL)