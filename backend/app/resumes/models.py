"""A student's uploaded resume: the original file plus the text extracted from it."""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    func,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import Base


class Resume(Base):
    """At most one per student (UNIQUE student_id): a new upload replaces the old one."""

    __tablename__ = "resumes"
    __table_args__ = (CheckConstraint("size_bytes > 0", name="size_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), unique=True
    )
    # Display name only. Sanitised, and NEVER used to build a file path.
    original_filename: Mapped[str] = mapped_column(String(100))
    # Decided by the server from the file's bytes, never taken from the client.
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    # deferred: ordinary queries do not drag up to 4 MB of bytes along.
    content: Mapped[bytes] = mapped_column(LargeBinary(2**24 - 1), deferred=True)
    extracted_text: Mapped[str] = mapped_column(MEDIUMTEXT)
    text_truncated: Mapped[bool] = mapped_column(Boolean)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )