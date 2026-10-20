"""DEMO DATA: invented upskilling listings so the gap report can be demonstrated.

No partnerships exist. Providers are labelled as not real, URLs use the reserved example.com
domain, and every row has is_demo = True. NOT YET VALIDATED. Replace with real listings
only after real agreements exist.
"""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.learning.models import LearningResource
from app.skills.models import Skill

PROVIDER = "DEMO Provider (not a real partner)"

# (skill name, title, estimated hours)
DEMO_RESOURCES: tuple[tuple[str, str, int], ...] = (
    ("Python", "Python basics", 20),
    ("Python", "Python problem practice", 15),
    ("Java", "Java fundamentals", 25),
    ("C", "C programming essentials", 20),
    ("C++", "C++ and object-oriented basics", 25),
    ("SQL", "SQL queries from scratch", 15),
    ("SQL", "Joins and subqueries workshop", 8),
    ("Machine Learning", "Machine learning foundations", 30),
    ("Machine Learning", "Supervised learning in practice", 20),
    ("Deep Learning", "Neural networks introduction", 25),
    ("NLP", "Text processing basics", 15),
    ("Pandas", "Data analysis with Pandas", 12),
    ("Data Structures", "Data structures walkthrough", 25),
    ("Data Structures", "Trees and graphs practice", 15),
    ("Algorithms", "Algorithm design basics", 20),
    ("Problem Solving", "Problem solving patterns", 15),
    ("React", "React fundamentals", 20),
    ("Flask", "Building REST APIs with Flask", 15),
    ("Django", "Django web development basics", 20),
    ("Spring Boot", "Spring Boot REST services", 20),
)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def seed_demo_resources(db: Session) -> int:
    """Insert missing demo resources; return how many were added. The caller commits.

    Fails loudly if a listed skill has not been seeded.
    """
    skills = {skill.name.lower(): skill for skill in db.scalars(select(Skill))}
    existing = {(r.skill_id, r.title.lower()) for r in db.scalars(select(LearningResource))}
    added = 0
    for skill_name, title, hours in DEMO_RESOURCES:
        skill = skills.get(skill_name.lower())
        if skill is None:
            raise ValueError(f"Resource {title!r} names unknown skill {skill_name!r}; seed skills first.")
        if (skill.id, title.lower()) not in existing:
            db.add(
                LearningResource(
                    skill_id=skill.id,
                    title=title,
                    provider=PROVIDER,
                    url=f"https://example.com/demo/{_slug(title)}",
                    estimated_hours=hours,
                    is_demo=True,
                )
            )
            added += 1
    return added