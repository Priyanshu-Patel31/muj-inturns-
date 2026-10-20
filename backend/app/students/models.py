"""Student profile, transcript and declared skills."""
from decimal import Decimal
from datetime import date

from sqlalchemy import (
    CheckConstraint, Column, Date, ForeignKey, Numeric, SmallInteger, String, Table,Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import TimestampMixin
from app.extensions import Base

# Pure link table (no extra attributes) -> a plain Table is enough.
student_skills = Table(
    "student_skills",
    Base.metadata,
    Column("student_id", ForeignKey("students.id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True),
)


class Student(TimestampMixin, Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("cgpa >= 0 AND cgpa <= 10", name="cgpa_range"),
        CheckConstraint("academic_year BETWEEN 1 AND 6", name="academic_year_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    full_name: Mapped[str] = mapped_column(String(120))
    # Nullable: a student registers first and completes the profile later.
    program: Mapped[str | None] = mapped_column(String(80))
    branch: Mapped[str | None] = mapped_column(String(80))
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    academic_year: Mapped[int | None] = mapped_column(SmallInteger)
    preferred_location: Mapped[str | None] = mapped_column(String(120))

    skills = relationship("Skill", secondary=student_skills)
    course_links: Mapped[list["StudentCourse"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class StudentCourse(Base):
    """A course the student has completed (the input to course-linked skills)."""

    __tablename__ = "student_courses"

    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT"), primary_key=True
    )
    grade: Mapped[str | None] = mapped_column(String(3))

    student: Mapped[Student] = relationship(back_populates="course_links")
    course = relationship("Course")
class Certification(TimestampMixin, Base):
    """Self-reported certification. NOT verified by the platform."""

    __tablename__ = "certifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(150))
    issuer: Mapped[str | None] = mapped_column(String(150))
    issued_on: Mapped[date | None] = mapped_column(Date)
    credential_url: Mapped[str | None] = mapped_column(String(255))
    skills = relationship("Skill", secondary="certification_skills")


class Project(TimestampMixin, Base):
    """Self-reported project. The description is later used as matching evidence."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(255))
    skills = relationship("Skill", secondary="project_skills")

# Link tables: which dictionary skills a self-reported item claims to demonstrate.
certification_skills = Table(
    "certification_skills",
    Base.metadata,
    Column("certification_id", ForeignKey("certifications.id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True),
)

project_skills = Table(
    "project_skills",
    Base.metadata,
    Column("project_id", ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True),
)