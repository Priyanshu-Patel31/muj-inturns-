"""Unit tests for gap planning. No database."""
from app.matching.engine import MatchConfig, score_match
from app.matching.gap import plan_gap_closure

CFG = MatchConfig()


def plan(core, secondary, have, cfg=CFG):
    return plan_gap_closure(core, secondary, have, cfg)


def test_no_gap_means_no_steps():
    result = plan({1, 2}, {3}, {1, 2, 3, 9})
    assert result.steps == ()
    assert result.next_tier_after_steps is None


def test_core_skills_come_first_and_numbers_come_from_the_engine():
    result = plan({1}, {2}, set())
    assert [(s.skill_id, s.is_core) for s in result.steps] == [(1, True), (2, False)]
    assert [(s.score_gain, s.score_after, s.tier_after) for s in result.steps] == [
        (81.65, 81.65, 2),
        (18.35, 100.0, 1),
    ]
    assert result.next_tier_after_steps == 1  # tier 3 today, tier 2 after the first step


def test_ties_break_by_lowest_skill_id():
    assert [s.skill_id for s in plan({5, 3}, set(), set()).steps] == [3, 5]


def test_next_tier_is_the_first_step_that_improves_the_tier():
    result = plan({1, 2, 3, 4}, set(), {1, 2})  # cosine 70.71 today: tier 2
    assert [s.score_after for s in result.steps] == [86.6, 100.0]
    assert [s.tier_after for s in result.steps] == [2, 1]
    assert result.next_tier_after_steps == 2


def test_gains_add_up_and_scores_never_decrease():
    core, secondary, have = {1, 2}, {3, 4, 5}, {1}
    result = plan(core, secondary, have)
    scores = [s.score_after for s in result.steps]
    assert scores == sorted(scores)
    today = score_match(core, secondary, have, CFG).score
    assert abs(today + sum(s.score_gain for s in result.steps) - scores[-1]) <= 0.05


def test_plan_works_with_the_coverage_metric_and_leaves_inputs_alone():
    core, have = {1, 2}, set()
    result = plan(core, set(), have, MatchConfig(primary_metric="coverage"))
    assert [(s.score_after, s.tier_after) for s in result.steps] == [(50.0, 3), (100.0, 1)]
    assert result.next_tier_after_steps == 2
    assert core == {1, 2} and have == set()