"""HTTP layer for applications: the student's own, and a company's view of its applicants."""
from flask import Blueprint, current_app, jsonify, request

from app.applications import repository, service
from app.applications.schemas import (
    ApplyIn,
    CompanyStatusIn,
    company_application_to_dict,
    student_application_to_dict,
)
from app.applications.status import ApplicationStatus
from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.common.errors import ValidationError
from app.common.pagination import parse_pagination
from app.common.validation import parse_json
from app.companies import service as company_service
from app.resumes.download import file_response
from app.students import service as students_service

student_bp = Blueprint("student_applications", __name__, url_prefix="/api/students/me/applications")
company_bp = Blueprint("company_applications", __name__, url_prefix="/api/company")
student_required = roles_required(UserRole.STUDENT)
company_required = roles_required(UserRole.COMPANY)


def _current_student():
    return students_service.get_student(get_db(), get_current_user())


def _current_company():
    return company_service.get_company(get_db(), get_current_user())


def _company_items(applications) -> list[dict]:
    hashes = repository.resume_hashes(get_db(), [a.student_id for a in applications])
    return [company_application_to_dict(a, hashes.get(a.student_id)) for a in applications]


def _parse_status(raw: str | None) -> ApplicationStatus | None:
    if raw is None:
        return None
    try:
        return ApplicationStatus(raw)
    except ValueError:
        allowed = ", ".join(status.value for status in ApplicationStatus)
        raise ValidationError(f"status must be one of: {allowed}.") from None


# ---- student: my applications ------------------------------------------------

@student_bp.post("")
@student_required
def apply():
    data = parse_json(ApplyIn)
    application = service.apply(
        get_db(), _current_student(), data.role_id, data.note, current_app.extensions["match_config"]
    )
    return jsonify(application=student_application_to_dict(application)), 201


@student_bp.get("")
@student_required
def list_mine():
    page, per_page = parse_pagination()
    applications, total = service.list_for_student(get_db(), _current_student(), page, per_page)
    return jsonify(
        items=[student_application_to_dict(a) for a in applications], page=page, per_page=per_page, total=total
    )


@student_bp.post("/<int:application_id>/withdraw")
@student_required
def withdraw(application_id: int):
    application = service.withdraw(get_db(), _current_student(), application_id)
    return jsonify(application=student_application_to_dict(application))


# ---- company: applicants to my roles -----------------------------------------

@company_bp.get("/roles/<int:role_id>/applications")
@company_required
def list_applicants(role_id: int):
    page, per_page = parse_pagination()
    status = _parse_status(request.args.get("status"))
    applications, total = service.list_for_role(get_db(), _current_company(), role_id, status, page, per_page)
    return jsonify(items=_company_items(applications), page=page, per_page=per_page, total=total)


@company_bp.get("/applications/<int:application_id>")
@company_required
def get_applicant(application_id: int):
    application = service.get_company_application(get_db(), _current_company(), application_id)
    return jsonify(application=_company_items([application])[0])


@company_bp.patch("/applications/<int:application_id>")
@company_required
def set_status(application_id: int):
    data = parse_json(CompanyStatusIn)
    application = service.set_status_as_company(get_db(), _current_company(), application_id, data.status)
    return jsonify(application=_company_items([application])[0])


@company_bp.get("/applications/<int:application_id>/resume")
@company_required
def download_applicant_resume(application_id: int):
    return file_response(service.applicant_resume(get_db(), _current_company(), application_id))