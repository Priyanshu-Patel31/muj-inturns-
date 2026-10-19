"""Database queries for the skill dictionary."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.skills.models import Skill


def list_all(db: Session) -> list[Skill]:
    return list(db.scalars(select(Skill).order_by(Skill.name)))


def get_by_names(db: Session, names: list[str]) -> dict[str, Skill]:
    """Map lower-cased name -> Skill. MySQL's collation makes the IN match case-insensitive."""
    skills = db.scalars(select(Skill).where(Skill.name.in_(names)))
    return {skill.name.lower(): skill for skill in skills}