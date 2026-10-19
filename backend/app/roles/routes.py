"""HTTP layer for roles: the company's management view and the students' browsing view."""
from flask import Blueprint, jsonify

from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.common.pagination import parse_pagination
from app.common.validation import parse_json
from app.companies import service as company_service
from app.roles import service
from app.roles.schemas import RoleIn, role_to_dict

company_bp = Blueprint("company_roles", __name__, url_prefix="/api/company/roles")
student_bp = Blueprint("roles", __name__, url_prefix="/api/roles")
company_required = roles_required(UserRole.COMPANY)
student_required = roles_required(UserRole.STUDENT)


def _current_company():
    return company_service.get_company(get_db(), get_current_user())


def _page_response(roles, total: int, page: int, per_page: int):
    return jsonify(
        items=[role_to_dict(role) for role in roles], page=page, per_page=per_page, total=total
    )


# ---- company: manage own roles ---------------------------------------------

@company_bp.get("")
@company_required
def list_own_roles():
    page, per_page = parse_pagination()
    roles, total = service.list_company_roles(get_db(), _current_company(), page, per_page)
    return _page_response(roles, total, page, per_page)


@company_bp.post("")
@company_required
def create_role():
    data = parse_json(RoleIn)
    role = service.create_role(get_db(), _current_company(), data)
    return jsonify(role=role_to_dict(role)), 201


@company_bp.get("/<int:role_id>")
@company_required
def get_own_role(role_id: int):
    role = service.get_company_role(get_db(), _current_company(), role_id)
    return jsonify(role=role_to_dict(role))


@company_bp.put("/<int:role_id>")
@company_required
def replace_role(role_id: int):
    data = parse_json(RoleIn)
    company = _current_company()
    role = service.get_company_role(get_db(), company, role_id)
    return jsonify(role=role_to_dict(service.update_role(get_db(), role, data)))


@company_bp.delete("/<int:role_id>")
@company_required
def delete_role(role_id: int):
    role = service.get_company_role(get_db(), _current_company(), role_id)
    service.delete_role(get_db(), role)
    return "", 204


# ---- students: browse active roles -------------------------------------------

@student_bp.get("")
@student_required
def list_roles():
    page, per_page = parse_pagination()
    roles, total = service.list_active_roles(get_db(), page, per_page)
    return _page_response(roles, total, page, per_page)


@student_bp.get("/<int:role_id>")
@student_required
def get_role(role_id: int):
    return jsonify(role=role_to_dict(service.get_active_role(get_db(), role_id)))