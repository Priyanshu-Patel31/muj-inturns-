"""Route decorators: authentication (who are you?) and authorization (may you?)."""
from functools import wraps

from flask import current_app, g, request

from app.auth.models import User, UserRole
from app.auth.repository import get_by_id
from app.auth.security import decode_access_token
from app.common.database import get_db
from app.common.errors import ForbiddenError, UnauthorizedError


def _authenticate_request() -> User:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        raise UnauthorizedError("Authentication is required.")
    user_id = decode_access_token(token, secret=current_app.config["JWT_SECRET"])
    user = get_by_id(get_db(), user_id)
    # The database is the authority: a deleted or deactivated account stops working
    # immediately, even though its token has not expired.
    if user is None or not user.is_active:
        raise UnauthorizedError("Invalid or expired token.")
    return user


def get_current_user() -> User:
    """The authenticated user. Only valid inside a route protected by a decorator below."""
    return g.current_user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        g.current_user = _authenticate_request()
        return view(*args, **kwargs)

    return wrapper


def roles_required(*roles: UserRole):
    """401 if not logged in, 403 if logged in with the wrong role."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = _authenticate_request()
            if user.role not in roles:
                raise ForbiddenError()
            g.current_user = user
            return view(*args, **kwargs)

        return wrapper

    return decorator    