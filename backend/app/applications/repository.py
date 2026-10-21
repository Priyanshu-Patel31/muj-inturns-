"""Database queries for applications. Every query is scoped to the caller's own rows."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.applications.models import Application
from app.applications.status import ApplicationStatus
from app.resumes.models import Resume
from app.roles.models import Role, RoleSkill

# A student's list shows the role: company by JOIN, skill links by one extra SELECT (no N+1).
_STUDENT_VIEW = (
    joinedload(Application.role).joinedload(Role.company),
    joinedload(Application.role).selectinload(Role.skill_links).joinedload(RoleSkill.skill),
)
_COMPANY_VIEW = (joinedload(Application.student), joinedload(Application.role))


def get_by_student_role(db: Session, student_id: int, role_id: int) -> Application | None:
    return db.scalar(
        select(Application).where(Application.student_id == student_id, Application.role_id == role_id)
    )


def count_for_student(db: Session, student_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Application).where(Application.student_id == student_id)) or 0


def role_has_applications(db: Session, role_id: int) -> bool:
    return db.scalar(select(Application.id).where(Application.role_id == role_id).limit(1)) is not None


def list_for_student(db: Session, student_id: int, page: int, per_page: int) -> list[Application]:
    stmt = (
        select(Application)
        .options(*_STUDENT_VIEW)
        .where(Application.student_id == student_id)
        .order_by(Application.applied_at.desc(), Application.id.desc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    )
    return list(db.scalars(stmt))


def get_for_student(db: Session, student_id: int, application_id: int, *, lock: bool = False) -> Application | None:
    """Ownership is part of the WHERE clause. lock=True is SELECT ... FOR UPDATE (status changes)."""
    stmt = select(Application).where(Application.id == application_id, Application.student_id == student_id)
    return db.scalar(stmt.with_for_update() if lock else stmt)


def get_for_company(db: Session, company_id: int, application_id: int, *, lock: bool = False) -> Application | None:
    """Only applications to THIS company's roles; anything else looks like it does not exist."""
    stmt = (
        select(Application)
        .join(Role, Role.id == Application.role_id)
        .where(Application.id == application_id, Role.company_id == company_id)
    )
    if lock:
        return db.scalar(stmt.with_for_update(of=Application))
    return db.scalar(stmt.options(*_COMPANY_VIEW))


def list_for_role(
    db: Session, role_id: int, status: ApplicationStatus | None, page: int, per_page: int
) -> tuple[list[Application], int]:
    """Best first: ranking score, then skill score, then who applied earlier."""
    where = [Application.role_id == role_id]
    if status is not None:
        where.append(Application.status == status)
    stmt = (
        select(Application)
        .options(*_COMPANY_VIEW)
        .where(*where)
        .order_by(
            Application.ranking_score.desc(),
            Application.skill_score.desc(),
            Application.applied_at.asc(),
            Application.id.asc(),
        )
        .limit(per_page)
        .offset((page - 1) * per_page)
    )
    total = db.scalar(select(func.count()).select_from(Application).where(*where)) or 0
    return list(db.scalars(stmt)), total


def resume_hashes(db: Session, student_ids: list[int]) -> dict[int, str]:
    """The CURRENT resume hash per student, in one query (compared with the one applied with)."""
    if not student_ids:
        return {}
    rows = db.execute(select(Resume.student_id, Resume.sha256).where(Resume.student_id.in_(student_ids)))
    return {student_id: sha256 for student_id, sha256 in rows}