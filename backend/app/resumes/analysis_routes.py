"""Resume analysis endpoints. Student-only and always about the CALLER."""
from flask import Blueprint, jsonify

from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.common.pagination import parse_pagination
from app.resumes import analysis_service as service
from app.students import service as students_service

bp = Blueprint("resume_analysis", __name__, url_prefix="/api/students/me/resume")
student_required = roles_required(UserRole.STUDENT)


def _current_student():
    return students_service.get_student(get_db(), get_current_user())


@bp.get("/skills")
@student_required
def suggest_skills():
    return jsonify(service.suggest_skills(get_db(), _current_student()))


@bp.get("/similar-roles")
@student_required
def similar_roles():
    page, per_page = parse_pagination()
    items, total = service.similar_roles(get_db(), _current_student(), page, per_page)
    return jsonify(items=items, page=page, per_page=per_page, total=total)