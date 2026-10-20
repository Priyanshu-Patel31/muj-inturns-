"""Skill-match scoring. Pure functions: no database, no Flask, easy to test.

Every skill is one axis of a vector space.
    role vector      a_i = 1 if the role asks for skill i, else 0
    student vector   b_i = 1 if the student has skill i, else 0
Each axis has a weight w_i: core skill, secondary skill, or (for a skill the role does not
ask for) `extra_skill_weight`. The weighted cosine is

    cos = sum(w_i a_i b_i) / ( sqrt(sum(w_i a_i^2)) * sqrt(sum(w_i b_i^2)) )

Scaling axis i by sqrt(w_i) in both vectors turns this into the ordinary cosine, which is
what scikit-learn computes (a test checks the two agree).

With extra_skill_weight = 0 it simplifies to   cos = sqrt(coverage)   where

    coverage = weight of matched required skills / weight of all required skills

(the report's "Matched / Required" formula, with core skills counting extra).
So cosine is always >= coverage: this is the documented "inflation".
"""
import json
from collections.abc import Collection, Mapping
from dataclasses import asdict, dataclass
from decimal import Decimal
from math import sqrt
from typing import Any

PRIMARY_METRICS = ("cosine", "coverage")
TIER_LABELS = {1: "Direct recommendation", 2: "Targeted upskilling", 3: "Foundation roadmap"}


@dataclass(frozen=True)
class MatchConfig:
    primary_metric: str = "cosine"
    core_weight: float = 2.0
    secondary_weight: float = 1.0
    extra_skill_weight: float = 0.0
    tier1_min: float = 90.0
    tier2_min: float = 70.0
    scoring_version: str = "skills-v1"
    # Ranking only (Phase 13). These never change the skill score or the tier.
    weight_skill: float = 0.70
    weight_text: float = 0.10
    weight_courses: float = 0.10
    weight_projects: float = 0.10
    text_saturation: float = 40.0  # text similarity (percent) that counts as a full text score

    def __post_init__(self) -> None:
        problems = []
        if self.primary_metric not in PRIMARY_METRICS:
            problems.append(f"MATCH_PRIMARY_METRIC must be one of {PRIMARY_METRICS}")
        if self.core_weight <= 0 or self.secondary_weight <= 0:
            problems.append("core and secondary weights must be greater than 0")
        if self.extra_skill_weight < 0:
            problems.append("extra skill weight must not be negative")
        if not 0 < self.tier2_min < self.tier1_min <= 100:
            problems.append("tier thresholds must satisfy 0 < tier2 < tier1 <= 100")
        weights = (self.weight_text, self.weight_courses, self.weight_projects)
        if self.weight_skill <= 0 or min(weights) < 0:
            problems.append("ranking weights: skill must be greater than 0, the others must not be negative")
        if not 0 < self.text_saturation <= 100:
            problems.append("MATCH_TEXT_SATURATION must be greater than 0 and at most 100")
        if not self.scoring_version.strip() or len(self.scoring_version) > 30:
            problems.append("scoring version must be 1-30 characters")
        if problems:
            raise ValueError("; ".join(problems))

    @classmethod
    def from_mapping(cls, cfg: Mapping[str, Any]) -> "MatchConfig":
        return cls(
            primary_metric=cfg["MATCH_PRIMARY_METRIC"],
            core_weight=float(cfg["MATCH_CORE_WEIGHT"]),
            secondary_weight=float(cfg["MATCH_SECONDARY_WEIGHT"]),
            extra_skill_weight=float(cfg["MATCH_EXTRA_SKILL_WEIGHT"]),
            tier1_min=float(cfg["MATCH_TIER1_MIN"]),
            tier2_min=float(cfg["MATCH_TIER2_MIN"]),
            scoring_version=str(cfg["MATCH_SCORING_VERSION"]),
            weight_skill=float(cfg["MATCH_WEIGHT_SKILL"]),
            weight_text=float(cfg["MATCH_WEIGHT_TEXT"]),
            weight_courses=float(cfg["MATCH_WEIGHT_COURSES"]),
            weight_projects=float(cfg["MATCH_WEIGHT_PROJECTS"]),
            text_saturation=float(cfg["MATCH_TEXT_SATURATION"]),
        )

    def fingerprint(self) -> str:
        """Stable text of every setting; part of the snapshot's input hash."""
        return json.dumps(asdict(self), sort_keys=True)


