"""API tests for recommendations and the match_results snapshot, against real MySQL."""
import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import SQLAlchemyError

from app.matching import service as matching_service

ME = "/api/students/me"
ROLES_URL = "/api/company/roles"
BRANCH = "Computer Science and Engineering (Data Science)"
_MAPPING_SQL = (
    "INSERT INTO course_mappings (course_id, skill_id, topic) "
    "SELECT c.id, s.id, 'Basics' FROM courses c, skills s "
    "WHERE c.code = 'TEST-101' AND s.name = 'Python'"
)


@pytest.fixture
def catalogue(engine):
    with engine.begin() as conn:
        for name in ("Python", "SQL", "Machine Learning", "Pandas"):
            conn.execute(text("INSERT INTO skills (name, category) VALUES (:n, 'Test')"), {"n": name})
        conn.execute(text("INSERT INTO courses (code, name, is_demo) VALUES ('TEST-101', 'Intro', 1)"))
        conn.execute(text(_MAPPING_SQL))
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))  # cascades to students, roles, match_results
        conn.execute(text("DELETE FROM courses WHERE code LIKE 'TEST-%'"))
        conn.execute(text("DELETE FROM skills WHERE category = 'Test'"))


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


def by_title(resp):
    return {item["role"]["title"]: item["match"] for item in resp.get_json()["items"]}


def count_snapshot_writes(app_engine, action) -> int:
    writes = []

    def on_execute(conn, cursor, statement, *rest):
        if "INSERT INTO match_results" in statement:
            writes.append(statement)

    event.listen(app_engine, "before_cursor_execute", on_execute)
    try:
        action()
    finally:
        event.remove(app_engine, "before_cursor_execute", on_execute)
    return len(writes)


def two_roles(api, company):
    make_role(api, company, "Data Science Intern", ["Python", "SQL"], ["Pandas"])
    make_role(api, company, "ML Intern", ["Machine Learning"], ["Python"])


