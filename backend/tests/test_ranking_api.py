"""API tests for the ranking score on the match endpoints, against real MySQL."""
import io

import pytest
from sqlalchemy import text

ME = "/api/students/me"
ROLES_URL = "/api/company/roles"
TEXT_SATURATION = 40.0  # the default MATCH_TEXT_SATURATION
RESUME_TEXT = (
    "Python developer. Built ML models and SQL reports. "
    "Also used Machine Learning at work, with pandas for data analysis."
)


@pytest.fixture
def catalogue(engine):
    with engine.begin() as conn:
        for name in ("Python", "SQL", "Machine Learning", "Pandas", "React"):
            conn.execute(text("INSERT INTO skills (name, category) VALUES (:n, 'Test')"), {"n": name})
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))  # cascades to students, resumes, roles, snapshots
        conn.execute(text("DELETE FROM skills WHERE category = 'Test'"))


def upload(api, headers, data):
    resp = api.put(
        f"{ME}/resume",
        data={"file": (io.BytesIO(data), "resume.pdf")},
        content_type="multipart/form-data",
        headers=headers,
    )
    assert resp.status_code == 200, resp.get_json()


def make_role(api, headers, title, description, skills):
    body = {
        "title": title,
        "description": description,
        "skills": [{"name": name, "is_core": True} for name in skills],
    }
    resp = api.post(ROLES_URL, json=body, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["role"]["id"]


def declare(api, headers, *names):
    resp = api.put(f"{ME}/skills", json={"skills": list(names)}, headers=headers)
    assert resp.status_code == 200, resp.get_json()


def three_roles(api, company):
    return {
        "ds": make_role(api, company, "Data Science Intern",
                        "Build machine learning models and analyse data with Python.",
                        ["Python", "Machine Learning"]),
        "db": make_role(api, company, "Database Intern",
                        "Write and tune SQL queries for reporting dashboards.", ["SQL"]),
        "fe": make_role(api, company, "Frontend Intern",
                        "Create responsive React components and style pages with CSS.", ["React"]),
    }


def match_of(api, headers, role_id):
    resp = api.get(f"{ME}/matches/{role_id}", headers=headers)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["match"]


def weighted_average(ranking):
    weights, parts = ranking["weights"], ranking["components"]
    used = [name for name in weights if parts[name] is not None]
    return sum(weights[name] * parts[name] for name in used) / sum(weights[name] for name in used)


def test_without_a_resume_there_is_no_text_component(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    ids = three_roles(api, company)
    declare(api, student, "Python")

    match = match_of(api, student, ids["ds"])
    ranking = match["ranking"]
    assert (match["tier"], match["score"]) == (2, 70.71)  # Python is half of the role's skills
    assert ranking["has_resume"] is False
    assert ranking["components"]["text"] is None
    assert ranking["text_similarity"] is None and ranking["top_terms"] == []
    assert ranking["components"]["skill"] == 70.71
    assert ranking["components"]["courses"] == ranking["components"]["projects"] == 0.0
    # 0.7 * 70.71 / (0.7 + 0.1 + 0.1): the text weight is left out, not counted as zero
    assert ranking["score"] == pytest.approx(weighted_average(ranking), abs=0.01)
    assert ranking["score"] == pytest.approx(0.7 * 70.71 / 0.9, abs=0.01)


def test_a_resume_changes_the_ranking_but_never_the_skill_score_or_tier(api, make_account, make_pdf, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    ids = three_roles(api, company)
    declare(api, student, "Python")
    before = match_of(api, student, ids["ds"])

    upload(api, student, make_pdf([RESUME_TEXT]))
    after = match_of(api, student, ids["ds"])

    for key in ("score", "cosine", "coverage", "tier", "tier_label"):
        assert after[key] == before[key], key
    ranking = after["ranking"]
    assert ranking["has_resume"] is True
    assert ranking["text_similarity"] > 0
    assert ranking["top_terms"]
    expected_text = min(ranking["text_similarity"] / TEXT_SATURATION, 1.0) * 100
    assert ranking["components"]["text"] == pytest.approx(expected_text, abs=0.01)
    assert ranking["score"] == pytest.approx(weighted_average(ranking), abs=0.01)
    assert ranking["score"] != before["ranking"]["score"]


def test_text_similarity_orders_roles_when_skill_scores_tie(api, make_account, make_pdf, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    three_roles(api, company)
    declare(api, student, "Pandas")  # none of the roles asks for it: every skill score is 0
    titles = lambda: [  # noqa: E731
        item["role"]["title"] for item in api.get(f"{ME}/matches", headers=student).get_json()["items"]
    ]

    assert titles() == ["Frontend Intern", "Database Intern", "Data Science Intern"]  # all tied: newest first
    upload(api, student, make_pdf([RESUME_TEXT]))
    body = api.get(f"{ME}/matches", headers=student).get_json()
    assert [item["role"]["title"] for item in body["items"]] == [
        "Data Science Intern", "Database Intern", "Frontend Intern",
    ]
    assert {item["match"]["tier"] for item in body["items"]} == {3}  # text never lifts a tier
    scores = [item["match"]["ranking"]["score"] for item in body["items"]]
    assert scores[0] > scores[1] > scores[2] == 0.0


def test_detail_and_list_agree_and_match_the_similar_roles_endpoint(api, make_account, make_pdf, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    ids = three_roles(api, company)
    declare(api, student, "Python", "SQL")
    upload(api, student, make_pdf([RESUME_TEXT]))

    listing = api.get(f"{ME}/matches", headers=student).get_json()["items"]
    similar = api.get(f"{ME}/resume/similar-roles", headers=student).get_json()["items"]
    similarity = {item["role"]["id"]: item["text_match"]["similarity"] for item in similar}
    assert {item["role"]["id"] for item in listing} == set(ids.values())
    for item in listing:
        role_id = item["role"]["id"]
        assert match_of(api, student, role_id)["ranking"] == item["match"]["ranking"]  # one corpus, one answer
        assert item["match"]["ranking"]["text_similarity"] == similarity[role_id]