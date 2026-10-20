"""Skill aliases, course catalogue, and a student's skills with their sources (real MySQL)."""
import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.courses.seed import DEMO_COURSES, seed_demo_courses
from app.skills.seed import STARTER_ALIASES, seed_aliases, seed_skills

ME = "/api/students/me"
ROLES_URL = "/api/company/roles"

_MAPPING_SQL = (
    "INSERT INTO course_mappings (course_id, skill_id, topic) "
    "SELECT c.id, s.id, :topic FROM courses c, skills s "
    "WHERE c.code = :code AND s.name = :skill"
)


@pytest.fixture
def catalogue(engine):
    """3 skills (+ alias ML), 2 courses, 2 mappings; removed afterwards, children first."""
    with engine.begin() as conn:
        for name in ("Python", "SQL", "Machine Learning"):
            conn.execute(text("INSERT INTO skills (name, category) VALUES (:n, 'Test')"), {"n": name})
        conn.execute(
            text(
                "INSERT INTO skill_aliases (skill_id, alias) "
                "SELECT id, 'ML' FROM skills WHERE name = 'Machine Learning'"
            )
        )
        conn.execute(
            text(
                "INSERT INTO courses (code, name, is_demo) VALUES "
                "('TEST-101', 'Intro to Python', 1), ('TEST-201', 'Databases', 1)"
            )
        )
        conn.execute(text(_MAPPING_SQL), {"code": "TEST-101", "skill": "Python", "topic": "Basics"})
        conn.execute(text(_MAPPING_SQL), {"code": "TEST-201", "skill": "SQL", "topic": "Joins"})
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))  # cascades to students, roles, evidence links
        conn.execute(text("DELETE FROM courses WHERE code LIKE 'TEST-%'"))
        conn.execute(text("DELETE FROM skills WHERE category = 'Test'"))  # aliases cascade


def names(skills):
    return [skill["name"] for skill in skills]


def test_aliases_resolve_in_roles(api, make_account, catalogue):
    headers = make_account("hr@acme.example", kind="company")
    body = {
        "title": "ML Intern",
        "description": "Machine learning work.",
        "skills": [{"name": "ml", "is_core": True}, {"name": "Python", "is_core": False}],
    }
    resp = api.post(ROLES_URL, json=body, headers=headers)
    assert resp.status_code == 201
    assert names(resp.get_json()["role"]["skills"]) == ["Machine Learning", "Python"]

    body["skills"] = [{"name": "ML", "is_core": True}, {"name": "Machine Learning", "is_core": False}]
    dup = api.post(ROLES_URL, json=body, headers=headers)
    assert dup.status_code == 422
    assert "same skill" in dup.get_json()["error"]["details"][0]["message"]


def test_course_catalogue(api, make_account, catalogue):
    resp = api.get("/api/courses", headers=make_account("student@example.com"))
    courses = resp.get_json()["courses"]
    assert resp.status_code == 200
    assert [c["code"] for c in courses] == ["TEST-101", "TEST-201"]
    assert all(c["is_demo"] is True for c in courses)
    assert courses[0]["topics"] == [{"topic": "Basics", "skill": "Python"}]


def test_skills_endpoint_lists_aliases(api, make_account, catalogue):
    resp = api.get("/api/skills", headers=make_account("student@example.com"))
    by_name = {s["name"]: s for s in resp.get_json()["skills"]}
    assert by_name["Machine Learning"]["aliases"] == ["ML"]
    assert by_name["Python"]["aliases"] == []


def test_student_declares_skills(api, make_account, catalogue):
    headers = make_account("student@example.com")
    url = f"{ME}/skills"
    assert api.get(url, headers=headers).get_json()["skills"] == []

    resp = api.put(url, json={"skills": ["python", "ML"]}, headers=headers)
    skills = resp.get_json()["skills"]
    assert resp.status_code == 200
    assert names(skills) == ["Machine Learning", "Python"]
    assert all(s["sources"]["declared"] for s in skills)

    api.put(url, json={"skills": ["Python", "SQL"]}, headers=headers)  # replace
    assert names(api.get(url, headers=headers).get_json()["skills"]) == ["Python", "SQL"]

    assert api.put(url, json={"skills": []}, headers=headers).get_json()["skills"] == []


