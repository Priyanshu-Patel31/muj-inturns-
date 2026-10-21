"""Request and response shapes for applications."""
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.applications.models import Application
from app.applications.status import COMPANY, STUDENT, ApplicationStatus, allowed_targets
from app.common.types import StrictModel
from app.roles.schemas import role_to_dict


class ApplyIn(StrictModel):
    role_id: Annotated[int, Field(strict=True, ge=1)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)] | None = None


class CompanyStatusIn(StrictModel):
    # The company can never set "applied" or "withdrawn": those are not its decisions.
    status: Literal["shortlisted", "accepted", "rejected"]


def _base(application: Application) -> dict:
    return {
        "id": application.id,
        "status": application.status.value,
        "note": application.note,
        "applied_at": application.applied_at.isoformat(),
        "status_changed_at": application.status_changed_at.isoformat(),
        # The match exactly as it looked when the student applied (never recomputed).
        "match": application.snapshot,
    }


def student_application_to_dict(application: Application) -> dict:
    return {
        **_base(application),
        "role": role_to_dict(application.role),
        "allowed_actions": ["withdraw"] if allowed_targets(STUDENT, application.status) else [],
    }


def company_application_to_dict(application: Application, current_resume_sha: str | None) -> dict:
    """What a company may see about an applicant: profile basics and the match. No email."""
    student = application.student
    withdrawn = application.status is ApplicationStatus.WITHDRAWN
    return {
        **_base(application),
        "role": {"id": application.role.id, "title": application.role.title},
        "student": {
            "full_name": student.full_name,
            "program": student.program,
            "branch": student.branch,
            "cgpa": float(student.cgpa) if student.cgpa is not None else None,
            "academic_year": student.academic_year,
        },
        "resume": {
            # A withdrawn applicant's resume is no longer available to the company.
            "available": current_resume_sha is not None and not withdrawn,
            "changed_since_applied": current_resume_sha is not None
            and current_resume_sha != application.resume_sha256,
        },
        "allowed_statuses": [status.value for status in allowed_targets(COMPANY, application.status)],
    }