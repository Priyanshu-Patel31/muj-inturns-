"""Read-only course catalogue (which topic of which course teaches which skill)."""
from flask import Blueprint, jsonify

from app.auth.decorators import login_required
from app.common.database import get_db
from app.courses import repository

bp = Blueprint("courses", __name__, url_prefix="/api/courses")


@bp.get("")
@login_required
def list_courses():
    return jsonify(courses=repository.list_catalogue(get_db()))