"""Configuration: environment-driven settings, one class per environment."""
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")  # does not override variables already set

_WEAK_SECRETS = {"", "change_me", "changeme", "secret"}


def _csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def build_database_url() -> str:
    """Build the SQLAlchemy URL. Never log the result: it contains the password."""
    try:
        user = os.environ["DB_USER"]
        password = os.environ["DB_PASSWORD"]
        host = os.environ["DB_HOST"]
        port = os.environ["DB_PORT"]
        name = os.environ["DB_NAME"]
    except KeyError as exc:
        raise RuntimeError(f"Missing environment variable: {exc.args[0]}") from None
    return (
        f"mysql+pymysql://{quote_plus(user)}:{quote_plus(password)}"
        f"@{host}:{port}/{name}?charset=utf8mb4"
    )


class Config:
    APP_ENV = "base"
    DEBUG = False
    TESTING = False
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
    JWT_SECRET = os.environ.get("JWT_SECRET", "")
    JWT_EXPIRES_MINUTES = int(os.environ.get("JWT_EXPIRES_MINUTES", "60"))
    CORS_ORIGINS: list[str] = _csv(os.environ.get("CORS_ORIGINS", ""))
    # Largest accepted request body. Sized for the resume upload (Phase 11);
    # Flask rejects bigger bodies with 413 before our code reads them.
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    # None -> create_app builds the URL from the DB_* variables.
    DATABASE_URL: str | None = None
        # --- Matching engine (Phase 9). Validated at startup by MatchConfig. ---
    MATCH_PRIMARY_METRIC = "cosine"  # "cosine" or "coverage" (the report's Matched/Required)
    MATCH_CORE_WEIGHT = 2.0
    MATCH_SECONDARY_WEIGHT = 1.0
    MATCH_EXTRA_SKILL_WEIGHT = 0.0  # 0 = skills a role does not ask for never lower the score
    MATCH_TIER1_MIN = 90.0
    MATCH_TIER2_MIN = 70.0
    MATCH_SCORING_VERSION = "skills-v1"  # 
    # Ranking only (Phase 13): orders roles, never changes the skill score or the tier.
    MATCH_WEIGHT_SKILL = 0.70
    MATCH_WEIGHT_TEXT = 0.10
    MATCH_WEIGHT_COURSES = 0.10
    MATCH_WEIGHT_PROJECTS = 0.10
    MATCH_TEXT_SATURATION = 40.0  # text similarity (percent) that counts as a full text scorebump when the formula changes


class DevelopmentConfig(Config):
    APP_ENV = "development"
    DEBUG = True
    CORS_ORIGINS = _csv(os.environ.get("CORS_ORIGINS", "http://localhost:5173"))


class TestingConfig(Config):
    APP_ENV = "testing"
    TESTING = True
    LOG_LEVEL = "WARNING"
    CORS_ORIGINS = ["http://localhost:5173"]    
    JWT_SECRET = "test-only-secret-never-use-outside-tests-0123456789"
    JWT_EXPIRES_MINUTES = 60


class ProductionConfig(Config):
    APP_ENV = "production"


_CONFIGS: dict[str, type[Config]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None) -> type[Config]:
    """Pick the config class. APP_ENV has no default on purpose (secure by default)."""
    name = name or os.environ.get("APP_ENV")
    if not name:
        raise RuntimeError(
            "APP_ENV is not set. Set APP_ENV=development in your .env file "
            "(other values: testing, production)."
        )
    try:
        return _CONFIGS[name]
    except KeyError:
        raise RuntimeError(
            f"Unknown APP_ENV {name!r}. Expected one of: {', '.join(_CONFIGS)}."
        ) from None


def validate_config(cfg: Mapping[str, Any]) -> None:
    """Refuse to start with unsafe settings. Never echoes secret values."""
    env = cfg["APP_ENV"]
    problems = []
    if env != "testing":
        secret = cfg.get("JWT_SECRET") or ""
        # HS256 needs a key at least as long as its hash output: 32 bytes (RFC 7518).
        if len(secret) < 32 or secret.lower() in _WEAK_SECRETS:
            problems.append(
                "JWT_SECRET must be a random string of at least 32 characters "
                '(generate one: python -c "import secrets; print(secrets.token_urlsafe(48))")'
            )
    if env == "production":
        if cfg["DEBUG"]:
            problems.append("DEBUG must be off")
        if "*" in cfg["CORS_ORIGINS"]:
            problems.append("CORS_ORIGINS must list explicit origins, not '*'")
    if problems:
        raise RuntimeError(f"Invalid {env} configuration: " + "; ".join(problems))