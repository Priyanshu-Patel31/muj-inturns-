"""Insert the starter skill dictionary. Safe to run repeatedly.

Run from the backend folder:   python -m scripts.seed_skills
"""
from sqlalchemy.orm import Session

from app import models  # noqa: F401  (registers every table and mapper)
from app.config import build_database_url
from app.extensions import create_db_engine
from app.skills.seed import seed_skills


def main() -> None:
    engine = create_db_engine(build_database_url())
    with Session(engine) as db:
        added = seed_skills(db)
        db.commit()
    print(f"Added {added} skill(s).")


if __name__ == "__main__":
    main()