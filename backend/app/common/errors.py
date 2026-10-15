"""Application errors and the JSON error responses they produce.

Every error leaves the API in one shape:
    {"error": {"code": "...", "message": "...", "request_id": "..."}}

AppError messages are shown to clients: never put internal details in them.
"""
import logging
from typing import Any

from flask import Flask, Response, g, jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)

# Keyed by status code, not by Werkzeug's phrase (phrases changed between versions).
_HTTP_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    413: "payload_too_large",
    415: "unsupported_media_type",
    429: "too_many_requests",
}


class AppError(Exception):
    status_code = 500
    code = "internal_error"
    default_message = "An unexpected error occurred."
    headers: dict[str, str] = {}  # extra response headers; never mutate this dict

    def __init__(self, message: str | None = None, *, details: Any = None) -> None:
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"
    default_message = "The request data is invalid."


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"
    default_message = "Authentication is required."
    headers = {"WWW-Authenticate": "Bearer"}


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"
    default_message = "You do not have permission to do that."


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    default_message = "The requested resource was not found."


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    default_message = "The request conflicts with existing data."


def _json_error(status: int, code: str, message: str, details: Any = None) -> Response:
    error: dict[str, Any] = {
        "code": code,
        "message": message,
        "request_id": g.get("request_id"),
    }
    if details is not None:
        error["details"] = details
    response = jsonify({"error": error})
    response.status_code = status
    return response


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError) -> Response:
        response = _json_error(exc.status_code, exc.code, exc.message, exc.details)
        response.headers.update(exc.headers)
        return response

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        status = exc.code or 500
        if 300 <= status < 400:
            return exc  # redirects (e.g. trailing slash) are not errors
        response = _json_error(
            status, _HTTP_CODES.get(status, "http_error"), exc.description or "HTTP error"
        )
        for name, value in exc.get_headers():  # keeps e.g. "Allow" on a 405
            if name.lower() not in ("content-type", "content-length"):
                response.headers[name] = value
        return response

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception) -> Response:
        # Full traceback goes to the log; the client only gets a generic message.
        logger.exception("Unhandled exception")
        return _json_error(500, "internal_error", "An unexpected error occurred.")