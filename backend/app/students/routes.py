"""HTTP layer for the student module.

Every route is student-only and acts on the CALLER's own data. The student is never
taken from the URL or body, so one student cannot name another (no IDOR).
"""
from flask import Blueprint, jsonify

from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.common.validation import parse_json
from app.students import service
from app.students.models import Certification, Project
from app.students.schemas import (
    CertificationIn,
    ProjectIn,
    StudentProfileUpdate,
    certification_to_dict,
    project_to_dict,
    student_to_dict,
)

bp = Blueprint("students", __name__, url_prefix="/api/students/me")
student_required = roles_required(UserRole.STUDENT)


def _current_student():
    return service.get_student(get_db(), get_current_user())


def _profile_response(student):
    email = get_current_user().email
    completion = service.profile_completion(student)
    return jsonify(student=student_to_dict(student, email, completion))


# ---- profile -------------------------------------------------------------

@bp.get("")
@student_required
def get_profile():
    return _profile_response(_current_student())


@bp.patch("")
@student_required
def update_profile():
    data = parse_json(StudentProfileUpdate)
    student = service.update_profile(get_db(), _current_student(), data)
    return _profile_response(student)


# ---- certifications ------------------------------------------------------

@bp.get("/certifications")
@student_required
def list_certifications():
    items = service.list_items(get_db(), Certification, _current_student())
    return jsonify(certifications=[certification_to_dict(item) for item in items])


@bp.post("/certifications")
@student_required
def create_certification():
    data = parse_json(CertificationIn)
    item = service.create_item(get_db(), Certification, _current_student(), data.model_dump())
    return jsonify(certification=certification_to_dict(item)), 201


@bp.put("/certifications/<int:item_id>")
@student_required
def replace_certification(item_id: int):
    data = parse_json(CertificationIn)
    item = service.replace_item(
        get_db(), Certification, _current_student(), item_id, data.model_dump()
    )
    return jsonify(certification=certification_to_dict(item))


@bp.delete("/certifications/<int:item_id>")
@student_required
def delete_certification(item_id: int):
    service.delete_item(get_db(), Certification, _current_student(), item_id)
    return "", 204


# ---- projects ------------------------------------------------------------

@bp.get("/projects")
@student_required
def list_projects():
    items = service.list_items(get_db(), Project, _current_student())
    return jsonify(projects=[project_to_dict(item) for item in items])


@bp.post("/projects")
@student_required
def create_project():
    data = parse_json(ProjectIn)
    item = service.create_item(get_db(), Project, _current_student(), data.model_dump())
    return jsonify(project=project_to_dict(item)), 201


@bp.put("/projects/<int:item_id>")
@student_required
def replace_project(item_id: int):
    data = parse_json(ProjectIn)
    item = service.replace_item(get_db(), Project, _current_student(), item_id, data.model_dump())
    return jsonify(project=project_to_dict(item))


@bp.delete("/projects/<int:item_id>")
@student_required
def delete_project(item_id: int):
    service.delete_item(get_db(), Project, _current_student(), item_id)
    return "", 204