@dataclass(frozen=True)
class MatchOutcome:
    score: float  # the primary metric, percent 0-100
    cosine: float  # percent
    coverage: float  # percent
    tier: int
    matched_core: frozenset[int]
    missing_core: frozenset[int]
    matched_secondary: frozenset[int]
    missing_secondary: frozenset[int]
    extra_count: int  # skills the student has that the role does not ask for

    @property
    def matched_ids(self) -> frozenset[int]:
        return self.matched_core | self.matched_secondary

    def breakdown(self) -> dict:
        """JSON-able record stored in match_results (skill ids, not names)."""
        return {
            "matched_core": sorted(self.matched_core),
            "missing_core": sorted(self.missing_core),
            "matched_secondary": sorted(self.matched_secondary),
            "missing_secondary": sorted(self.missing_secondary),
            "extra_count": self.extra_count,
        }


def _percent(value: float) -> float:
    return round(min(max(value, 0.0), 1.0) * 100, 2)


def tier_for(score: float, cfg: MatchConfig) -> int:
    """Tier from the ROUNDED score, so what the user sees is what decides the tier."""
    if score >= cfg.tier1_min:
        return 1
    if score >= cfg.tier2_min:
        return 2
    return 3


def score_match(
    role_core: Collection[int],
    role_secondary: Collection[int],
    student_skills: Collection[int],
    cfg: MatchConfig,
) -> MatchOutcome:
    core = frozenset(role_core)
    secondary = frozenset(role_secondary) - core  # a skill is core or secondary, never both
    have = frozenset(student_skills)
    matched_core, matched_secondary = core & have, secondary & have
    extras = have - core - secondary

    total_weight = cfg.core_weight * len(core) + cfg.secondary_weight * len(secondary)
    matched_weight = cfg.core_weight * len(matched_core) + cfg.secondary_weight * len(matched_secondary)
    student_norm_sq = matched_weight + cfg.extra_skill_weight * len(extras)

    coverage = matched_weight / total_weight if total_weight else 0.0
    # matched_weight > 0 implies total_weight > 0 and student_norm_sq > 0: no division by zero.
    cosine = matched_weight / sqrt(total_weight * student_norm_sq) if matched_weight > 0 else 0.0

    cosine_pct, coverage_pct = _percent(cosine), _percent(coverage)
    score = cosine_pct if cfg.primary_metric == "cosine" else coverage_pct
    return MatchOutcome(
        score=score,
        cosine=cosine_pct,
        coverage=coverage_pct,
        tier=tier_for(score, cfg),
        matched_core=matched_core,
        missing_core=core - have,
        matched_secondary=matched_secondary,
        missing_secondary=secondary - have,
        extra_count=len(extras),
    )


def _status(required, actual) -> str:
    if required is None:
        return "not_required"
    if actual is None:
        return "unknown"
    return "met" if actual >= required else "not_met"


def eligibility(
    *,
    min_cgpa: Decimal | None,
    required_branch: str | None,
    cgpa: Decimal | None,
    branch: str | None,
) -> dict:
    """Hard requirements reported next to the score; they never change the score."""
    cgpa_status = _status(min_cgpa, cgpa)
    if required_branch is None:
        branch_status = "not_required"
    elif branch is None:
        branch_status = "unknown"
    else:
        branch_status = "met" if branch == required_branch else "not_met"
    return {
        "cgpa": cgpa_status,
        "branch": branch_status,
        "eligible": "not_met" not in (cgpa_status, branch_status),
    }