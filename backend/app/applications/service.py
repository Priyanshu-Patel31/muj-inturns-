"""Application business rules: apply, withdraw, review."""
import logging
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.applications import repository
from app.applications.models import Application
from app.applications.status import COMPANY, STUDENT, ApplicationStatus, can_change
from app.common.errors import ConflictError, NotFoundError, ValidationError
from app.companies.models import Company
from app.matching import service as matching_service
from app.matching.engine import MatchConfig
from app.matching.schemas import match_to_dict
from app.resumes import repository as resumes_repository
from app.resumes import service as resumes_service
from app.resumes.models import Resume
from app.roles import service as roles_service
from app.students.models import Student

log = logging.getLogger(__name__)

MAX_APPLICATIONS_PER_STUDENT = 100  # a bound on abuse; rate limiting comes in Phase 18


def _dec(value: float) -> Decimal:
    return Decimal(str(value))


def _requirement_problems(match: matching_service.RoleMatch) -> list[str]:
    """Hard requirements the student is KNOWN not to meet. Unknown (profile not filled in) passes."""
    problems = []
    if match.eligibility["cgpa"] == "not_met":
        problems.append("Your CGPA is below this role's minimum.")
    if match.eligibility["branch"] == "not_met":
        problems.append(f"This role is open to {match.role.required_branch} students only.")
    return problems


def apply(db: Session, student: Student, role_id: int, note: str | None, cfg: MatchConfig) -> Application:
    role = roles_service.get_active_role(db, role_id)  # 404 for closed or missing roles
    resume = resumes_repository.get_by_student(db, student.id)
    if resume is None:
        raise ValidationError("Upload a resume before applying.")
    if repository.get_by_student_role(db, student.id, role.id) is not None:
        raise ConflictError("You have already applied to this role.")
    if repository.count_for_student(db, student.id) >= MAX_APPLICATIONS_PER_STUDENT:
        raise ConflictError(f"You can have at most {MAX_APPLICATIONS_PER_STUDENT} applications.")

    match = matching_service.match_for_role(db, student, role.id, cfg)
    problems = _requirement_problems(match)
    if problems:
        raise ValidationError(
            "You do not meet this role's requirements.",
            details=[{"field": "eligibility", "message": problem} for problem in problems],
        )

    application = Application(
        student=student,
        role=role,
        note=note,
        skill_score=_dec(match.outcome.score),
        ranking_score=_dec(match.ranking.score),
        tier=match.outcome.tier,
        scoring_version=cfg.scoring_version,
        resume_sha256=resume.sha256,
        snapshot=match_to_dict(match, cfg)["match"],
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError:  # two requests racing past the check above: UNIQUE decides
        db.rollback()
        raise ConflictError("You have already applied to this role.") from None
    return application


def list_for_student(db: Session, student: Student, page: int, per_page: int) -> tuple[list[Application], int]:
    return (
        repository.list_for_student(db, student.id, page, per_page),
        repository.count_for_student(db, student.id),
    )


def _change_status(application: Application, actor: str, target: ApplicationStatus) -> None:
    if not can_change(actor, application.status, target):
        raise ConflictError(f"An application that is {application.status.value} cannot become {target.value}.")
    application.status = target
    application.status_changed_at = func.now()


def withdraw(db: Session, student: Student, application_id: int) -> Application:
    # FOR UPDATE: a withdrawal and a company decision on the same row are applied one at a time.
    application = repository.get_for_student(db, student.id, application_id, lock=True)
    if application is None:
        raise NotFoundError("Application not found.")
    _change_status(application, STUDENT, ApplicationStatus.WITHDRAWN)
    db.commit()
    return application


def get_company_application(db: Session, company: Company, application_id: int) -> Application:
    # 404, not 403: do not reveal that another company's application exists.
    application = repository.get_for_company(db, company.id, application_id)
    if application is None:
        raise NotFoundError("Application not found.")
    return application


def set_status_as_company(db: Session, company: Company, application_id: int, new_status: str) -> Application:
    application = repository.get_for_company(db, company.id, application_id, lock=True)
    if application is None:
        raise NotFoundError("Application not found.")
    _change_status(application, COMPANY, ApplicationStatus(new_status))
    db.commit()
    return application


def list_for_role(
    db: Session, company: Company, role_id: int, status: ApplicationStatus | None, page: int, per_page: int
) -> tuple[list[Application], int]:
    role = roles_service.get_company_role(db, company, role_id)  # 404 unless it is this company's role
    return repository.list_for_role(db, role.id, status, page, per_page)


def applicant_resume(db: Session, company: Company, application_id: int) -> Resume:
    """The applicant's CURRENT resume file. Companies reach resumes only through an application."""
    application = get_company_application(db, company, application_id)
    if application.status is ApplicationStatus.WITHDRAWN:
        raise NotFoundError("Resume not available.")
    resume = resumes_service.get_resume_file(db, application.student)  # 404 if it was deleted
    log.info("resume downloaded by company=%s application=%s", company.id, application.id)  # ids only
    return resume