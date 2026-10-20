"""Upskilling catalogue: where a student can learn a skill.

DEMO DATA for now. No partnerships exist yet; every seeded row has is_demo = True.
"""
from sqlalchemy import Boolean, CheckConstraint, ForeignKey, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import Base


class LearningResource(Base):
    __tablename__ = "learning_resources"
    __table_args__ = (
        UniqueConstraint("skill_id", "title", name="uq_learning_resources_skill_title"),
        CheckConstraint("estimated_hours > 0", name="hours_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(150))
    provider: Mapped[str] = mapped_column(String(80))
    url: Mapped[str] = mapped_column(String(255))
    estimated_hours: Mapped[int | None] = mapped_column(SmallInteger)
    # Honesty flag: True means invented demo data, not a real or partner listing.
    is_demo: Mapped[bool] = mapped_column(Boolean)