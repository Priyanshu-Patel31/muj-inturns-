"""API tests for roles and the skill dictionary, against real MySQL."""
import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.roles import service as roles_service
from app.skills.seed import STARTER_SKILLS, seed_skills

ROLES_URL = "/api/company/roles"
SKILL_NAMES = ["Python", "SQL", "Machine Learning", "Pandas"]


@pytest.fixture
def skills(engine):
    """A few dictionary skills for the test, removed afterwards."""
    with engine.begin() as conn:
        for name in SKILL_NAMES:
            conn.execute(
                text("INSERT INTO skills (name, category) VALUES (:n, 'Test')"), {"n": name}
            )
    yield SKILL_NAMES
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))  # cascades to roles and role_skills first
        conn.execute(text("DELETE FROM skills WHERE category = 'Test'"))


def role_payload(**overrides):
    payload = {
        "title": "Data Science Intern",
        "description": "Work on machine learning pipelines using Python and SQL.",
        "location": "Jaipur",
        "stipend_per_month": 15000,
        "duration_weeks": 12,
        "min_cgpa": 7.5,
        "required_branch": "Computer Science and Engineering (Data Science)",
        "is_active": True,
        "skills": [
            {"name": "Python", "is_core": True},
            {"name": "SQL", "is_core": True},
            {"name": "Pandas", "is_core": False},
        ],
    }
    payload.update(overrides)
    return payload


def count(engine, sql, **params):
    with engine.connect() as conn:
        return conn.execute(text(sql), params).scalar()


def test_seed_is_idempotent(engine):
    try:
        with Session(engine) as db:
            first = seed_skills(db)
            db.commit()
        with Session(engine) as db:
            second = seed_skills(db)
            db.commit()
        assert first == len(STARTER_SKILLS)
        assert second == 0
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM skills"))


def test_company_creates_role_with_skills(api, make_account, skills):
    headers = make_account("hr@acme.example", kind="company")
    resp = api.post(ROLES_URL, json=role_payload(), headers=headers)
    role = resp.get_json()["role"]
    assert resp.status_code == 201
    assert role["title"] == "Data Science Intern"
    assert role["min_cgpa"] == 7.5
    assert role["is_active"] is True
    # core skills first, then secondary, each group alphabetical
    assert [(s["name"], s["is_core"]) for s in role["skills"]] == [
        ("Python", True),
        ("SQL", True),
        ("Pandas", False),
    ]
    assert role["company"]["name"] == "Acme Pvt Ltd"
    assert "email" not in role["company"]
    assert "hr@acme.example" not in resp.get_data(as_text=True)


def test_skill_names_are_matched_case_insensitively(api, make_account, skills):
    headers = make_account("hr@acme.example", kind="company")
    body = role_payload(skills=[{"name": "python", "is_core": True}])
    role = api.post(ROLES_URL, json=body, headers=headers).get_json()["role"]
    assert [s["name"] for s in role["skills"]] == ["Python"]  # the dictionary spelling wins


def test_unknown_duplicate_and_missing_core_skills_are_rejected(api, make_account, skills):
    headers = make_account("hr@acme.example", kind="company")

    unknown = api.post(
        ROLES_URL, json=role_payload(skills=[{"name": "Rust", "is_core": True}]), headers=headers
    )
    assert unknown.status_code == 422
    assert "Rust" in unknown.get_json()["error"]["details"][0]["message"]

    bad_skill_lists = [
        [{"name": "Python", "is_core": True}, {"name": "python", "is_core": False}],  # duplicate
        [{"name": "Python", "is_core": False}],  # no core skill
        [],  # empty
    ]
    for skill_list in bad_skill_lists:
        resp = api.post(ROLES_URL, json=role_payload(skills=skill_list), headers=headers)
        assert resp.status_code == 422, skill_list
        fields = {d["field"].split(".")[0] for d in resp.get_json()["error"]["details"]}
        assert "skills" in fields, skill_list


def test_role_validation(api, make_account, skills):
    headers = make_account("hr@acme.example", kind="company")
    cases = [
        ({"title": ""}, "title"),
        ({"description": ""}, "description"),
        ({"stipend_per_month": -1}, "stipend_per_month"),
        ({"stipend_per_month": "5000"}, "stipend_per_month"),
        ({"duration_weeks": 0}, "duration_weeks"),
        ({"duration_weeks": 53}, "duration_weeks"),
        ({"min_cgpa": 11}, "min_cgpa"),
        ({"required_branch": "Nope"}, "required_branch"),
        ({"is_active": "yes"}, "is_active"),
        ({"company_id": 1}, "company_id"),
    ]
    for override, field in cases:
        resp = api.post(ROLES_URL, json=role_payload(**override), headers=headers)
        assert resp.status_code == 422, override
        fields = {d["field"].split(".")[0] for d in resp.get_json()["error"]["details"]}
        assert field in fields, override


def test_company_lists_only_its_own_roles_with_pagination(api, make_account, skills):
    first = make_account("a@example.com", kind="company")
    second = make_account("b@example.com", kind="company")
    for i in range(3):
        api.post(ROLES_URL, json=role_payload(title=f"Role {i}"), headers=first)
    api.post(ROLES_URL, json=role_payload(title="Other"), headers=second)

    page1 = api.get(f"{ROLES_URL}?per_page=2", headers=first).get_json()
    assert page1["total"] == 3
    assert page1["page"] == 1
    assert [r["title"] for r in page1["items"]] == ["Role 2", "Role 1"]  # newest first
    page2 = api.get(f"{ROLES_URL}?per_page=2&page=2", headers=first).get_json()
    assert [r["title"] for r in page2["items"]] == ["Role 0"]
    assert api.get(ROLES_URL, headers=second).get_json()["total"] == 1

    for query in ("page=0", "per_page=0", "per_page=51", "page=abc"):
        assert api.get(f"{ROLES_URL}?{query}", headers=first).status_code == 422, query


