"""Validated field types and the strict base model shared by all request schemas."""
from typing import Annotated
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints


class StrictModel(BaseModel):
    """Base for every request body: unknown fields (user_id, id, role...) -> 422."""

    model_config = ConfigDict(extra="forbid")


def _check_http_url(value: str) -> str:
    # Only http(s): a stored "javascript:" link would become XSS once rendered as a link.
    parts = urlparse(value)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError("Enter a full http(s) URL.")
    return value


Url = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=255),
    AfterValidator(_check_http_url),
]