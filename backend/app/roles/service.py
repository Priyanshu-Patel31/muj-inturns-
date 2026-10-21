"""Role business rules."""
from sqlalchemy.orm import Session

from app.common.errors import ConflictError, NotFoundError, ValidationError
from app.companies.models import Company
from app.roles import repository
from app.roles.models import Role, RoleSkill
from app.roles.schemas import RoleIn, RoleSkillIn
from app.skills.resolver import resolve_skills
from app.skills.models import Skill
from app.applications import repository as applications_repository

MAX_ROLES_PER_COMPANY = 100


def _resolve_skills(db: Session, skills_in: list[RoleSkillIn]) -> list[tuple[Skill, bool]]:
    """Dictionary rows for the requested names (aliases allowed), paired with is_core."""
    resolved = resolve_skills(db, [skill.name for skill in skills_in])
    return [(skill, item.is_core) for skill, item in zip(resolved, skills_in)]


def create_role(db: Session, company: Company, data: RoleIn) -> Role:
    if repository.count_company_roles(db, company.id) >= MAX_ROLES_PER_COMPANY:
        raise ConflictError(f"A company can have at most {MAX_ROLES_PER_COMPANY} roles.")
    skills = _resolve_skills(db, data.skills)
    role = Role(company=company, **data.model_dump(exclude={"skills"}))
    role.skill_links = [RoleSkill(skill=skill, is_core=is_core) for skill, is_core in skills]
    db.add(role)
    db.commit()
    return role


def get_company_role(db: Session, company: Company, role_id: int) -> Role:
    # 404, not 403: do not reveal that another company's role exists.
    role = repository.get_company_role(db, company.id, role_id)
    if role is None:
        raise NotFoundError("Role not found.")
    return role


def update_role(db: Session, role: Role, data: RoleIn) -> Role:
    for field, value in data.model_dump(exclude={"skills"}).items():
        setattr(role, field, value)

    wanted = {skill.id: (skill, is_core) for skill, is_core in _resolve_skills(db, data.skills)}
    for link in list(role.skill_links):  # diff: keep, flip core flag, or drop
        if link.skill_id in wanted:
            link.is_core = wanted.pop(link.skill_id)[1]
        else:
            role.skill_links.remove(link)  # delete-orphan removes the row
    for skill, is_core in wanted.values():  # whatever is left is new
        role.skill_links.append(RoleSkill(skill=skill, is_core=is_core))
    db.commit()
    return role


def delete_role(db: Session, role: Role) -> None:
    if applications_repository.role_has_applications(db, role.id):
        raise ConflictError(
            "This role has applications and cannot be deleted. Close it instead (set is_active to false)."
        )
    db.delete(role)  # role_skills go with it (ORM cascade + database ON DELETE CASCADE)
    db.commit()

def list_company_roles(
    db: Session, company: Company, page: int, per_page: int
) -> tuple[list[Role], int]:
    return (
        repository.list_company_roles(db, company.id, page, per_page),
        repository.count_company_roles(db, company.id),
    )


def list_active_roles(db: Session, page: int, per_page: int) -> tuple[list[Role], int]:
    return repository.list_active_roles(db, page, per_page), repository.count_active_roles(db)


def get_active_role(db: Session, role_id: int) -> Role:
    role = repository.get_active_role(db, role_id)
    if role is None:  # closed roles look exactly like missing ones
        raise NotFoundError("Role not found.")
    return role