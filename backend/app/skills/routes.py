"""Read-only skill dictionary, so clients know which skill names are valid."""
from flask import Blueprint, jsonify

from app.auth.decorators import login_required
from app.common.database import get_db
from app.skills import repository

bp = Blueprint("skills", __name__, url_prefix="/api/skills")


@bp.get("")
@login_required
def list_skills():
    skills = repository.list_all(get_db())
    return jsonify(skills=[{"id": s.id, "name": s.name, "category": s.category} for s in skills])