"""Starter skill dictionary.

The list is the examples from the project brief plus Pandas and Problem Solving.
It is a STARTER dictionary, not exhaustive, and the categories are our own grouping.
Phase 8 adds aliases and course mappings on top of it.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.skills.models import Skill

STARTER_SKILLS: tuple[tuple[str, str], ...] = (
    ("Python", "Programming"),
    ("Java", "Programming"),
    ("C", "Programming"),
    ("C++", "Programming"),
    ("SQL", "Databases"),
    ("Machine Learning", "Data Science"),
    ("Deep Learning", "Data Science"),
    ("NLP", "Data Science"),
    ("Pandas", "Data Science"),
    ("Data Structures", "Computer Science"),
    ("Algorithms", "Computer Science"),
    ("Problem Solving", "Computer Science"),
    ("React", "Web"),
    ("Flask", "Web"),
    ("Django", "Web"),
    ("Spring Boot", "Web"),
)


def seed_skills(db: Session) -> int:
    """Insert missing starter skills; return how many were added. The caller commits."""
    existing = {name.lower() for name in db.scalars(select(Skill.name))}
    added = 0
    for name, category in STARTER_SKILLS:
        if name.lower() not in existing:
            db.add(Skill(name=name, category=category))
            added += 1
    return added