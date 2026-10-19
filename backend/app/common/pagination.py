"""Query-string pagination shared by list endpoints."""
from flask import request

from app.common.errors import ValidationError

MAX_PAGE = 10_000  # a huge OFFSET is slow; nobody legitimately pages this far


def parse_pagination(default_per_page: int = 20, max_per_page: int = 50) -> tuple[int, int]:
    """Return (page, per_page) from ?page=&per_page=, or raise a 422."""
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", default_per_page))
    except ValueError:
        raise ValidationError("page and per_page must be integers.") from None
    if not 1 <= page <= MAX_PAGE or not 1 <= per_page <= max_per_page:
        raise ValidationError(f"page must be 1-{MAX_PAGE} and per_page 1-{max_per_page}.")
    return page, per_page