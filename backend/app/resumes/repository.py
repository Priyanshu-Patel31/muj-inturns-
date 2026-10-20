"""Database queries for resumes. Always scoped to one student."""
from sqlalchemy import select
from sqlalchemy.orm import Session, undefer

from app.resumes.models import Resume


def get_by_student(db: Session, student_id: int) -> Resume | None:
    return db.scalar(select(Resume).where(Resume.student_id == student_id))


def get_with_content(db: Session, student_id: int) -> Resume | None:
    """Same, but also loads the stored file bytes (only the download needs them)."""
    stmt = select(Resume).options(undefer(Resume.content)).where(Resume.student_id == student_id)
    return db.scalar(stmt)