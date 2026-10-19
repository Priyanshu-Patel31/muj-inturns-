"""Internship/job roles and their required skills."""
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, ForeignKey, Index, Integer, Numeric,
    SmallInteger, String, Text, true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import TimestampMixin
from app.extensions import Base


class Role(TimestampMixin, Base):
    __tablename__ = "roles"
    __table_args__ = (
        CheckConstraint("min_cgpa >= 0 AND min_cgpa <= 10", name="min_cgpa_range"),
        CheckConstraint("duration_weeks > 0", name="duration_positive"),
        # Serves "list active roles, newest first" with pagination.
        Index("ix_roles_is_active_created_at", "is_active", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)  # also the text used for TF-IDF
    location: Mapped[str | None] = mapped_column(String(120))
    stipend_per_month: Mapped[int | None] = mapped_column(Integer)  # INR (assumption)
    duration_weeks: Mapped[int | None] = mapped_column(SmallInteger)
    min_cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    required_branch: Mapped[str | None] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=true())

    skill_links: Mapped[list["RoleSkill"]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )
    company = relationship("Company")


class RoleSkill(Base):
    """Required skill for a role. is_core drives the core/secondary weights."""

    __tablename__ = "role_skills"

    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True
    )
    is_core: Mapped[bool] = mapped_column(Boolean)

    role: Mapped[Role] = relationship(back_populates="skill_links")
    skill = relationship("Skill")