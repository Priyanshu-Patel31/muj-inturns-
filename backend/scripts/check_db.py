"""Verify that the MySQL container is reachable with the credentials in .env.

Run from anywhere: python backend/scripts/check_db.py
Never prints the password.
"""

import os
import sys
from pathlib import Path

import pymysql
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[2]

REQUIRED = (
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
)


def main() -> int:
    load_dotenv(ROOT / ".env")

    missing = [
        key for key in REQUIRED
        if not os.environ.get(key)
    ]

    if missing:
        print(
            f"FAIL: missing variables in .env: "
            f"{', '.join(missing)}"
        )
        return 1

    try:
        conn = pymysql.connect(
            host=os.environ["DB_HOST"],
            port=int(os.environ["DB_PORT"]),
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            database=os.environ["DB_NAME"],
            connect_timeout=5,
        )

    except pymysql.MySQLError as exc:
        print(f"FAIL: cannot connect to MySQL: {exc}")
        return 1

    with conn, conn.cursor() as cur:
        cur.execute(
            "SELECT VERSION(), DATABASE(), @@character_set_database"
        )

        version, database, charset = cur.fetchone()

    print(
        f"OK: MySQL {version} | "
        f"database={database} | "
        f"charset={charset}"
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())