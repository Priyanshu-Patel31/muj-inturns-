"""Authentication business logic: registration, login, token issuing."""
from collections.abc import Callable
from dataclasses import dataclass

from flask import current_app
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import repository
from app.auth.models import User, UserRole
from app.auth.schemas import CompanyRegistration, LoginRequest, StudentRegistration
from app.auth.security import (
    burn_password_check,
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.common.errors import ConflictError, UnauthorizedError
from app.companies.models import Company
from app.students.models import Student

_MYSQL_DUPLICATE_ENTRY = 1062
_BAD_LOGIN = "Invalid email or password."


@dataclass(frozen=True)
class AuthResult:
    user: User
    access_token: str
    expires_in: int  # seconds


def _issue_token(user: User) -> AuthResult:
    minutes = current_app.config["JWT_EXPIRES_MINUTES"]
    token = create_access_token(
        user.id, secret=current_app.config["JWT_SECRET"], expires_minutes=minutes
    )
    return AuthResult(user=user, access_token=token, expires_in=minutes * 60)


def _register(
    db: Session,
    *,
    email: str,
    password: str,
    role: UserRole,
    make_profile: Callable[[int], object],
) -> AuthResult:
    user = User(email=email, password_hash=hash_password(password), role=role)
    db.add(user)
    try:
        db.flush()  # INSERT now, so a duplicate email fails here, inside the try
        db.add(make_profile(user.id))
        db.commit()  # user + profile are saved together or not at all
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "args", (None,))[0] == _MYSQL_DUPLICATE_ENTRY:
            raise ConflictError("An account with this email already exists.") from None
        raise
    return _issue_token(user)


def register_student(db: Session, data: StudentRegistration) -> AuthResult:
    return _register(
        db,
        email=data.email,
        password=data.password,
        role=UserRole.STUDENT,
        make_profile=lambda user_id: Student(user_id=user_id, full_name=data.full_name),
    )


def register_company(db: Session, data: CompanyRegistration) -> AuthResult:
    return _register(
        db,
        email=data.email,
        password=data.password,
        role=UserRole.COMPANY,
        make_profile=lambda user_id: Company(user_id=user_id, name=data.company_name),
    )


def authenticate(db: Session, data: LoginRequest) -> AuthResult:
    user = repository.get_by_email(db, data.email)
    if user is None:
        burn_password_check(data.password)
        raise UnauthorizedError(_BAD_LOGIN)
    # Same message whether the password is wrong or the account is disabled.
    if not verify_password(user.password_hash, data.password) or not user.is_active:
        raise UnauthorizedError(_BAD_LOGIN)
    if needs_rehash(user.password_hash):  # hash parameters were upgraded since signup
        user.password_hash = hash_password(data.password)
        db.commit()
    return _issue_token(user)