"""Application statuses and who may change them. Pure: no database, no Flask.

    applied ──company──> shortlisted ──company──> accepted
       │                      │
       ├──company──> rejected <┘
       └─student──> withdrawn <── (student, from applied or shortlisted)

accepted, rejected and withdrawn are final. One table of allowed moves per actor is easier to
read, test and change than if/else chains spread over the routes.
"""
import enum

STUDENT = "student"
COMPANY = "company"


class ApplicationStatus(str, enum.Enum):
    APPLIED = "applied"
    SHORTLISTED = "shortlisted"
    REJECTED = "rejected"
    ACCEPTED = "accepted"
    WITHDRAWN = "withdrawn"


_S = ApplicationStatus
_ALLOWED: dict[str, dict[ApplicationStatus, frozenset[ApplicationStatus]]] = {
    COMPANY: {
        _S.APPLIED: frozenset({_S.SHORTLISTED, _S.REJECTED}),
        _S.SHORTLISTED: frozenset({_S.ACCEPTED, _S.REJECTED}),
    },
    STUDENT: {
        _S.APPLIED: frozenset({_S.WITHDRAWN}),
        _S.SHORTLISTED: frozenset({_S.WITHDRAWN}),
    },
}


def allowed_targets(actor: str, current: ApplicationStatus) -> list[ApplicationStatus]:
    """The statuses `actor` may move an application to from `current` (a stable order)."""
    return sorted(_ALLOWED[actor].get(current, frozenset()), key=lambda status: status.value)


def can_change(actor: str, current: ApplicationStatus, target: ApplicationStatus) -> bool:
    return target in _ALLOWED[actor].get(current, frozenset())