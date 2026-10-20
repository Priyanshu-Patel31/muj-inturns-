"""Unit tests for TF-IDF resume vs role similarity. No database."""
from app.resumes.text_match import rank_by_text

ROLES = {
    1: "Machine Learning Intern. Build models with Python and scikit-learn. Data pipelines and statistics.",
    2: "Frontend Intern. Build React components, CSS styling and accessible user interfaces.",
    3: "Backend Intern. Design REST APIs with Flask and SQL databases.",
}
ML_RESUME = (
    "Final year student. Built machine learning models in Python with scikit-learn. "
    "Worked on data pipelines and statistics coursework."
)


def test_the_most_relevant_role_ranks_first_and_explains_why():
    result = rank_by_text(ML_RESUME, ROLES)
    ordered = sorted(result, key=lambda role_id: -result[role_id].similarity)
    assert ordered[0] == 1
    assert result[1].similarity > result[3].similarity >= result[2].similarity >= 0
    assert all(0 <= match.similarity <= 100 for match in result.values())
    assert 0 < len(result[1].top_terms) <= 5
    assert any("machine" in term or "python" in term for term in result[1].top_terms)
    assert result[2].top_terms == ()  # nothing in common with the frontend role


def test_identical_text_scores_one_hundred():
    result = rank_by_text(ROLES[2], ROLES)
    assert result[2].similarity == 100.0


def test_unrelated_resume_scores_zero():
    result = rank_by_text("Gardening, cooking and amateur painting.", ROLES)
    assert {match.similarity for match in result.values()} == {0.0}


def test_symbols_in_language_names_are_not_lost():
    roles = {1: "We need a C++ developer for embedded systems.", 2: "Gardening assistant wanted."}
    result = rank_by_text("Experienced in C++ and C#.", roles)
    assert result[1].similarity > 0
    assert "C++" in result[1].top_terms  # shown with its real spelling, not the internal token


def test_empty_and_degenerate_input_never_raises():
    assert rank_by_text("", ROLES)[1].similarity == 0.0
    assert rank_by_text("   ", ROLES)[1].similarity == 0.0
    assert rank_by_text(ML_RESUME, {}) == {}
    stop_words_only = {1: "the and of to in"}  # empty vocabulary after stop-word removal
    assert rank_by_text(ML_RESUME, stop_words_only)[1].similarity == 0.0


def test_a_single_role_corpus_and_repeat_runs_are_stable():
    one = {7: ROLES[1]}
    first = rank_by_text(ML_RESUME, one)
    assert first[7].similarity > 0
    assert rank_by_text(ML_RESUME, one) == first  # deterministic