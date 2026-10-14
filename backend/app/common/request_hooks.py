"""Per-request plumbing: request id, security headers, one access-log line."""
import logging
import re
import time
import uuid

from flask import Flask, Response, g, request

logger = logging.getLogger(__name__)

_SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")


def register_request_hooks(app: Flask) -> None:
    @app.before_request
    def start_request() -> None:
        # Accept a caller's id only if it is harmless; otherwise a header containing
        # newlines could forge log lines (log injection).
        incoming = request.headers.get("X-Request-ID", "")
        g.request_id = incoming if _SAFE_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        g.started_at = time.perf_counter()

    @app.after_request
    def finish_request(response: Response) -> Response:
        response.headers["X-Request-ID"] = g.get("request_id", "-")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        elapsed_ms = (time.perf_counter() - g.get("started_at", time.perf_counter())) * 1000
        # %r on the path escapes control characters; the query string is never logged.
        logger.info(
            "%s %r -> %s (%.1f ms)", request.method, request.path, response.status_code, elapsed_ms
        )
        return response