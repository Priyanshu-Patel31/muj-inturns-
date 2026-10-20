"""Database queries for roles. Company queries are always scoped to one company."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.roles.models import Role, RoleSkill

# Everything a role response needs in a FIXED number of queries (no N+1):
# the company by JOIN, the skill links by one extra SELECT, each link's skill by JOIN.
_DETAIL_LOADING = (
    joinedload(Role.company),
    selectinload(Role.skill_links).joinedload(RoleSkill.skill),
)


def _page(stmt, page: int, per_page: int):
    return stmt.limit(per_page).offset((page - 1) * per_page)


def get_company_role(db: Session, company_id: int, role_id: int) -> Role | None:
    """Ownership is part of the WHERE clause: another company's id simply finds nothing."""
    stmt = (
        select(Role)
        .options(*_DETAIL_LOADING)
        .where(Role.id == role_id, Role.company_id == company_id)
    )
    return db.scalar(stmt)


def list_company_roles(db: Session, company_id: int, page: int, per_page: int) -> list[Role]:
    stmt = (
        select(Role)
        .options(*_DETAIL_LOADING)
        .where(Role.company_id == company_id)
        .order_by(Role.id.desc())
    )
    return list(db.scalars(_page(stmt, page, per_page)))


def count_company_roles(db: Session, company_id: int) -> int:
    stmt = select(func.count()).select_from(Role).where(Role.company_id == company_id)
    return db.scalar(stmt) or 0


def get_active_role(db: Session, role_id: int) -> Role | None:
    stmt = select(Role).options(*_DETAIL_LOADING).where(Role.id == role_id, Role.is_active.is_(True))
    return db.scalar(stmt)


def list_active_roles(db: Session, page: int, per_page: int) -> list[Role]:
    stmt = (
        select(Role)
        .options(*_DETAIL_LOADING)
        .where(Role.is_active.is_(True))
        .order_by(Role.created_at.desc(), Role.id.desc())  # served by ix_roles_is_active_created_at
    )
    return list(db.scalars(_page(stmt, page, per_page)))


def count_active_roles(db: Session) -> int:
    stmt = select(func.count()).select_from(Role).where(Role.is_active.is_(True))
    return db.scalar(stmt) or 0

def list_all_active(db: Session) -> list[Role]:
    """Every active role, fully loaded (company, skill links, skills) in a fixed number of queries."""
    stmt = select(Role).options(*_DETAIL_LOADING).where(Role.is_active.is_(True)).order_by(Role.id)
    return list(db.scalars(stmt))