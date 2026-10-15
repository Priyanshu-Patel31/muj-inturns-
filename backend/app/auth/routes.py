"""HTTP layer for authentication: parse, call the service, shape the response."""
from flask import Blueprint, jsonify

from app.auth import service
from app.auth.decorators import get_current_user, login_required
from app.auth.schemas import (
    CompanyRegistration,
    LoginRequest,
    StudentRegistration,
    user_to_dict,
)
from app.common.database import get_db
from app.common.validation import parse_json

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _auth_response(result: service.AuthResult, status: int):
    body = jsonify(
        user=user_to_dict(result.user),
        access_token=result.access_token,
        token_type="Bearer",
        expires_in=result.expires_in,
    )
    return body, status


@bp.post("/register/student")
def register_student():
    result = service.register_student(get_db(), parse_json(StudentRegistration))
    return _auth_response(result, 201)


@bp.post("/register/company")
def register_company():
    result = service.register_company(get_db(), parse_json(CompanyRegistration))
    return _auth_response(result, 201)


@bp.post("/login")
def login():
    result = service.authenticate(get_db(), parse_json(LoginRequest))
    return _auth_response(result, 200)


@bp.get("/me")
@login_required
def me():
    return jsonify(user=user_to_dict(get_current_user()))