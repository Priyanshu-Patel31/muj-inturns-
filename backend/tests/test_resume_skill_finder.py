"""Unit tests for finding skills in resume text. No database."""
from app.resumes.skill_finder import find_skill_mentions

PYTHON, JAVA, SQL, ML, CPP, C, CSHARP, SPRING = range(1, 9)
TERMS = [
    (PYTHON, "Python"),
    (JAVA, "Java"),
    (SQL, "SQL"),
    (ML, "Machine Learning"),
    (ML, "ML"),
    (CPP, "C++"),
    (C, "C"),
    (CSHARP, "C#"),
    (SPRING, "Spring Boot"),
]


def found(text):
    return {m.skill_id: (m.mentions, m.matched_terms) for m in find_skill_mentions(text, TERMS)}


def test_names_and_aliases_are_found_and_merged_per_skill():
    result = found("Python developer. Built ML models and SQL reports. Also used Machine Learning at work.")
    assert result == {
        PYTHON: (1, ("Python",)),
        SQL: (1, ("SQL",)),
        ML: (2, ("ML", "Machine Learning")),  # alias and name merge into one skill
    }


def test_long_terms_ignore_case_but_short_terms_do_not():
    assert found("python and PYTHON and sql")[PYTHON][0] == 2
    assert SQL in found("sql queries")
    assert ML not in found("ml pipelines")  # "ML" is case-sensitive: "ml" could be millilitres
    assert ML in found("ML pipelines")


def test_a_term_must_be_a_whole_token():
    assert found("JavaScript and TypeScript") == {}  # Java is not inside JavaScript
    assert found("MySQL and PostgreSQL") == {}  # SQL is not inside MySQL
    assert found("Python3 scripts") == {}  # a trailing digit makes it a different token


def test_c_family_languages_are_told_apart():
    assert set(found("I know C++ and C#")) == {CPP, CSHARP}  # not C
    assert set(found("Languages: C, C++")) == {C, CPP}
    assert found("learned C.")[C][0] == 1
    assert C not in found("the letter c in lowercase")


def test_multi_word_terms_survive_line_breaks_and_spacing():
    assert SPRING in found("Used Spring\nBoot for services")
    assert SPRING in found("Used spring   boot for services")
    assert ML in found("Machine\nLearning coursework")


def test_most_mentioned_skills_come_first_and_empty_input_is_safe():
    mentions = find_skill_mentions("SQL, Python, Python, Python, SQL", TERMS)
    assert [m.skill_id for m in mentions] == [PYTHON, SQL]
    assert find_skill_mentions("", TERMS) == []
    assert find_skill_mentions("Python", []) == []
    assert find_skill_mentions("Python", [(1, "  ")]) == []