"""Phase 1 checks: repo structure and configuration hygiene."""

import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


REQUIRED_DIRS = [
    "backend/app/auth",
    "backend/app/students",
    "backend/app/companies",
    "backend/app/roles",
    "backend/app/applications",
    "backend/app/resumes",
    "backend/app/matching",
    "backend/app/skills",
    "backend/app/common",
    "backend/migrations",
    "backend/tests",
    "frontend",
    "docs/architecture",
    "docs/database",
    "docs/api",
    "docs/diagrams",
]


REQUIRED_KEYS = {
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
    "DB_ROOT_PASSWORD",
    "JWT_SECRET",
}


SECRET_KEYS = (
    "DB_PASSWORD",
    "DB_ROOT_PASSWORD",
    "JWT_SECRET",
)


def _env_example_pairs() -> dict[str, str]:
    lines = (ROOT / ".env.example").read_text().splitlines()

    pairs = {}

    for line in lines:
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            pairs[key.strip()] = value.strip()

    return pairs


def test_required_directories_exist():
    missing = [
        directory
        for directory in REQUIRED_DIRS
        if not (ROOT / directory).is_dir()
    ]

    assert not missing, f"missing directories: {missing}"


def test_env_example_declares_required_keys():
    assert REQUIRED_KEYS <= set(_env_example_pairs())


def test_env_example_contains_only_placeholder_secrets():
    pairs = _env_example_pairs()

    assert all(
        pairs[key] == "change_me"
        for key in SECRET_KEYS
    )


def test_real_env_file_is_gitignored():
    result = subprocess.run(
        ["git", "check-ignore", "-q", ".env"],
        cwd=ROOT,
    )

    assert result.returncode == 0