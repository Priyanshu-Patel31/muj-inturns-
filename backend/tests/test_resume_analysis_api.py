"""API tests for resume skill suggestions and resume-to-role similarity, against real MySQL."""
import io

import pytest
from sqlalchemy import event, text

from app.students import skill_service

ME = "/api/students/me"
URL = f"{ME}/resume"
ROLES_URL = "/api/company/roles"
RESUME_TEXT = (
    "Python developer. Built ML models and SQL reports. "
    "Also used Machine Learning at work, with pandas for data analysis."
)


@pytest.fixture
def catalogue(engine):
    with engine.begin() as conn:
        for name in ("Python", "SQL", "Machine Learning", "Pandas", "React"):
            conn.execute(text("INSERT INTO skills (name, category) VALUES (:n, 'Test')"), {"n": name})
        conn.execute(
            text(
                "INSERT INTO skill_aliases (skill_id, alias) "
                "SELECT id, 'ML' FROM skills WHERE name = 'Machine Learning'"
            )
        )
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))  # cascades to students, resumes, roles
        conn.execute(text("DELETE FROM skills WHERE category = 'Test'"))  # aliases cascade


def upload(api, headers, data, filename="resume.pdf"):
    resp = api.put(
        URL,
        data={"file": (io.BytesIO(data), filename)},
        content_type="multipart/form-data",
        headers=headers,
    )
    assert resp.status_code == 200, resp.get_json()


def make_role(api, headers, title, description, skills, **extra):
    body = {
        "title": title,
        "description": description,
        "skills": [{"name": name, "is_core": True} for name in skills],
        **extra,
    }
    resp = api.post(ROLES_URL, json=body, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["role"]["id"]


def skill_names(resp):
    return [skill["name"] for skill in resp.get_json()["skills"]]


def test_skill_suggestions_come_from_the_resume_text(api, make_account, make_pdf, catalogue):
    headers = make_account("student@example.com")
    upload(api, headers, make_pdf([RESUME_TEXT]))
    assert api.put(f"{ME}/skills", json={"skills": ["Python"]}, headers=headers).status_code == 200

    resp = api.get(f"{URL}/skills", headers=headers)
    assert resp.status_code == 200
    summary = [
        (s["skill"]["name"], s["mentions"], s["matched_terms"], s["in_profile"])
        for s in resp.get_json()["suggestions"]
    ]
    assert summary == [
        ("Machine Learning", 2, ["ML", "Machine Learning"], False),  # alias + name merged
        ("Pandas", 1, ["Pandas"], False),  # matched case-insensitively
        ("Python", 1, ["Python"], True),  # already declared
        ("SQL", 1, ["SQL"], False),
    ]
    assert "confirm" in resp.get_json()["note"]


def test_confirming_suggestions_adds_skills_without_replacing_others(
    api, make_account, catalogue, monkeypatch
):
    headers = make_account("student@example.com")
    url = f"{ME}/skills"
    assert api.put(url, json={"skills": ["Python"]}, headers=headers).status_code == 200

    resp = api.post(url, json={"skills": ["ml", "SQL"]}, headers=headers)
    assert resp.status_code == 200
    assert skill_names(resp) == ["Machine Learning", "Python", "SQL"]  # Python kept
    assert all(skill["sources"]["declared"] for skill in resp.get_json()["skills"])
    assert skill_names(api.post(url, json={"skills": ["ml", "SQL"]}, headers=headers)) == skill_names(resp)  # idempotent

    assert api.post(url, json={"skills": ["Rust"]}, headers=headers).status_code == 422
    assert api.post(url, json={"skills": ["ML", "Machine Learning"]}, headers=headers).status_code == 422
    assert api.post(url, json={"skills": ["Pandas"], "extra": 1}, headers=headers).status_code == 422

    monkeypatch.setattr(skill_service, "MAX_DECLARED_SKILLS", 3)
    assert api.post(url, json={"skills": ["Pandas"]}, headers=headers).status_code == 422  # 4th skill
    assert api.post(url, json={"skills": ["Python"]}, headers=headers).status_code == 200  # no new skill
    assert len(api.get(url, headers=headers).get_json()["skills"]) == 3


def test_analysis_routes_need_a_resume_and_a_student_account(api, make_account, catalogue):
    student = make_account("student@example.com")
    company = make_account("hr@acme.example", kind="company")
    for path in (f"{URL}/skills", f"{URL}/similar-roles"):
        assert api.get(path, headers=student).status_code == 404  # nothing uploaded yet
        assert api.get(path, headers=company).status_code == 403
    assert api.post(f"{ME}/skills", json={"skills": []}, headers=company).status_code == 403


def test_roles_are_ranked_by_text_similarity_with_reasons(api, make_account, make_pdf, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    make_role(api, company, "Data Science Intern",
              "Build machine learning models and analyse data with Python.", ["Python", "Machine Learning"])
    make_role(api, company, "Database Intern",
              "Write and tune SQL queries for reporting dashboards.", ["SQL"])
    make_role(api, company, "Frontend Intern",
              "Create responsive React components and style pages with CSS.", ["React"])
    make_role(api, company, "Closed Role", "Machine learning with Python.", ["Python"], is_active=False)
    upload(api, student, make_pdf([RESUME_TEXT]))

    resp = api.get(f"{URL}/similar-roles", headers=student)
    body = resp.get_json()
    assert resp.status_code == 200
    assert [item["role"]["title"] for item in body["items"]] == [
        "Data Science Intern", "Database Intern", "Frontend Intern",
    ]  # the closed role is not listed
    assert body["total"] == 3
    similarities = [item["text_match"]["similarity"] for item in body["items"]]
    assert similarities[0] > similarities[1] > similarities[2] == 0.0
    assert any(term in ("machine learning", "python") for term in body["items"][0]["text_match"]["top_terms"])
    assert body["items"][2]["text_match"]["top_terms"] == []

    page2 = api.get(f"{URL}/similar-roles?per_page=1&page=2", headers=student).get_json()
    assert [item["role"]["title"] for item in page2["items"]] == ["Database Intern"]
    assert api.get(f"{URL}/similar-roles?page=0", headers=student).status_code == 422


def test_similarity_query_count_does_not_grow_with_the_number_of_roles(
    flask_db_app, api, make_account, make_pdf, catalogue
):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    upload(api, student, make_pdf([RESUME_TEXT]))
    app_engine = flask_db_app.extensions["db_engine"]
    counter = {"n": 0}

    def on_execute(*args, **kwargs):
        counter["n"] += 1

    def queries() -> int:
        counter["n"] = 0
        event.listen(app_engine, "before_cursor_execute", on_execute)
        try:
            assert api.get(f"{URL}/similar-roles", headers=student).status_code == 200
        finally:
            event.remove(app_engine, "before_cursor_execute", on_execute)
        return counter["n"]

    make_role(api, company, "Role 0", "Role zero description.", ["Python"])
    with_one = queries()
    for i in range(1, 5):
        make_role(api, company, f"Role {i}", f"Role number {i} description.", ["Python", "SQL"])
    assert queries() == with_one