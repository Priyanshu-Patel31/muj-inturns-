"""API tests for the student module, against real MySQL."""
import re

import pytest
from sqlalchemy import inspect, text

from app.students import service

PASSWORD = "correct-horse-battery"
PROFILE_URL = "/api/students/me"
CERTS_URL = "/api/students/me/certifications"
PROJECTS_URL = "/api/students/me/projects"

FULL_PROFILE = {
    "program": "B.Tech",
    "branch": "Computer Science and Engineering (Data Science)",
    "cgpa": 8.5,
    "academic_year": 3,
    "preferred_location": "Jaipur",
}


@pytest.fixture
def api(flask_db_app, engine):
    yield flask_db_app.test_client()
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))  # cascades to students and their items


def signup(api, email="priya@example.com", kind="student"):
    """Register an account and return ready-to-use auth headers."""
    if kind == "student":
        url = "/api/auth/register/student"
        body = {"email": email, "password": PASSWORD, "full_name": "Priya Sharma"}
    else:
        url = "/api/auth/register/company"
        body = {"email": email, "password": PASSWORD, "company_name": "Acme Pvt Ltd"}
    resp = api.post(url, json=body)
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.get_json()['access_token']}"}


def count(engine, table):
    with engine.connect() as conn:
        return conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()


def test_new_tables_exist_with_cascading_foreign_keys(engine):
    inspector = inspect(engine)
    for table in ("certifications", "projects"):
        fk = inspector.get_foreign_keys(table)[0]
        assert fk["referred_table"] == "students"
        assert fk["options"]["ondelete"] == "CASCADE"


def test_new_student_profile_is_empty(api):
    headers = signup(api)
    resp = api.get(PROFILE_URL, headers=headers)
    student = resp.get_json()["student"]
    assert resp.status_code == 200
    assert student["full_name"] == "Priya Sharma"
    assert student["email"] == "priya@example.com"
    assert student["program"] is None
    assert student["profile_completion"] == 0


def test_patch_updates_profile_and_completion(api):
    headers = signup(api)
    resp = api.patch(PROFILE_URL, json=FULL_PROFILE, headers=headers)
    student = resp.get_json()["student"]
    assert resp.status_code == 200
    assert student["cgpa"] == 8.5
    assert student["profile_completion"] == 100
    assert api.get(PROFILE_URL, headers=headers).get_json()["student"] == student


def test_patch_is_partial_and_null_clears_a_field(api):
    headers = signup(api)
    api.patch(PROFILE_URL, json=FULL_PROFILE, headers=headers)
    api.patch(PROFILE_URL, json={"academic_year": 4}, headers=headers)
    student = api.get(PROFILE_URL, headers=headers).get_json()["student"]
    assert student["academic_year"] == 4
    assert student["program"] == "B.Tech"  # untouched
    cleared = api.patch(PROFILE_URL, json={"program": None}, headers=headers).get_json()["student"]
    assert cleared["program"] is None
    assert cleared["profile_completion"] == 80


def test_patch_rejects_invalid_values(api):
    headers = signup(api)
    cases = [
        ({"cgpa": 10.5}, "cgpa"),
        ({"cgpa": 8.555}, "cgpa"),
        ({"cgpa": -1}, "cgpa"),
        ({"academic_year": 0}, "academic_year"),
        ({"academic_year": "3"}, "academic_year"),
        ({"program": "Wizardry"}, "program"),
        ({"branch": "Nope"}, "branch"),
        ({"full_name": None}, "full_name"),
        ({"preferred_location": ""}, "preferred_location"),
    ]
    for payload, field in cases:
        resp = api.patch(PROFILE_URL, json=payload, headers=headers)
        assert resp.status_code == 422, payload
        fields = {d["field"].split(".")[0] for d in resp.get_json()["error"]["details"]}
        assert field in fields, payload


def test_patch_rejects_unknown_fields(api):
    headers = signup(api)
    for payload in ({"email": "x@y.z"}, {"user_id": 5}, {"id": 99}):
        resp = api.patch(PROFILE_URL, json=payload, headers=headers)
        assert resp.status_code == 422, payload


def test_company_account_cannot_use_student_routes(api):
    headers = signup(api, "hr@acme.example", kind="company")
    assert api.get(PROFILE_URL, headers=headers).status_code == 403
    assert api.get(CERTS_URL, headers=headers).status_code == 403


def test_every_student_route_requires_authentication(flask_db_app, api):
    """Fail-safe: a route added later without the decorator makes this test fail."""
    checked = 0
    for rule in flask_db_app.url_map.iter_rules():
        if not rule.endpoint.startswith("students."):
            continue
        path = re.sub(r"<[^>]+>", "1", rule.rule)
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            resp = api.open(path, method=method)
            assert resp.status_code == 401, f"{method} {rule.rule} is not protected"
            checked += 1
    assert checked >= 10


