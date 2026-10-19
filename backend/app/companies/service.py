"""Company business rules."""
from sqlalchemy.orm import Session

from app.auth.models import User
from app.common.errors import NotFoundError
from app.companies import repository
from app.companies.models import Company
from app.companies.schemas import CompanyProfileUpdate

# The name always exists, so completion is measured on the optional fields.
_COMPLETION_FIELDS = ("description", "website", "location")


def get_company(db: Session, user: User) -> Company:
    company = repository.get_company_by_user_id(db, user.id)
    if company is None:  # registration always creates one; this means inconsistent data
        raise NotFoundError("Company profile not found.")
    return company


def profile_completion(company: Company) -> int:
    filled = sum(getattr(company, name) is not None for name in _COMPLETION_FIELDS)
    return round(100 * filled / len(_COMPLETION_FIELDS))


def update_profile(db: Session, company: Company, data: CompanyProfileUpdate) -> Company:
    # exclude_unset: only fields the client actually sent. The schema is the whitelist.
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(company, field, value)
    db.commit()
    return company