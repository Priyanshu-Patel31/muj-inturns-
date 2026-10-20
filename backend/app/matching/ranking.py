"""Ranking score: orders roles (and, in Phase 14, applicants). Pure: no database, no Flask.

The report (section 4.7.2) names four factors for the "Final Match Score": technical skills,
job-description similarity, verified (course-linked) skills, and projects/certifications.
Each becomes a 0-100 component, and the ranking score is their weighted average.

What the ranking score is NOT: it does not decide the tier. Tiers come from the skill score,
whose thresholds the report defines. The text component is small, uncalibrated and can be gamed
by keyword stuffing, so it may nudge the ORDER of roles but never move a student between tiers.

A student without a resume has no text component. Its weight is left out of the average rather
than counted as zero, so not having uploaded a resume is not punished.
"""
from collections.abc import Collection
from dataclasses import dataclass

from app.matching.engine import MatchConfig


@dataclass(frozen=True)
class Ranking:
    score: float  # percent 0-100, for ordering only
    skill: float  # components, each percent 0-100
    text: float | None  # None when the student has no resume
    courses: float
    projects: float


def backed_percent(
    role_core: Collection[int], role_secondary: Collection[int], backed: Collection[int], cfg: MatchConfig
) -> float:
    """Share (by weight) of the role's required skills that are backed by the given evidence.

    "backed" is the set of skill ids the student has through one source (coursework, or projects
    and certifications). Only skills the role asks for count, so this is never above coverage.
    """
    core = frozenset(role_core)
    secondary = frozenset(role_secondary) - core
    have = frozenset(backed)
    total = cfg.core_weight * len(core) + cfg.secondary_weight * len(secondary)
    if not total:
        return 0.0
    covered = cfg.core_weight * len(core & have) + cfg.secondary_weight * len(secondary & have)
    return round(min(covered / total, 1.0) * 100, 2)


def normalise_text(similarity: float, cfg: MatchConfig) -> float:
    """Map raw text similarity to 0-100: `text_saturation` percent or more counts as 100."""
    return round(min(max(similarity, 0.0) / cfg.text_saturation, 1.0) * 100, 2)


def combine(
    skill_score: float,
    text_similarity: float | None,
    courses: float,
    projects: float,
    cfg: MatchConfig,
) -> Ranking:
    text = None if text_similarity is None else normalise_text(text_similarity, cfg)
    parts = [
        (cfg.weight_skill, skill_score),
        (cfg.weight_courses, courses),
        (cfg.weight_projects, projects),
    ]
    if text is not None:
        parts.append((cfg.weight_text, text))
    total_weight = sum(weight for weight, _ in parts)  # > 0 because weight_skill > 0
    score = sum(weight * value for weight, value in parts) / total_weight
    return Ranking(round(min(max(score, 0.0), 100.0), 2), skill_score, text, courses, projects)