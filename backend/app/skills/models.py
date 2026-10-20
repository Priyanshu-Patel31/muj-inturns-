"""Skill dictionary, MUJ courses, and the course -> topic -> skill mapping."""
from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import Base


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    category: Mapped[str | None] = mapped_column(String(50))


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    # Honesty flag: True means seed/demo data, not an official MUJ record.
    is_demo: Mapped[bool] = mapped_column(Boolean)


class CourseMapping(Base):
    """One row = 'this topic of this course teaches this skill'."""

    __tablename__ = "course_mappings"
    __table_args__ = (
        UniqueConstraint(
            "course_id", "skill_id", "topic", name="uq_course_mappings_course_skill_topic"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="RESTRICT"))
    topic: Mapped[str] = mapped_column(String(150))

    course: Mapped[Course] = relationship()
    skill: Mapped[Skill] = relationship()

class SkillAlias(Base):
    """An alternative spelling that resolves to one dictionary skill ("ML" -> Machine Learning).

    Uniqueness is case-insensitive under MySQL's default collation. An alias must never equal
    a skill name; the resolver gives names priority and a test checks the seed data.
    """

    __tablename__ = "skill_aliases"

    id: Mapped[int] = mapped_column(primary_key=True)
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str] = mapped_column(String(80), unique=True)

    skill: Mapped[Skill] = relationship()