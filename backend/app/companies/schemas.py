"""Request and response shapes for the company module."""
from typing import Annotated

from pydantic import StringConstraints, field_validator

from app.common.types import StrictModel, Url
from app.companies.models import Company

CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
About = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class CompanyProfileUpdate(StrictModel):
    """PATCH body: fields that are present are changed, `null` clears, absent = untouched."""

    name: CompanyName | None = None
    description: About | None = None
    website: Url | None = None
    location: Location | None = None

    @field_validator("name")
    @classmethod
    def name_is_required(cls, value):
        if value is None:  # only runs when the client sent the field
            raise ValueError("Cannot be null.")
        return value


def company_to_dict(company: Company, email: str, completion: int) -> dict:
    """The company's OWN view. Students will get a separate public view without the email."""
    return {
        "id": company.id,
        "email": email,
        "name": company.name,
        "description": company.description,
        "website": company.website,
        "location": company.location,
        "profile_completion": completion,
    }