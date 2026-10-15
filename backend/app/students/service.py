"""Student business rules."""
from typing import Any

from sqlalchemy.orm import Session

from app.auth.models import User
from app.common.errors import ConflictError, NotFoundError
from app.students import repository
from app.students.models import Student
from app.students.repository import OwnedItem
from app.students.schemas import StudentProfileUpdate

MAX_ITEMS_PER_STUDENT = 50  # per kind (certifications, projects)

# Extended in later phases (skills, resume).
_COMPLETION_FIELDS = ("program", "branch", "cgpa", "academic_year", "preferred_location")


def get_student(db: Session, user: User) -> Student:
    student = repository.get_student_by_user_id(db, user.id)
    if student is None:  # registration always creates one; this means inconsistent data
        raise NotFoundError("Student profile not found.")
    return student


def profile_completion(student: Student) -> int:
    filled = sum(getattr(student, name) is not None for name in _COMPLETION_FIELDS)
    return round(100 * filled / len(_COMPLETION_FIELDS))


def update_profile(db: Session, student: Student, data: StudentProfileUpdate) -> Student:
    # exclude_unset: only fields the client actually sent. The schema is the whitelist.
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(student, field, value)
    db.commit()
    return student


def list_items(db: Session, model: type[OwnedItem], student: Student) -> list[OwnedItem]:
    return repository.list_owned(db, model, student.id)


def create_item(
    db: Session, model: type[OwnedItem], student: Student, values: dict[str, Any]
) -> OwnedItem:
    if repository.count_owned(db, model, student.id) >= MAX_ITEMS_PER_STUDENT:
        raise ConflictError(f"You can store at most {MAX_ITEMS_PER_STUDENT} items of this kind.")
    item = model(student_id=student.id, **values)
    db.add(item)
    db.commit()
    return item


def _get_owned_or_404(
    db: Session, model: type[OwnedItem], student: Student, item_id: int
) -> OwnedItem:
    # 404, not 403: do not reveal that someone else's item exists.
    item = repository.get_owned(db, model, student.id, item_id)
    if item is None:
        raise NotFoundError("Item not found.")
    return item


def replace_item(
    db: Session, model: type[OwnedItem], student: Student, item_id: int, values: dict[str, Any]
) -> OwnedItem:
    item = _get_owned_or_404(db, model, student, item_id)
    for field, value in values.items():
        setattr(item, field, value)
    db.commit()
    return item


def delete_item(db: Session, model: type[OwnedItem], student: Student, item_id: int) -> None:
    item = _get_owned_or_404(db, model, student, item_id)
    db.delete(item)
    db.commit() 