"""Unit tests for the scoring maths. No database: these run in milliseconds."""
from decimal import Decimal
from math import isclose, sqrt

import pytest

from app import create_app
from app.matching.engine import MatchConfig, eligibility, score_match, tier_for

CFG = MatchConfig()


def score(core, secondary, student, cfg=CFG):
    return score_match(core, secondary, student, cfg)


def test_perfect_match():
    out = score({1, 2}, {3}, {1, 2, 3})
    assert (out.cosine, out.coverage, out.score, out.tier) == (100.0, 100.0, 100.0, 1)
    assert out.missing_core == frozenset()
    assert out.missing_secondary == frozenset()


def test_cosine_is_the_square_root_of_coverage_when_extras_are_ignored():
    cases = [
        ({1, 2}, {3, 4}, {1, 3}),
        ({1}, {2, 3, 4}, {2}),
        ({1, 2, 3}, set(), {1, 2}),
        ({1, 2}, {3}, {1, 2, 3, 9, 10, 11}),
    ]
    for core, secondary, student in cases:
        out = score(core, secondary, student)
        assert isclose(out.cosine, sqrt(out.coverage / 100) * 100, abs_tol=0.02), (core, secondary, student)


def test_cosine_inflates_low_coverage_which_is_documented():
    role = {1, 2, 3, 4}
    expected = {
        frozenset({1}): (25.0, 50.0),
        frozenset({1, 2}): (50.0, 70.71),
        frozenset({1, 2, 3}): (75.0, 86.6),
        frozenset({1, 2, 3, 4}): (100.0, 100.0),
    }
    for student, (coverage, cosine) in expected.items():
        out = score(role, set(), student)
        assert (out.coverage, out.cosine) == (coverage, cosine)


def test_extra_skills_do_not_lower_the_score_unless_weighted():
    base = score({1, 2}, set(), {1, 2})
    with_extras = score({1, 2}, set(), {1, 2, 3, 4, 5, 6})
    assert base.cosine == with_extras.cosine == 100.0
    assert with_extras.extra_count == 4

    penalised = score({1, 2}, set(), {1, 2, 3, 4, 5, 6}, MatchConfig(extra_skill_weight=1.0))
    assert penalised.cosine == 70.71  # the "pure cosine" effect we avoid by default
    assert penalised.coverage == 100.0


def test_degenerate_inputs_score_zero_without_errors():
    for core, secondary, student in [({1}, set(), set()), ({1}, {2}, {9}), (set(), set(), {1}), (set(), set(), set())]:
        out = score(core, secondary, student)
        assert (out.cosine, out.coverage, out.score, out.tier) == (0.0, 0.0, 0.0, 3)


def test_tier_boundaries():
    assert [tier_for(s, CFG) for s in (100.0, 90.0, 89.99, 70.0, 69.99, 0.0)] == [1, 1, 2, 2, 3, 3]
    custom = MatchConfig(tier1_min=80.0, tier2_min=50.0)
    assert [tier_for(s, custom) for s in (80.0, 79.99, 50.0, 49.99)] == [1, 2, 2, 3]


def test_coverage_can_be_the_primary_metric_and_shifts_tiers():
    inputs = ({1, 2}, {3, 4}, {1, 3})  # coverage 50%, cosine 70.71%
    by_cosine = score(*inputs)
    by_coverage = score(*inputs, MatchConfig(primary_metric="coverage"))
    assert by_cosine.tier == 2
    assert by_coverage.score == by_coverage.coverage == 50.0
    assert by_coverage.cosine == 70.71  # still reported
    assert by_coverage.tier == 3


def test_core_skills_weigh_more_than_secondary():
    core_only = score({1}, {2}, {1})
    secondary_only = score({1}, {2}, {2})
    assert (core_only.cosine, core_only.coverage) == (81.65, 66.67)
    assert (secondary_only.cosine, secondary_only.coverage) == (57.74, 33.33)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"primary_metric": "jaccard"},
        {"core_weight": 0},
        {"secondary_weight": -1},
        {"extra_skill_weight": -0.1},
        {"tier1_min": 70.0, "tier2_min": 70.0},
        {"tier1_min": 101.0},
        {"tier2_min": 0},
        {"scoring_version": ""},
    ],
)
def test_invalid_config_is_rejected(kwargs):
    with pytest.raises(ValueError):
        MatchConfig(**kwargs)


def test_engine_matches_scikit_learn_cosine():
    np = pytest.importorskip("numpy")
    pairwise = pytest.importorskip("sklearn.metrics.pairwise")
    cases = [
        ({1, 2}, {3, 4}, {1, 3}),
        ({1}, {2, 3, 4}, {2, 9}),
        ({1, 2, 3}, set(), {1, 2, 3, 4, 5}),
        ({1, 2}, {3}, {7, 8}),
        ({1, 2, 3, 4}, {5, 6}, {1, 2, 3, 4, 5, 6, 7}),
    ]
    configs = [
        MatchConfig(),
        MatchConfig(extra_skill_weight=1.0),
        MatchConfig(core_weight=3.0, extra_skill_weight=0.5),
    ]
    for cfg in configs:
        for core, secondary, student in cases:
            out = score_match(core, secondary, student, cfg)
            dims = sorted(core | secondary | student)

            def weight(i):
                if i in core:
                    return cfg.core_weight
                return cfg.secondary_weight if i in secondary else cfg.extra_skill_weight

            required = core | secondary
            role_vec = np.array([[sqrt(weight(i)) if i in required else 0.0 for i in dims]])
            student_vec = np.array([[sqrt(weight(i)) if i in student else 0.0 for i in dims]])
            expected = float(pairwise.cosine_similarity(role_vec, student_vec)[0][0]) * 100
            assert abs(out.cosine - expected) <= 0.005 + 1e-9, (cfg, core, secondary, student)


def test_eligibility_statuses():
    assert eligibility(min_cgpa=None, required_branch=None, cgpa=None, branch=None) == {
        "cgpa": "not_required", "branch": "not_required", "eligible": True,
    }
    assert eligibility(min_cgpa=Decimal("8.00"), required_branch="CSE", cgpa=None, branch=None) == {
        "cgpa": "unknown", "branch": "unknown", "eligible": True,
    }
    assert eligibility(min_cgpa=Decimal("8.00"), required_branch="CSE", cgpa=Decimal("8.00"), branch="CSE") == {
        "cgpa": "met", "branch": "met", "eligible": True,
    }
    assert eligibility(min_cgpa=Decimal("8.00"), required_branch="CSE", cgpa=Decimal("7.99"), branch="ECE") == {
        "cgpa": "not_met", "branch": "not_met", "eligible": False,
    }


def test_create_app_rejects_invalid_matching_config():
    with pytest.raises(RuntimeError, match="matching configuration"):
        create_app("testing", DATABASE_URL="mysql+pymysql://u:p@127.0.0.1:1/x", MATCH_TIER2_MIN=95.0)