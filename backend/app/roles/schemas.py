"""Request and response shapes for roles."""
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, StrictBool, StringConstraints, field_validator

from app.common.academic import BRANCHES
from app.common.types import StrictModel
from app.roles.models import Role

SkillName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Stipend = Annotated[int, Field(ge=0, le=1_000_000, strict=True)]  # INR per month
DurationWeeks = Annotated[int, Field(ge=1, le=52, strict=True)]
# The DB also has a CHECK for this range; the schema gives a friendly 422 first.
Cgpa = Annotated[Decimal, Field(ge=0, le=10, max_digits=4, decimal_places=2)]
Branch = Literal[BRANCHES]  # one of the controlled values (same list as students)


class RoleSkillIn(StrictModel):
    name: SkillName
    is_core: StrictBool


class RoleIn(StrictModel):
    """POST/PUT body: the whole role. Omitted optional fields become empty."""

    title: Title
    description: Description
    location: Location | None = None
    stipend_per_month: Stipend | None = None
    duration_weeks: DurationWeeks | None = None
    min_cgpa: Cgpa | None = None
    required_branch: Branch | None = None
    is_active: StrictBool = True
    skills: Annotated[list[RoleSkillIn], Field(min_length=1, max_length=30)]

    @field_validator("skills")
    @classmethod
    def check_skills(cls, skills: list[RoleSkillIn]) -> list[RoleSkillIn]:
        names = [skill.name.lower() for skill in skills]
        if len(set(names)) != len(names):
            raise ValueError("Each skill may be listed only once.")
        if not any(skill.is_core for skill in skills):
            raise ValueError("At least one skill must be marked core.")
        return skills


def role_to_dict(role: Role) -> dict:
    """Shared by company and student views. The company block is public information only
    (never the company's login email). Timestamps are the database server's UTC clock."""
    links = sorted(role.skill_links, key=lambda link: (not link.is_core, link.skill.name.lower()))
    company = role.company
    return {
        "id": role.id,
        "title": role.title,
        "description": role.description,
        "location": role.location,
        "stipend_per_month": role.stipend_per_month,
        "duration_weeks": role.duration_weeks,
        "min_cgpa": float(role.min_cgpa) if role.min_cgpa is not None else None,
        "required_branch": role.required_branch,
        "is_active": role.is_active,
        "created_at": role.created_at.isoformat(),
        "company": {
            "id": company.id,
            "name": company.name,
            "description": company.description,
            "website": company.website,
            "location": company.location,
        },
        "skills": [
            {"id": link.skill.id, "name": link.skill.name, "is_core": link.is_core}
            for link in links
        ],
    }