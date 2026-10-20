"""Database queries for the skill dictionary."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.skills.models import Skill, SkillAlias


def list_all(db: Session) -> list[Skill]:
    return list(db.scalars(select(Skill).order_by(Skill.name)))


def aliases_by_skill(db: Session) -> dict[int, list[str]]:
    grouped: dict[int, list[str]] = {}
    rows = db.execute(select(SkillAlias.skill_id, SkillAlias.alias).order_by(SkillAlias.alias))
    for skill_id, alias in rows:
        grouped.setdefault(skill_id, []).append(alias)
    return grouped


def get_by_names(db: Session, names: list[str]) -> dict[str, Skill]:
    """Map lower-cased REQUESTED name -> Skill.

    A requested name is first matched against skill names, then (only if that failed)
    against aliases. MySQL's collation makes both matches case-insensitive.
    """
    found = {s.name.lower(): s for s in db.scalars(select(Skill).where(Skill.name.in_(names)))}
    missing = [name for name in names if name.lower() not in found]
    if missing:
        rows = db.execute(
            select(SkillAlias.alias, Skill)
            .join(Skill, Skill.id == SkillAlias.skill_id)
            .where(SkillAlias.alias.in_(missing))
        )
        for alias, skill in rows:
            found[alias.lower()] = skill
    return found

def list_terms(db: Session) -> tuple[dict[int, str], list[tuple[int, str]]]:
    """(skill names by id, every searchable spelling as (skill_id, term)): names plus aliases."""
    names = {skill_id: name for skill_id, name in db.execute(select(Skill.id, Skill.name))}
    aliases = [(skill_id, alias) for skill_id, alias in db.execute(select(SkillAlias.skill_id, SkillAlias.alias))]
    return names, list(names.items()) + aliases