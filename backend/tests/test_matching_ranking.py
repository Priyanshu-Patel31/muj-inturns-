"""Unit tests for the ranking score. No database."""
import pytest

from app.matching.engine import MatchConfig
from app.matching.ranking import backed_percent, combine, normalise_text

CFG = MatchConfig()


def test_backed_percent_counts_only_required_skills_by_weight():
    # core {1,2} weigh 2 each, secondary {3} weighs 1: total 5
    assert backed_percent({1, 2}, {3}, {1, 3, 99}, CFG) == 60.0  # (2 + 1) / 5; skill 99 is not required
    assert backed_percent({1, 2}, {3}, {1, 2, 3}, CFG) == 100.0
    assert backed_percent({1, 2}, {3}, set(), CFG) == 0.0
    assert backed_percent(set(), set(), {1}, CFG) == 0.0  # a role with no skills: no division by zero


def test_a_skill_listed_as_core_and_secondary_counts_once_as_core():
    assert backed_percent({1}, {1, 2}, {1}, CFG) == 66.67  # 2 / (2 + 1)


def test_text_is_normalised_against_the_saturation_point():
    assert normalise_text(0.0, CFG) == 0.0
    assert normalise_text(20.0, CFG) == 50.0
    assert normalise_text(40.0, CFG) == 100.0
    assert normalise_text(95.0, CFG) == 100.0  # capped
    assert normalise_text(-3.0, CFG) == 0.0
    assert normalise_text(10.0, MatchConfig(text_saturation=20.0)) == 50.0


def test_ranking_is_a_weighted_average_of_the_four_components():
    ranking = combine(80.0, 20.0, 60.0, 40.0, CFG)
    # 0.7*80 + 0.1*50 (text 20 -> 50) + 0.1*60 + 0.1*40 = 56 + 5 + 6 + 4
    assert ranking.score == 71.0
    assert (ranking.skill, ranking.text, ranking.courses, ranking.projects) == (80.0, 50.0, 60.0, 40.0)
    assert combine(100.0, 40.0, 100.0, 100.0, CFG).score == 100.0
    assert combine(0.0, 0.0, 0.0, 0.0, CFG).score == 0.0


def test_without_a_resume_the_text_weight_is_left_out_not_counted_as_zero():
    ranking = combine(80.0, None, 60.0, 40.0, CFG)
    assert ranking.text is None
    assert ranking.score == 73.33  # (56 + 6 + 4) / 0.9
    with_empty_text = combine(80.0, 0.0, 60.0, 40.0, CFG)
    assert with_empty_text.score == 66.0  # a resume with NO overlap does lower the score
    assert ranking.score > with_empty_text.score


def test_more_text_similarity_never_lowers_the_score_and_ties_break_toward_text():
    scores = [combine(70.0, sim, 0.0, 0.0, CFG).score for sim in (0.0, 5.0, 20.0, 40.0, 80.0)]
    assert scores == sorted(scores)
    assert combine(70.0, 30.0, 0.0, 0.0, CFG).score > combine(70.0, 10.0, 0.0, 0.0, CFG).score


def test_weights_are_configurable_and_skill_only_weights_reproduce_the_skill_score():
    skill_only = MatchConfig(weight_skill=1.0, weight_text=0.0, weight_courses=0.0, weight_projects=0.0)
    assert combine(80.0, 20.0, 60.0, 40.0, skill_only).score == 80.0
    assert combine(80.0, None, 60.0, 40.0, skill_only).score == 80.0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"weight_skill": 0},
        {"weight_text": -0.1},
        {"weight_courses": -1},
        {"weight_projects": -1},
        {"text_saturation": 0},
        {"text_saturation": 101},
    ],
)
def test_invalid_ranking_settings_are_rejected(kwargs):
    with pytest.raises(ValueError):
        MatchConfig(**kwargs)


def test_config_declares_every_matching_setting_with_the_documented_defaults():
    from app.config import Config

    settings = {name: getattr(Config, name) for name in dir(Config) if name.startswith("MATCH_")}
    assert MatchConfig.from_mapping(settings) == CFG