def test_put_replaces_role_fields_and_skills(api, make_account, skills, engine):
    headers = make_account("hr@acme.example", kind="company")
    role_id = api.post(ROLES_URL, json=role_payload(), headers=headers).get_json()["role"]["id"]

    body = role_payload(
        title="ML Intern",
        is_active=False,
        skills=[
            {"name": "Machine Learning", "is_core": True},
            {"name": "Python", "is_core": False},  # kept, but no longer core
        ],
    )
    del body["location"]  # PUT replaces the whole role: omitted optionals are cleared
    resp = api.put(f"{ROLES_URL}/{role_id}", json=body, headers=headers)
    role = resp.get_json()["role"]
    assert resp.status_code == 200
    assert role["title"] == "ML Intern"
    assert role["is_active"] is False
    assert role["location"] is None
    assert [(s["name"], s["is_core"]) for s in role["skills"]] == [
        ("Machine Learning", True),
        ("Python", False),
    ]

    stored = api.get(f"{ROLES_URL}/{role_id}", headers=headers).get_json()["role"]
    assert stored["skills"] == role["skills"]
    assert count(engine, "SELECT COUNT(*) FROM role_skills WHERE role_id = :r", r=role_id) == 2


def test_company_cannot_touch_another_companys_role(api, make_account, skills):
    owner = make_account("owner@example.com", kind="company")
    intruder = make_account("intruder@example.com", kind="company")
    role_id = api.post(ROLES_URL, json=role_payload(), headers=owner).get_json()["role"]["id"]
    url = f"{ROLES_URL}/{role_id}"

    assert api.get(url, headers=intruder).status_code == 404
    hijack = role_payload(title="Hijacked")
    assert api.put(url, json=hijack, headers=intruder).status_code == 404
    assert api.delete(url, headers=intruder).status_code == 404
    assert api.get(url, headers=owner).get_json()["role"]["title"] == "Data Science Intern"


def test_delete_removes_the_role_and_its_skill_links(api, make_account, skills, engine):
    headers = make_account("hr@acme.example", kind="company")
    role_id = api.post(ROLES_URL, json=role_payload(), headers=headers).get_json()["role"]["id"]
    assert count(engine, "SELECT COUNT(*) FROM role_skills WHERE role_id = :r", r=role_id) == 3

    assert api.delete(f"{ROLES_URL}/{role_id}", headers=headers).status_code == 204
    assert api.get(f"{ROLES_URL}/{role_id}", headers=headers).status_code == 404
    assert count(engine, "SELECT COUNT(*) FROM role_skills WHERE role_id = :r", r=role_id) == 0
    assert api.delete(f"{ROLES_URL}/{role_id}", headers=headers).status_code == 404


def test_students_see_only_active_roles(api, make_account, skills):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    active_id = api.post(ROLES_URL, json=role_payload(title="Active"), headers=company).get_json()["role"]["id"]
    closed = role_payload(title="Closed", is_active=False)
    closed_id = api.post(ROLES_URL, json=closed, headers=company).get_json()["role"]["id"]

    listing = api.get("/api/roles", headers=student).get_json()
    assert [r["title"] for r in listing["items"]] == ["Active"]
    assert listing["total"] == 1

    one = api.get(f"/api/roles/{active_id}", headers=student)
    assert one.status_code == 200
    assert one.get_json()["role"]["skills"]
    assert api.get(f"/api/roles/{closed_id}", headers=student).status_code == 404
    assert api.get("/api/roles/999999", headers=student).status_code == 404


def test_roles_are_separated_by_account_type(api, make_account, skills):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    assert api.get("/api/roles", headers=company).status_code == 403
    assert api.get(ROLES_URL, headers=student).status_code == 403
    assert api.post(ROLES_URL, json=role_payload(), headers=student).status_code == 403


def test_role_limit_is_enforced(api, make_account, skills, monkeypatch):
    monkeypatch.setattr(roles_service, "MAX_ROLES_PER_COMPANY", 2)
    headers = make_account("hr@acme.example", kind="company")
    for _ in range(2):
        assert api.post(ROLES_URL, json=role_payload(), headers=headers).status_code == 201
    assert api.post(ROLES_URL, json=role_payload(), headers=headers).status_code == 409


def test_skills_endpoint_lists_the_dictionary(api, make_account, skills):
    for headers in (make_account("s@example.com"), make_account("c@example.com", kind="company")):
        resp = api.get("/api/skills", headers=headers)
        assert resp.status_code == 200
        names = [s["name"] for s in resp.get_json()["skills"]]
        assert names == sorted(SKILL_NAMES)


def test_listing_roles_does_not_issue_one_query_per_role(flask_db_app, api, make_account, skills):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    engine = flask_db_app.extensions["db_engine"]
    counter = {"n": 0}

    def on_execute(*args, **kwargs):
        counter["n"] += 1

    def queries_for_listing() -> int:
        counter["n"] = 0
        event.listen(engine, "before_cursor_execute", on_execute)
        try:
            assert api.get("/api/roles", headers=student).status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", on_execute)
        return counter["n"]

    api.post(ROLES_URL, json=role_payload(), headers=company)
    with_one_role = queries_for_listing()
    for _ in range(4):
        api.post(ROLES_URL, json=role_payload(), headers=company)
    with_five_roles = queries_for_listing()

    assert with_one_role == with_five_roles