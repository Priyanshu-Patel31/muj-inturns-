"""Turn request JSON into validated, typed objects (our DTO layer)."""
from typing import TypeVar

from flask import request
from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from app.common.errors import ValidationError

T = TypeVar("T", bound=BaseModel)


def parse_json(schema: type[T]) -> T:
    """Validate the JSON body against `schema`, or raise a 422 ValidationError.

    Error details list only field names and messages. The submitted values are
    never echoed back, because one of them may be a password.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a JSON object.")
    try:
        return schema.model_validate(payload)
    except PydanticValidationError as exc:
        details = [
            {
                "field": ".".join(str(part) for part in err["loc"]),
                "message": err["msg"].removeprefix("Value error, "),
            }
            for err in exc.errors(include_url=False, include_context=False, include_input=False)
        ]
        raise ValidationError(details=details) from None