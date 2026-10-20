"""Starter skill dictionary.

The list is the examples from the project brief plus Pandas and Problem Solving.
It is a STARTER dictionary, not exhaustive, and the categories are our own grouping.
Phase 8 adds aliases and course mappings on top of it.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.skills.models import Skill, SkillAlias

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
# Unambiguous alternative spellings only. Abbreviations with two plausible meanings
# (for example "DS") are deliberately left out. ASSUMPTION: a starter list.
STARTER_ALIASES: tuple[tuple[str, str], ...] = (
    ("ML", "Machine Learning"),
    ("DL", "Deep Learning"),
    ("Natural Language Processing", "NLP"),
    ("ReactJS", "React"),
    ("React.js", "React"),
    ("SpringBoot", "Spring Boot"),
    ("CPP", "C++"),
)


def seed_aliases(db: Session) -> int:
    """Insert missing aliases; return how many were added. The caller commits.

    Fails loudly if an alias points at a missing skill or collides with a skill name.
    """
    skills = {skill.name.lower(): skill for skill in db.scalars(select(Skill))}
    existing = {alias.lower() for alias in db.scalars(select(SkillAlias.alias))}
    added = 0
    for alias, skill_name in STARTER_ALIASES:
        skill = skills.get(skill_name.lower())
        if skill is None:
            raise ValueError(f"Alias {alias!r} points at unknown skill {skill_name!r}; seed skills first.")
        if alias.lower() in skills:
            raise ValueError(f"Alias {alias!r} collides with a skill name.")
        if alias.lower() not in existing:
            db.add(SkillAlias(alias=alias, skill=skill))
            added += 1
    return added