"""Skill-gap planning: pure functions on top of the scoring engine (no database).

The plan answers "which missing skill should I learn next?" greedily: at each step it adds
the missing skill that raises the score most, then recomputes with the SAME engine, so every
number agrees with the match screen. Scores are projections ("if you acquire this skill").
"""
from collections.abc import Collection
from dataclasses import dataclass

from app.matching.engine import MatchConfig, score_match


@dataclass(frozen=True)
class GapStep:
    skill_id: int
    is_core: bool
    score_gain: float  # percentage points gained by this step
    score_after: float
    tier_after: int


@dataclass(frozen=True)
class GapPlan:
    steps: tuple[GapStep, ...]
    # Fewest steps after which the tier is BETTER than today; None when already tier 1.
    next_tier_after_steps: int | None


def plan_gap_closure(
    core: Collection[int],
    secondary: Collection[int],
    have: Collection[int],
    cfg: MatchConfig,
) -> GapPlan:
    core_ids = frozenset(core)
    secondary_ids = frozenset(secondary) - core_ids
    owned = set(have)  # a copy: the caller's data is never modified
    current = score_match(core_ids, secondary_ids, owned, cfg)

    remaining = {skill_id: True for skill_id in core_ids - owned}
    remaining |= {skill_id: False for skill_id in secondary_ids - owned}

    steps: list[GapStep] = []
    score_now = current.score
    next_tier_after_steps = None
    while remaining:
        best = None
        for skill_id, is_core in remaining.items():
            after = score_match(core_ids, secondary_ids, owned | {skill_id}, cfg)
            # highest score; ties: core before secondary, then the lowest skill id
            key = (after.score, is_core, -skill_id)
            if best is None or key > best[0]:
                best = (key, skill_id, is_core, after)
        _, skill_id, is_core, after = best
        steps.append(GapStep(skill_id, is_core, round(after.score - score_now, 2), after.score, after.tier))
        if next_tier_after_steps is None and after.tier < current.tier:
            next_tier_after_steps = len(steps)
        owned.add(skill_id)
        del remaining[skill_id]
        score_now = after.score
    return GapPlan(tuple(steps), next_tier_after_steps)