def test_certification_crud_roundtrip(api):
    headers = signup(api)
    created = api.post(
        CERTS_URL,
        json={
            "name": "Python for Everybody",
            "issuer": "Example Platform",
            "issued_on": "2026-03-01",
            "credential_url": "https://example.com/cert/1",
        },
        headers=headers,
    )
    assert created.status_code == 201
    cert = created.get_json()["certification"]
    assert cert["issued_on"] == "2026-03-01"

    listed = api.get(CERTS_URL, headers=headers).get_json()["certifications"]
    assert [c["id"] for c in listed] == [cert["id"]]

    replaced = api.put(f"{CERTS_URL}/{cert['id']}", json={"name": "Python Advanced"}, headers=headers)
    body = replaced.get_json()["certification"]
    assert replaced.status_code == 200
    assert body["name"] == "Python Advanced"
    assert body["issuer"] is None  # PUT replaces the whole item: omitted optionals are cleared

    assert api.delete(f"{CERTS_URL}/{cert['id']}", headers=headers).status_code == 204
    assert api.get(CERTS_URL, headers=headers).get_json()["certifications"] == []
    assert api.delete(f"{CERTS_URL}/{cert['id']}", headers=headers).status_code == 404


def test_certification_validation(api):
    headers = signup(api)
    bad_bodies = [
        {},  # name missing
        {"name": "X", "credential_url": "javascript:alert(1)"},
        {"name": "X", "credential_url": "example.com/no-scheme"},
        {"name": "X", "issued_on": "13-45-2026"},
        {"name": "X", "extra": 1},
    ]
    for body in bad_bodies:
        assert api.post(CERTS_URL, json=body, headers=headers).status_code == 422, body
    ok = api.post(CERTS_URL, json={"name": "X", "credential_url": "http://example.com/c"}, headers=headers)
    assert ok.status_code == 201


def test_project_crud_roundtrip_and_validation(api):
    headers = signup(api)
    body = {
        "title": "Placement Portal",
        "description": "Flask + MySQL recruitment app.",
        "url": "https://github.com/example/portal",
    }
    created = api.post(PROJECTS_URL, json=body, headers=headers)
    assert created.status_code == 201
    project = created.get_json()["project"]

    replaced = api.put(
        f"{PROJECTS_URL}/{project['id']}",
        json={"title": "Portal v2", "description": "Updated."},
        headers=headers,
    ).get_json()["project"]
    assert replaced["title"] == "Portal v2"
    assert replaced["url"] is None

    assert api.post(PROJECTS_URL, json={"title": "No description"}, headers=headers).status_code == 422
    too_long = {"title": "Long", "description": "x" * 2001}
    assert api.post(PROJECTS_URL, json=too_long, headers=headers).status_code == 422
    assert api.delete(f"{PROJECTS_URL}/{project['id']}", headers=headers).status_code == 204


def test_student_cannot_access_another_students_items(api):
    owner = signup(api, "owner@example.com")
    intruder = signup(api, "intruder@example.com")
    cert_id = api.post(CERTS_URL, json={"name": "Private cert"}, headers=owner).get_json()["certification"]["id"]
    project_id = api.post(
        PROJECTS_URL, json={"title": "Private", "description": "d"}, headers=owner
    ).get_json()["project"]["id"]

    assert api.get(CERTS_URL, headers=intruder).get_json()["certifications"] == []
    assert api.get(PROJECTS_URL, headers=intruder).get_json()["projects"] == []
    assert api.put(f"{CERTS_URL}/{cert_id}", json={"name": "Hijacked"}, headers=intruder).status_code == 404
    assert api.delete(f"{CERTS_URL}/{cert_id}", headers=intruder).status_code == 404
    hijack = {"title": "Hijacked", "description": "d"}
    assert api.put(f"{PROJECTS_URL}/{project_id}", json=hijack, headers=intruder).status_code == 404
    assert api.delete(f"{PROJECTS_URL}/{project_id}", headers=intruder).status_code == 404

    still_there = api.get(CERTS_URL, headers=owner).get_json()["certifications"]
    assert [c["name"] for c in still_there] == ["Private cert"]


def test_item_limit_is_enforced(api, monkeypatch):
    monkeypatch.setattr(service, "MAX_ITEMS_PER_STUDENT", 2)
    headers = signup(api)
    for i in range(2):
        assert api.post(CERTS_URL, json={"name": f"C{i}"}, headers=headers).status_code == 201
    assert api.post(CERTS_URL, json={"name": "C3"}, headers=headers).status_code == 409
    # The limit is per kind: projects are counted separately.
    ok = api.post(PROJECTS_URL, json={"title": "P", "description": "d"}, headers=headers)
    assert ok.status_code == 201


def test_deleting_a_user_removes_their_items(api, engine):
    headers = signup(api)
    api.post(CERTS_URL, json={"name": "C"}, headers=headers)
    api.post(PROJECTS_URL, json={"title": "P", "description": "d"}, headers=headers)
    assert count(engine, "certifications") == 1
    assert count(engine, "projects") == 1
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))
    assert count(engine, "certifications") == 0
    assert count(engine, "projects") == 0   