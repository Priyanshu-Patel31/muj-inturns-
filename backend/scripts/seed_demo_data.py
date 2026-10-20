"""Seed starter skills, aliases, the DEMO course catalogue and DEMO learning resources.
Safe to repeat.

Run from the backend folder:   python -m scripts.seed_demo_data
"""
from sqlalchemy.orm import Session

from app import models  # noqa: F401  (registers every table and mapper)
from app.config import build_database_url
from app.courses.seed import seed_demo_courses
from app.extensions import create_db_engine
from app.learning.seed import seed_demo_resources
from app.skills.seed import seed_aliases, seed_skills


def main() -> None:
    engine = create_db_engine(build_database_url())
    with Session(engine) as db:
        skills = seed_skills(db)
        db.flush()
        aliases = seed_aliases(db)
        courses, mappings = seed_demo_courses(db)
        resources = seed_demo_resources(db)
        db.commit()
    print(f"Skills added: {skills}, aliases added: {aliases}")
    print(f"DEMO DATA - courses added: {courses}, mappings added: {mappings}, learning resources added: {resources}")


if __name__ == "__main__":
    main()