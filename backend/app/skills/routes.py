"""Read-only skill dictionary, so clients know which skill names (and aliases) are valid."""
from flask import Blueprint, jsonify

from app.auth.decorators import login_required
from app.common.database import get_db
from app.skills import repository

bp = Blueprint("skills", __name__, url_prefix="/api/skills")


@bp.get("")
@login_required
def list_skills():
    db = get_db()
    aliases = repository.aliases_by_skill(db)
    skills = repository.list_all(db)
    return jsonify(
        skills=[
            {"id": s.id, "name": s.name, "category": s.category, "aliases": aliases.get(s.id, [])}
            for s in skills
        ]
    )