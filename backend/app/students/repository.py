"""Database queries for the student module. Every item query is scoped to one student."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.students.models import Certification, Project, Student

OwnedItem = Certification | Project


def get_student_by_user_id(db: Session, user_id: int) -> Student | None:
    return db.scalar(select(Student).where(Student.user_id == user_id))


def list_owned(db: Session, model: type[OwnedItem], student_id: int) -> list[OwnedItem]:
    stmt = select(model).where(model.student_id == student_id).order_by(model.id)
    return list(db.scalars(stmt))


def get_owned(
    db: Session, model: type[OwnedItem], student_id: int, item_id: int
) -> OwnedItem | None:
    """Ownership is part of the WHERE clause: another student's id simply finds nothing."""
    stmt = select(model).where(model.id == item_id, model.student_id == student_id)
    return db.scalar(stmt)


def count_owned(db: Session, model: type[OwnedItem], student_id: int) -> int:
    stmt = select(func.count()).select_from(model).where(model.student_id == student_id)
    return db.scalar(stmt) or 0 