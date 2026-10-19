"""HTTP layer for the company module.

Every route is company-only and acts on the CALLER's own company. The company is never
taken from the URL or body, so one company cannot name another (no IDOR).
"""
from flask import Blueprint, jsonify

from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.common.validation import parse_json
from app.companies import service
from app.companies.schemas import CompanyProfileUpdate, company_to_dict

bp = Blueprint("companies", __name__, url_prefix="/api/company")
company_required = roles_required(UserRole.COMPANY)


def _current_company():
    return service.get_company(get_db(), get_current_user())


def _profile_response(company):
    email = get_current_user().email
    completion = service.profile_completion(company)
    return jsonify(company=company_to_dict(company, email, completion))


@bp.get("/me")
@company_required
def get_profile():
    return _profile_response(_current_company())


@bp.patch("/me")
@company_required
def update_profile():
    data = parse_json(CompanyProfileUpdate)
    company = service.update_profile(get_db(), _current_company(), data)
    return _profile_response(company)