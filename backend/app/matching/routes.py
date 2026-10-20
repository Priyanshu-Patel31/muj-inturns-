"""Student-facing recommendations. Always about the CALLER; the student is never in the URL."""
from flask import Blueprint, current_app, jsonify, request

from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.common.errors import ValidationError
from app.common.pagination import parse_pagination
from app.matching import service
from app.matching.schemas import match_to_dict
from app.students import service as students_service

bp = Blueprint("matching", __name__, url_prefix="/api/students/me/matches")
student_required = roles_required(UserRole.STUDENT)


def _cfg():
    return current_app.extensions["match_config"]


def _current_student():
    return students_service.get_student(get_db(), get_current_user())


def _parse_tier(raw: str | None) -> int | None:
    if raw is None:
        return None
    if raw not in ("1", "2", "3"):
        raise ValidationError("tier must be 1, 2 or 3.")
    return int(raw)


def _parse_bool(raw: str | None, name: str) -> bool:
    if raw is None or raw == "false":
        return False
    if raw == "true":
        return True
    raise ValidationError(f"{name} must be true or false.")


@bp.get("")
@student_required
def list_matches():
    page, per_page = parse_pagination()
    tier = _parse_tier(request.args.get("tier"))
    eligible_only = _parse_bool(request.args.get("eligible_only"), "eligible_only")
    cfg = _cfg()
    matches = service.recommend_roles(
        get_db(), _current_student(), cfg, tier=tier, eligible_only=eligible_only
    )
    start = (page - 1) * per_page
    return jsonify(
        items=[match_to_dict(m, cfg) for m in matches[start : start + per_page]],
        page=page,
        per_page=per_page,
        total=len(matches),
    )


@bp.get("/<int:role_id>")
@student_required
def get_match(role_id: int):
    cfg = _cfg()
    match = service.match_for_role(get_db(), _current_student(), role_id, cfg)
    return jsonify(match_to_dict(match, cfg))   