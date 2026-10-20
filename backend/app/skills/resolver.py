"""One place that turns user-supplied skill names into dictionary rows.

Used by roles, a student's declared skills, and project/certification skills, so every
feature accepts the same spellings and rejects the same mistakes.
"""
from sqlalchemy.orm import Session

from app.common.errors import ValidationError
from app.skills import repository
from app.skills.models import Skill


def resolve_skills(db: Session, names: list[str]) -> list[Skill]:
    """Return one Skill per requested name, in request order, or raise a 422.

    Rejects unknown names, and two names that resolve to the same skill
    (e.g. "ML" together with "Machine Learning").
    """
    if not names:
        return []
    found = repository.get_by_names(db, names)

    problems = [
        {"field": "skills", "message": f"Unknown skill: {name}"}
        for name in names
        if name.lower() not in found
    ]
    if problems:
        raise ValidationError(details=problems)

    resolved: list[Skill] = []
    first_seen: dict[int, str] = {}
    for name in names:
        skill = found[name.lower()]
        if skill.id in first_seen:
            problems.append(
                {"field": "skills", "message": f"'{name}' is the same skill as '{first_seen[skill.id]}'."}
            )
        first_seen.setdefault(skill.id, name)
        resolved.append(skill)
    if problems:
        raise ValidationError(details=problems)
    return resolved