def test_matches_are_ranked_and_show_both_scores(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    two_roles(api, company)
    declare(api, student, "Python", "SQL")

    resp = api.get(f"{ME}/matches", headers=student)
    items = resp.get_json()["items"]
    assert resp.status_code == 200
    assert [i["role"]["title"] for i in items] == ["Data Science Intern", "ML Intern"]
    assert resp.get_json()["total"] == 2

    first = items[0]["match"]
    assert (first["score"], first["cosine"], first["coverage"]) == (89.44, 89.44, 80.0)
    assert first["metric"] == "cosine"
    assert (first["tier"], first["tier_label"]) == (2, "Targeted upskilling")
    assert first["matched_skills"] == {"core": ["Python", "SQL"], "secondary": []}
    assert first["missing_skills"] == {"core": [], "secondary": ["Pandas"]}
    assert first["scoring_version"] == "skills-v1"

    second = items[1]["match"]
    assert (second["score"], second["coverage"], second["tier"]) == (57.74, 33.33, 3)
    assert second["matched_skills"] == {"core": [], "secondary": ["Python"]}
    assert second["missing_skills"] == {"core": ["Machine Learning"], "secondary": []}


def test_course_linked_skills_count_and_are_labelled(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    make_role(api, company, "Backend Intern", ["Python", "SQL"])
    declare(api, student, "SQL")  # Python will come from the completed course
    assert api.put(f"{ME}/courses", json={"courses": [{"code": "TEST-101"}]}, headers=student).status_code == 200

    match = by_title(api.get(f"{ME}/matches", headers=student))["Backend Intern"]
    assert (match["score"], match["tier"]) == (100.0, 1)
    assert match["course_linked_matched"] == ["Python"]  # SQL is declared only


def test_closed_roles_are_hidden_and_detail_works(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    active = make_role(api, company, "Open", ["Python"])
    closed = make_role(api, company, "Closed", ["Python"], is_active=False)
    declare(api, student, "Python")

    assert list(by_title(api.get(f"{ME}/matches", headers=student))) == ["Open"]
    detail = api.get(f"{ME}/matches/{active}", headers=student)
    assert detail.status_code == 200
    assert detail.get_json()["match"]["tier"] == 1
    assert detail.get_json()["role"]["title"] == "Open"
    assert api.get(f"{ME}/matches/{closed}", headers=student).status_code == 404
    assert api.get(f"{ME}/matches/999999", headers=student).status_code == 404


def test_eligibility_is_reported_and_never_changes_the_score(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    make_role(api, company, "Gated", ["Python"], min_cgpa=8.0, required_branch=BRANCH)
    make_role(api, company, "Open", ["Python"])
    declare(api, student, "Python")
    url = f"{ME}/matches"

    unknown = by_title(api.get(url, headers=student))
    assert unknown["Gated"]["eligibility"] == {"cgpa": "unknown", "branch": "unknown", "eligible": True}
    assert unknown["Open"]["eligibility"] == {"cgpa": "not_required", "branch": "not_required", "eligible": True}

    assert api.patch(ME, json={"cgpa": 7.5, "branch": BRANCH}, headers=student).status_code == 200
    gated = by_title(api.get(url, headers=student))["Gated"]
    assert gated["eligibility"] == {"cgpa": "not_met", "branch": "met", "eligible": False}
    assert gated["score"] == 100.0  # still a perfect skill match
    assert list(by_title(api.get(f"{url}?eligible_only=true", headers=student))) == ["Open"]

    assert api.patch(ME, json={"cgpa": 9.0}, headers=student).status_code == 200
    assert len(api.get(f"{url}?eligible_only=true", headers=student).get_json()["items"]) == 2


def test_tier_filter_pagination_and_validation(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    two_roles(api, company)
    declare(api, student, "Python", "SQL")
    url = f"{ME}/matches"

    assert list(by_title(api.get(f"{url}?tier=2", headers=student))) == ["Data Science Intern"]
    assert list(by_title(api.get(f"{url}?tier=3", headers=student))) == ["ML Intern"]
    assert api.get(f"{url}?tier=1", headers=student).get_json()["total"] == 0

    page2 = api.get(f"{url}?per_page=1&page=2", headers=student).get_json()
    assert [i["role"]["title"] for i in page2["items"]] == ["ML Intern"]
    assert page2["total"] == 2

    for query in ("tier=0", "tier=4", "tier=x", "eligible_only=maybe", "page=0", "per_page=51"):
        assert api.get(f"{url}?{query}", headers=student).status_code == 422, query


def test_snapshot_is_written_once_and_refreshed_when_inputs_change(
    flask_db_app, api, make_account, catalogue, engine
):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    two_roles(api, company)
    declare(api, student, "Python", "SQL")
    app_engine = flask_db_app.extensions["db_engine"]
    get_matches = lambda: api.get(f"{ME}/matches", headers=student)  # noqa: E731

    def snapshot():
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT r.title, m.final_score, m.tier FROM match_results m "
                    "JOIN roles r ON r.id = m.role_id ORDER BY r.title"
                )
            ).all()
        return {title: (float(score), tier) for title, score, tier in rows}

    assert count_snapshot_writes(app_engine, get_matches) == 1
    assert snapshot() == {"Data Science Intern": (89.44, 2), "ML Intern": (57.74, 3)}

    assert count_snapshot_writes(app_engine, get_matches) == 0  # nothing changed: no write

    declare(api, student, "Python", "SQL", "Pandas")  # now a perfect fit for the first role
    assert count_snapshot_writes(app_engine, get_matches) == 1
    assert snapshot() == {"Data Science Intern": (100.0, 1), "ML Intern": (57.74, 3)}  # updated, not duplicated


def test_a_failing_snapshot_does_not_break_the_response(
    api, make_account, catalogue, engine, monkeypatch
):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    two_roles(api, company)
    declare(api, student, "Python")

    def boom(*args, **kwargs):
        raise SQLAlchemyError("simulated failure")

    monkeypatch.setattr(matching_service, "mysql_insert", boom)
    resp = api.get(f"{ME}/matches", headers=student)
    assert resp.status_code == 200
    assert resp.get_json()["total"] == 2
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM match_results")).scalar() == 0


def test_match_routes_are_student_only(api, make_account, catalogue):
    company = make_account("hr@acme.example", kind="company")
    assert api.get(f"{ME}/matches", headers=company).status_code == 403
    assert api.get(f"{ME}/matches/1", headers=company).status_code == 403


def test_match_query_count_does_not_grow_with_the_number_of_roles(
    flask_db_app, api, make_account, catalogue
):
    company = make_account("hr@acme.example", kind="company")
    student = make_account("student@example.com")
    declare(api, student, "Python")
    app_engine = flask_db_app.extensions["db_engine"]
    counter = {"n": 0}

    def on_execute(*args, **kwargs):
        counter["n"] += 1

    def queries() -> int:
        counter["n"] = 0
        event.listen(app_engine, "before_cursor_execute", on_execute)
        try:
            assert api.get(f"{ME}/matches", headers=student).status_code == 200
        finally:
            event.remove(app_engine, "before_cursor_execute", on_execute)
        return counter["n"]

    make_role(api, company, "Role 0", ["Python"])
    with_one = queries()
    for i in range(1, 5):
        make_role(api, company, f"Role {i}", ["Python"], ["SQL"])
    with_five = queries()
    assert with_one == with_five    