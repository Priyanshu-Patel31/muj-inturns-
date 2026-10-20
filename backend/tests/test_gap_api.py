"""API tests for the gap report and the demo resource seed, against real MySQL."""
import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.learning.seed import DEMO_RESOURCES, seed_demo_resources
from app.skills.seed import seed_skills

ME = "/api/students/me"
ROLES_URL = "/api/company/roles"
_RESOURCE_SQL = (
    "INSERT INTO learning_resources (skill_id, title, provider, url, estimated_hours, is_demo) "
    "SELECT id, :title, 'Test Provider', :url, 10, 1 FROM skills WHERE name = :skill"
)


@pytest.fixture
def catalogue(engine):
    with engine.begin() as conn:
        for name in ("Python", "SQL", "Machine Learning", "Pandas"):
            conn.execute(text("INSERT INTO skills (name, category) VALUES (:n, 'Test')"), {"n": name})
        conn.execute(text("INSERT INTO courses (code, name, is_demo) VALUES ('TEST-201', 'Databases', 1)"))
        conn.execute(
            text(
                "INSERT INTO course_mappings (course_id, skill_id, topic) "
                "SELECT c.id, s.id, 'Joins' FROM courses c, skills s "
                "WHERE c.code = 'TEST-201' AND s.name = 'SQL'"
            )
        )
        resources = [("SQL", "SQL drills")] + [("Python", f"Py {i}") for i in range(1, 5)]
        for skill, title in resources:
            conn.execute(text(_RESOURCE_SQL), {"skill": skill, "title": title, "url": f"https://example.com/{title}"})
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))
        conn.execute(text("DELETE FROM courses WHERE code LIKE 'TEST-%'"))
        conn.execute(text("DELETE FROM skills WHERE category = 'Test'"))  # resources cascade


def make_role(api, headers, title, core, secondary=(), **extra):
    body = {
        "title": title,
        "description": f"{title} description.",
        "skills": [{"name": n, "is_core": True} for n in core]
        + [{"name": n, "is_core": False} for n in secondary],
        **extra,
    }
    resp = api.post(ROLES_URL, json=body, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["role"]["id"]


def declare(api, headers, *names):
    assert api.put(f"{ME}/skills", json={"skills": list(names)}, headers=headers).status_code == 200


def test_gap_report_orders_steps_by_impact_and_links_suggestions(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    role_id = make_role(api, company, "Backend Intern", ["Python", "SQL"], ["Pandas"])
    declare(api, student, "Python")

    resp = api.get(f"{ME}/matches/{role_id}/gap", headers=student)
    report = resp.get_json()
    assert resp.status_code == 200
    assert report["role"] == {"id": role_id, "title": "Backend Intern", "company": "Acme Pvt Ltd"}
    current = report["current"]
    assert (current["score"], current["cosine"], current["coverage"]) == (63.25, 63.25, 40.0)
    assert (current["tier"], current["tier_label"], current["metric"]) == (3, "Foundation roadmap", "cosine")
    assert report["eligibility"] == {"cgpa": "not_required", "branch": "not_required", "eligible": True}

    steps = report["steps"]
    assert [s["skill"]["name"] for s in steps] == ["SQL", "Pandas"]
    assert [s["order"] for s in steps] == [1, 2]
    assert [s["is_core"] for s in steps] == [True, False]
    assert [s["score_gain"] for s in steps] == [26.19, 10.56]
    assert [s["score_after"] for s in steps] == [89.44, 100.0]
    assert [s["tier_after"] for s in steps] == [2, 1]
    assert report["next_tier"] == {"tier": 2, "after_steps": 1}

    assert [r["title"] for r in steps[0]["resources"]] == ["SQL drills"]
    assert steps[0]["resources"][0]["is_demo"] is True
    assert [(c["code"], c["topic"]) for c in steps[0]["university_courses"]] == [("TEST-201", "Joins")]
    assert steps[1]["resources"] == [] and steps[1]["university_courses"] == []
    assert "DEMO" in report["data_notice"]


def test_suggestions_are_capped_per_skill(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    role_id = make_role(api, company, "Python Intern", ["Python"])
    declare(api, student, "SQL")  # unrelated skill; Python is the gap

    steps = api.get(f"{ME}/matches/{role_id}/gap", headers=student).get_json()["steps"]
    assert [r["title"] for r in steps[0]["resources"]] == ["Py 1", "Py 2", "Py 3"]  # 4 exist


def test_no_gap_means_an_empty_plan(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    role_id = make_role(api, company, "Backend Intern", ["Python", "SQL"])
    declare(api, student, "Python", "SQL")

    report = api.get(f"{ME}/matches/{role_id}/gap", headers=student).get_json()
    assert report["steps"] == []
    assert report["next_tier"] is None
    assert report["data_notice"] is None
    assert (report["current"]["score"], report["current"]["tier"]) == (100.0, 1)


def test_gap_report_access_rules(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    closed = make_role(api, company, "Closed", ["Python"], is_active=False)
    open_role = make_role(api, company, "Open", ["Python"])

    assert api.get(f"{ME}/matches/{closed}/gap", headers=student).status_code == 404
    assert api.get(f"{ME}/matches/999999/gap", headers=student).status_code == 404
    assert api.get(f"{ME}/matches/{open_role}/gap", headers=company).status_code == 403


def test_no_data_notice_when_there_are_no_suggestions(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    role_id = make_role(api, company, "Data Intern", ["Pandas"])  # no resource or course for Pandas
    declare(api, student, "Python")

    report = api.get(f"{ME}/matches/{role_id}/gap", headers=student).get_json()
    assert [s["skill"]["name"] for s in report["steps"]] == ["Pandas"]
    assert report["data_notice"] is None


def test_gap_query_count_does_not_grow_with_missing_skills(flask_db_app, api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    small = make_role(api, company, "Small", ["Python"])
    large = make_role(api, company, "Large", ["Python", "SQL"], ["Pandas"])
    app_engine = flask_db_app.extensions["db_engine"]
    counter = {"n": 0}

    def on_execute(*args, **kwargs):
        counter["n"] += 1

    def queries(role_id: int) -> int:
        counter["n"] = 0
        event.listen(app_engine, "before_cursor_execute", on_execute)
        try:
            assert api.get(f"{ME}/matches/{role_id}/gap", headers=student).status_code == 200
        finally:
            event.remove(app_engine, "before_cursor_execute", on_execute)
        return counter["n"]

    assert queries(small) == queries(large)  # 1 missing skill vs 3


def test_demo_resource_seed_is_idempotent_and_flagged(engine):
    try:
        with Session(engine) as db:
            seed_skills(db)
            db.flush()
            first = seed_demo_resources(db)
            db.commit()
        with Session(engine) as db:
            second = seed_demo_resources(db)
            db.commit()
        assert (first, second) == (len(DEMO_RESOURCES), 0)
        with engine.connect() as conn:
            not_demo = conn.execute(text("SELECT COUNT(*) FROM learning_resources WHERE is_demo = 0")).scalar()
            real_urls = conn.execute(
                text("SELECT COUNT(*) FROM learning_resources WHERE url NOT LIKE 'https://example.com/%'")
            ).scalar()
        assert (not_demo, real_urls) == (0, 0)
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM skills"))  # resources cascade   