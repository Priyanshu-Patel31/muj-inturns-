"""Request shapes (validated by Pydantic) and response shapes for the student module."""
from datetime import date
from decimal import Decimal
from typing import Annotated
from urllib.parse import urlparse

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.common.academic import BRANCHES, PROGRAMS
from app.students.models import Certification, Project, Student


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields (user_id, id...) -> 422


def _one_of(allowed: tuple[str, ...]):
    def check(value: str) -> str:
        if value not in allowed:
            raise ValueError("Must be one of: " + "; ".join(allowed))
        return value

    return check


def _check_http_url(value: str) -> str:
    # Only http(s): a stored "javascript:" link would become XSS once rendered as a link.
    parts = urlparse(value)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError("Enter a full http(s) URL.")
    return value


Program = Annotated[str, AfterValidator(_one_of(PROGRAMS))]
Branch = Annotated[str, AfterValidator(_one_of(BRANCHES))]
Cgpa = Annotated[Decimal, Field(ge=0, le=10, max_digits=4, decimal_places=2)]
AcademicYear = Annotated[int, Field(ge=1, le=6, strict=True)]  # strict: "3" and true rejected
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Url = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=255),
    AfterValidator(_check_http_url),
]


class StudentProfileUpdate(_Strict):
    """PATCH body: fields that are present are changed, `null` clears, absent = untouched."""

    full_name: FullName | None = None
    program: Program | None = None
    branch: Branch | None = None
    cgpa: Cgpa | None = None
    academic_year: AcademicYear | None = None
    preferred_location: Location | None = None

    @field_validator("full_name")
    @classmethod
    def full_name_is_required(cls, value):
        if value is None:  # only runs when the client sent the field
            raise ValueError("Cannot be null.")
        return value


class CertificationIn(_Strict):
    """PUT/POST body: the whole item. Omitted optional fields become empty."""

    name: Title
    issuer: Title | None = None
    issued_on: date | None = None
    credential_url: Url | None = None


class ProjectIn(_Strict):
    title: Title
    description: Description
    url: Url | None = None


def student_to_dict(student: Student, email: str, completion: int) -> dict:
    return {
        "id": student.id,
        "email": email,
        "full_name": student.full_name,
        "program": student.program,
        "branch": student.branch,
        # Decimal is not JSON; two decimal places fit a float exactly enough for display.
        "cgpa": float(student.cgpa) if student.cgpa is not None else None,
        "academic_year": student.academic_year,
        "preferred_location": student.preferred_location,
        "profile_completion": completion,
    }


def certification_to_dict(cert: Certification) -> dict:
    return {
        "id": cert.id,
        "name": cert.name,
        "issuer": cert.issuer,
        "issued_on": cert.issued_on.isoformat() if cert.issued_on else None,
        "credential_url": cert.credential_url,
    }


def project_to_dict(project: Project) -> dict:
    return {
        "id": project.id,
        "title": project.title,
        "description": project.description,
        "url": project.url,
    }