def test_declared_skill_validation(api, make_account, catalogue):
    headers = make_account("student@example.com")
    url = f"{ME}/skills"

    unknown = api.put(url, json={"skills": ["Rust"]}, headers=headers)
    assert unknown.status_code == 422
    assert "Rust" in unknown.get_json()["error"]["details"][0]["message"]

    bad_bodies = [
        {"skills": ["Python", "python"]},
        {"skills": ["ML", "Machine Learning"]},
        {"skills": "Python"},
        {"skills": [""]},
        {"skills": ["Python"], "student_id": 1},
        {"skills": [f"Skill{i}" for i in range(51)]},
    ]
    for body in bad_bodies:
        assert api.put(url, json=body, headers=headers).status_code == 422, body


def test_student_skill_routes_are_student_only(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    assert api.get(f"{ME}/skills", headers=company).status_code == 403
    assert api.get(f"{ME}/courses", headers=company).status_code == 403
    assert api.put(f"{ME}/skills", json={"skills": []}, headers=company).status_code == 403
    assert api.get("/api/courses", headers=company).status_code == 200  # catalogue is for everyone


def test_completed_courses_drive_course_linked_skills(api, make_account, catalogue):
    headers = make_account("student@example.com")

    resp = api.put(f"{ME}/courses", json={"courses": [{"code": "test-101", "grade": "A"}]}, headers=headers)
    assert resp.status_code == 200
    assert [(c["code"], c["grade"]) for c in resp.get_json()["courses"]] == [("TEST-101", "A")]

    skills = api.get(f"{ME}/skills", headers=headers).get_json()["skills"]
    assert names(skills) == ["Python"]
    assert skills[0]["sources"]["declared"] is False
    assert skills[0]["sources"]["courses"] == [
        {"code": "TEST-101", "name": "Intro to Python", "topic": "Basics"}
    ]

    # declaring the same skill merges into ONE entry with both sources
    api.put(f"{ME}/skills", json={"skills": ["Python"]}, headers=headers)
    merged = api.get(f"{ME}/skills", headers=headers).get_json()["skills"]
    assert len(merged) == 1
    assert merged[0]["sources"]["declared"] is True
    assert merged[0]["sources"]["courses"]

    # replace the set: TEST-101 dropped, TEST-201 added with no grade
    api.put(f"{ME}/courses", json={"courses": [{"code": "TEST-201"}]}, headers=headers)
    after = api.get(f"{ME}/skills", headers=headers).get_json()["skills"]
    assert names(after) == ["Python", "SQL"]
    assert after[0]["sources"]["courses"] == []  # only declared now

    # a kept course may change its grade
    api.put(f"{ME}/courses", json={"courses": [{"code": "TEST-201", "grade": "B"}]}, headers=headers)
    courses = api.get(f"{ME}/courses", headers=headers).get_json()["courses"]
    assert [(c["code"], c["grade"]) for c in courses] == [("TEST-201", "B")]

    assert api.put(f"{ME}/courses", json={"courses": []}, headers=headers).get_json()["courses"] == []


def test_completed_course_validation(api, make_account, catalogue):
    headers = make_account("student@example.com")
    url = f"{ME}/courses"

    unknown = api.put(url, json={"courses": [{"code": "NOPE-1"}]}, headers=headers)
    assert unknown.status_code == 422
    assert "NOPE-1" in unknown.get_json()["error"]["details"][0]["message"]

    bad_bodies = [
        {"courses": [{"code": "TEST-101"}, {"code": "test-101"}]},  # duplicate
        {"courses": [{"code": "TEST-101", "grade": "Z"}]},
        {"courses": [{"code": "TEST-101", "grade": "F"}]},  # failed is not completed
        {"courses": [{"code": "TEST-101", "extra": 1}]},
        {"courses": "TEST-101"},
    ]
    for body in bad_bodies:
        assert api.put(url, json=body, headers=headers).status_code == 422, body


def test_project_and_certification_skills(api, make_account, catalogue, engine):
    owner = make_account("a@example.com")
    other = make_account("b@example.com")
    project = api.post(
        f"{ME}/projects", json={"title": "Sales dashboard", "description": "SQL reports."}, headers=owner
    ).get_json()["project"]["id"]
    cert = api.post(
        f"{ME}/certifications", json={"name": "DB Certificate"}, headers=owner
    ).get_json()["certification"]["id"]

    resp = api.put(f"{ME}/projects/{project}/skills", json={"skills": ["SQL", "ml"]}, headers=owner)
    assert resp.status_code == 200
    assert names(resp.get_json()["skills"]) == ["Machine Learning", "SQL"]
    cert_resp = api.put(f"{ME}/certifications/{cert}/skills", json={"skills": ["Python"]}, headers=owner)
    assert cert_resp.status_code == 200

    by_name = {s["name"]: s for s in api.get(f"{ME}/skills", headers=owner).get_json()["skills"]}
    assert by_name["SQL"]["sources"]["projects"] == ["Sales dashboard"]
    assert by_name["SQL"]["sources"]["declared"] is False
    assert by_name["Python"]["sources"]["certifications"] == ["DB Certificate"]

    # another student cannot touch them, and sees nothing of them
    assert api.put(f"{ME}/projects/{project}/skills", json={"skills": ["SQL"]}, headers=other).status_code == 404
    assert api.put(f"{ME}/certifications/{cert}/skills", json={"skills": ["SQL"]}, headers=other).status_code == 404
    assert api.get(f"{ME}/skills", headers=other).get_json()["skills"] == []

    bad = api.put(f"{ME}/projects/{project}/skills", json={"skills": ["Rust"]}, headers=owner)
    assert bad.status_code == 422

    # replacing with [] clears; deleting a project removes its links
    api.put(f"{ME}/projects/{project}/skills", json={"skills": []}, headers=owner)
    assert "SQL" not in names(api.get(f"{ME}/skills", headers=owner).get_json()["skills"])
    api.put(f"{ME}/projects/{project}/skills", json={"skills": ["SQL"]}, headers=owner)
    assert api.delete(f"{ME}/projects/{project}", headers=owner).status_code == 204
    with engine.connect() as conn:
        left = conn.execute(
            text("SELECT COUNT(*) FROM project_skills WHERE project_id = :p"), {"p": project}
        ).scalar()
    assert left == 0


def test_demo_seed_is_idempotent_and_consistent(engine):
    try:
        with Session(engine) as db:
            seed_skills(db)
            db.flush()
            first = (seed_aliases(db), *seed_demo_courses(db))
            db.commit()
        with Session(engine) as db:
            second = (seed_aliases(db), *seed_demo_courses(db))
            db.commit()

        expected_mappings = sum(len(course[2]) for course in DEMO_COURSES)
        assert first == (len(STARTER_ALIASES), len(DEMO_COURSES), expected_mappings)
        assert second == (0, 0, 0)

        with engine.connect() as conn:
            non_demo = conn.execute(text("SELECT COUNT(*) FROM courses WHERE is_demo = 0")).scalar()
            clashes = conn.execute(
                text("SELECT COUNT(*) FROM skill_aliases a JOIN skills s ON s.name = a.alias")
            ).scalar()
        assert non_demo == 0  # everything seeded is flagged as demo data
        assert clashes == 0  # no alias equals a skill name
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM courses"))
            conn.execute(text("DELETE FROM skills"))


def test_course_catalogue_query_count_is_constant(flask_db_app, api, make_account, catalogue, engine):
    headers = make_account("student@example.com")
    app_engine = flask_db_app.extensions["db_engine"]
    counter = {"n": 0}

    def on_execute(*args, **kwargs):
        counter["n"] += 1

    def queries() -> int:
        counter["n"] = 0
        event.listen(app_engine, "before_cursor_execute", on_execute)
        try:
            assert api.get("/api/courses", headers=headers).status_code == 200
        finally:
            event.remove(app_engine, "before_cursor_execute", on_execute)
        return counter["n"]

    before = queries()
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO courses (code, name, is_demo) VALUES ('TEST-301', 'More', 1)"))
        conn.execute(text(_MAPPING_SQL), {"code": "TEST-301", "skill": "Python", "topic": "Extra"})
        conn.execute(text(_MAPPING_SQL), {"code": "TEST-301", "skill": "SQL", "topic": "Extra 2"})
    assert queries() == before