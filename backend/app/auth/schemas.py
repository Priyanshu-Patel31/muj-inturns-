"""Request shapes (validated by Pydantic) and the response shape for users."""
import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.auth.models import User

# Deliberately simple: real validation of an email is sending it a message.
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _check_email(value: str) -> str:
    if not _EMAIL_RE.fullmatch(value):
        raise ValueError("Enter a valid email address.")
    return value


Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=254),
    AfterValidator(_check_email),
]
# Passwords are NOT stripped: leading/trailing spaces are legitimate characters.
NewPassword = Annotated[str, StringConstraints(min_length=10, max_length=128)]
LoginPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]
PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields (e.g. "role") -> 422


class StudentRegistration(_Strict):
    email: Email
    password: NewPassword
    full_name: PersonName


class CompanyRegistration(_Strict):
    email: Email
    password: NewPassword
    company_name: CompanyName


class LoginRequest(_Strict):
    email: Email
    password: LoginPassword


def user_to_dict(user: User) -> dict:
    """Explicit allow-list: a new column is never exposed by accident."""
    return {"id": user.id, "email": user.email, "role": user.role.value}