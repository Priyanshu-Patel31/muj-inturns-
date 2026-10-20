"""Snapshot of the latest score for each (student, role) pair."""
from datetime import datetime
from decimal import Decimal
from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import Base
from app.learning.models import LearningResource  # noqa: F401


class MatchResult(Base):
    __tablename__ = "match_results"
    __table_args__ = (
        UniqueConstraint("student_id", "role_id", name="uq_match_results_student_role"),
        CheckConstraint("tier BETWEEN 1 AND 3", name="tier_range"),
        CheckConstraint(
            "cosine_score BETWEEN 0 AND 100 AND coverage_score BETWEEN 0 AND 100 "
            "AND final_score BETWEEN 0 AND 100",
            name="score_range",
        ),
        Index("ix_match_results_role_id_final_score", "role_id", "final_score"),  # rank a role's candidates
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"))
    cosine_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    coverage_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    # The score that decides the tier. Phase 13 will store the combined score here.
    final_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    tier: Mapped[int] = mapped_column(SmallInteger)
    breakdown: Mapped[dict] = mapped_column(JSON)
    # sha256 of the inputs and settings; the row is rewritten only when it changes.
    input_hash: Mapped[str] = mapped_column(String(64))
    scoring_version: Mapped[str] = mapped_column(String(30))
    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())