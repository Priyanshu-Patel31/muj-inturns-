"""A student's application to a role, with a frozen copy of how the match looked at that moment."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.applications.status import ApplicationStatus
from app.extensions import Base


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        # One application per student and role, enforced by the database (a race cannot break it).
        UniqueConstraint("student_id", "role_id", name="uq_applications_student_role"),
        CheckConstraint("tier BETWEEN 1 AND 3", name="tier_range"),
        CheckConstraint("skill_score BETWEEN 0 AND 100 AND ranking_score BETWEEN 0 AND 100", name="score_range"),
        # Serves "applicants of this role, best first".
        Index("ix_applications_role_id_ranking_score", "role_id", "ranking_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"))
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus, name="application_status", values_callable=lambda e: [m.value for m in e]),
        default=ApplicationStatus.APPLIED,
    )
    note: Mapped[str | None] = mapped_column(String(1000))

    # Frozen at the moment of applying. Later profile changes do not rewrite history.
    skill_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    ranking_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    tier: Mapped[int] = mapped_column(SmallInteger)
    scoring_version: Mapped[str] = mapped_column(String(30))
    resume_sha256: Mapped[str] = mapped_column(String(64))  # which resume the company was shown
    snapshot: Mapped[dict] = mapped_column(JSON)  # the full `match` object the student saw

    applied_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    status_changed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    student = relationship("Student")
    role = relationship("Role")