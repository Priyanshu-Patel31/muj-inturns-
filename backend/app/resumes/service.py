"""Resume business rules: validate, extract, store."""
import hashlib
from pathlib import Path

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from werkzeug.utils import secure_filename

from app.common.errors import ConflictError, NotFoundError, ValidationError
from app.resumes import extraction, repository
from app.resumes.models import Resume
from app.students.models import Student

# Below the 5 MB request cap in config, so a 4-5 MB upload gets a clear message from us.
MAX_RESUME_BYTES = 4 * 1024 * 1024
MIN_TEXT_CHARS = 20
CONTENT_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _safe_filename(raw: str | None, kind: str) -> str:
    """A harmless display name whose extension always matches the detected type."""
    stem = Path(secure_filename(raw or "")).stem[:80] or "resume"
    return f"{stem}.{kind}"


def save_resume(db: Session, student: Student, raw_filename: str | None, data: bytes) -> Resume:
    if not data:
        raise ValidationError("The file is empty.")
    if len(data) > MAX_RESUME_BYTES:
        raise ValidationError("The file is larger than 4 MB.")
    kind = extraction.detect_type(data)
    if kind is None:
        raise ValidationError("Unsupported file type. Upload a PDF or a Word (.docx) file.")
    try:
        raw_text = extraction.extract_text(data, kind)
    except extraction.ExtractionError as exc:
        raise ValidationError(str(exc)) from None

    text, truncated = extraction.normalize_text(raw_text)
    if len(text) < MIN_TEXT_CHARS:
        raise ValidationError(
            "No readable text was found. Scanned or image-only resumes are not supported "
            "(there is no OCR)."
        )

    resume = repository.get_by_student(db, student.id) or Resume(student_id=student.id)
    resume.original_filename = _safe_filename(raw_filename, kind)
    resume.content_type = CONTENT_TYPES[kind]
    resume.size_bytes = len(data)
    resume.sha256 = hashlib.sha256(data).hexdigest()
    resume.content = data
    resume.extracted_text = text
    resume.text_truncated = truncated
    db.add(resume)
    try:
        db.commit()
    except IntegrityError:  # two first-time uploads racing on UNIQUE(student_id)
        db.rollback()
        raise ConflictError("Your resume was updated by another request. Please try again.") from None
    return resume


def get_resume(db: Session, student: Student) -> Resume:
    resume = repository.get_by_student(db, student.id)
    if resume is None:
        raise NotFoundError("No resume uploaded.")
    return resume


def get_resume_file(db: Session, student: Student) -> Resume:
    resume = repository.get_with_content(db, student.id)
    if resume is None:
        raise NotFoundError("No resume uploaded.")
    return resume


def delete_resume(db: Session, student: Student) -> None:
    db.delete(get_resume(db, student))
    db.commit()