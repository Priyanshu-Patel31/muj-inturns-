"""Gap report. Student-only and always about the CALLER."""
from flask import Blueprint, current_app, jsonify

from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.learning import service
from app.students import service as students_service

bp = Blueprint("learning", __name__, url_prefix="/api/students/me/matches")
student_required = roles_required(UserRole.STUDENT)


@bp.get("/<int:role_id>/gap")
@student_required
def get_gap(role_id: int):
    student = students_service.get_student(get_db(), get_current_user())
    cfg = current_app.extensions["match_config"]
    return jsonify(service.gap_report(get_db(), student, role_id, cfg)) 