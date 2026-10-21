"""API tests for applications, against real MySQL."""
import io

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError

ME = "/api/students/me"
APPS = f"{ME}/applications"
CO = "/api/company"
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
        conn.execute(text("DELETE FROM users"))  # cascades to students, roles, resumes, applications
        conn.execute(text("DELETE FROM skills WHERE category = 'Test'"))


def upload(api, headers, data):
    resp = api.put(
        f"{ME}/resume",
        data={"file": (io.BytesIO(data), "resume.pdf")},
        content_type="multipart/form-data",
        headers=headers,
    )
    assert resp.status_code == 200, resp.get_json()


def make_role(api, headers, title="Data Intern", skills=("Python", "SQL"), **extra):
    body = {
        "title": title,
        "description": "Build machine learning models and SQL reports with Python.",
        "skills": [{"name": name, "is_core": True} for name in skills],
        **extra,
    }
    resp = api.post(f"{CO}/roles", json=body, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["role"]["id"]


def apply_to(api, headers, role_id, **extra):
    return api.post(APPS, json={"role_id": role_id, **extra}, headers=headers)


@pytest.fixture
def ready_student(api, make_account, make_pdf):
    """Factory: a student with declared skills, a resume and optionally profile fields."""

    def _make(email, skills=(), profile=None, with_resume=True, resume_text=RESUME_TEXT):
        headers = make_account(email)
        if skills:
            assert api.put(f"{ME}/skills", json={"skills": list(skills)}, headers=headers).status_code == 200
        if profile:
            assert api.patch(ME, json=profile, headers=headers).status_code == 200
        if with_resume:
            upload(api, headers, make_pdf([resume_text]))
        return headers

    return _make


def test_applying_stores_a_snapshot_that_later_profile_changes_do_not_rewrite(
    api, make_account, ready_student, catalogue
):
    company = make_account("hr@acme.example", kind="company")
    first = make_role(api, company, "Data Intern")
    second = make_role(api, company, "SQL Intern", skills=("SQL",))
    student = ready_student("student@example.com", skills=["Python"])

    resp = apply_to(api, student, first, note="  Keen to learn.  ")
    body = resp.get_json()["application"]
    assert resp.status_code == 201
    assert (body["status"], body["note"], body["allowed_actions"]) == ("applied", "Keen to learn.", ["withdraw"])
    assert (body["match"]["score"], body["match"]["tier"]) == (70.71, 2)
    assert body["match"]["ranking"]["has_resume"] is True
    assert body["role"]["title"] == "Data Intern" and body["role"]["company"]["name"] == "Acme Pvt Ltd"
    assert apply_to(api, student, second).status_code == 201

    # The student improves their profile: the live match changes, the application does not.
    assert api.put(f"{ME}/skills", json={"skills": ["Python", "SQL"]}, headers=student).status_code == 200
    assert api.get(f"{ME}/matches/{first}", headers=student).get_json()["match"]["score"] == 100.0
    listing = api.get(APPS, headers=student).get_json()
    assert listing["total"] == 2
    assert [item["role"]["title"] for item in listing["items"]] == ["SQL Intern", "Data Intern"]  # newest first
    assert listing["items"][1]["match"]["score"] == 70.71  # frozen at application time


def test_application_rules(api, make_account, make_pdf, ready_student, catalogue):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company)
    closed = make_role(api, company, "Closed Role", is_active=False)
    no_resume = ready_student("noresume@example.com", skills=["Python"], with_resume=False)
    student = ready_student("student@example.com", skills=["Python"])

    resp = apply_to(api, no_resume, role)
    assert resp.status_code == 422 and "resume" in resp.get_json()["error"]["message"].lower()
    assert apply_to(api, student, closed).status_code == 404  # closed looks like missing
    assert apply_to(api, student, 999999).status_code == 404
    assert apply_to(api, student, role).status_code == 201
    assert apply_to(api, student, role).status_code == 409  # one application per role
    for bad in ({}, {"role_id": "1"}, {"role_id": 0}, {"role_id": role, "student_id": 1}, {"role_id": role, "note": ""}):
        assert api.post(APPS, json=bad, headers=student).status_code == 422, bad
    assert apply_to(api, company, role).status_code == 403
    assert api.get(APPS, headers=company).status_code == 403


def test_known_unmet_requirements_block_applying_but_unknown_ones_do_not(
    api, make_account, ready_student, catalogue
):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company, min_cgpa=8.0, required_branch="Mechanical Engineering")
    low = ready_student(
        "low@example.com", skills=["Python"],
        profile={"cgpa": 6.5, "branch": "Information Technology"},
    )
    resp = apply_to(api, low, role)
    messages = [detail["message"] for detail in resp.get_json()["error"]["details"]]
    assert resp.status_code == 422
    assert any("CGPA" in m for m in messages) and any("Mechanical" in m for m in messages)

    assert api.patch(ME, json={"cgpa": 8.5, "branch": "Mechanical Engineering"}, headers=low).status_code == 200
    assert apply_to(api, low, role).status_code == 201  # checked against the CURRENT profile

    unknown = ready_student("unknown@example.com", skills=["Python"])  # profile not filled in
    assert apply_to(api, unknown, role).status_code == 201


def test_company_sees_applicants_best_first_without_contact_details(
    api, make_account, ready_student, catalogue
):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company)
    for email, skills in (("s3@example.com", []), ("s2@example.com", ["Python"]), ("s1@example.com", ["Python", "SQL"])):
        assert apply_to(api, ready_student(email, skills=skills), role).status_code == 201  # worst applies first

    resp = api.get(f"{CO}/roles/{role}/applications", headers=company)
    body = resp.get_json()
    assert resp.status_code == 200 and body["total"] == 3
    assert [item["match"]["score"] for item in body["items"]] == [100.0, 70.71, 0.0]
    first = body["items"][0]
    assert set(first["student"]) == {"full_name", "program", "branch", "cgpa", "academic_year"}
    assert "@example.com" not in resp.get_data(as_text=True)  # no applicant email anywhere
    assert first["allowed_statuses"] == ["rejected", "shortlisted"]
    assert first["resume"] == {"available": True, "changed_since_applied": False}

    page2 = api.get(f"{CO}/roles/{role}/applications?per_page=1&page=2", headers=company).get_json()
    assert [item["match"]["score"] for item in page2["items"]] == [70.71]
    assert api.get(f"{CO}/roles/{role}/applications?status=shortlisted", headers=company).get_json()["total"] == 0
    assert api.get(f"{CO}/roles/{role}/applications?status=bogus", headers=company).status_code == 422
    assert api.get(f"{CO}/roles/{role}/applications?page=0", headers=company).status_code == 422


def test_other_accounts_cannot_reach_an_application(api, make_account, ready_student, catalogue):
    owner = make_account("hr@acme.example", kind="company")
    rival = make_account("hr@rival.example", kind="company")
    role = make_role(api, owner)
    student = ready_student("student@example.com", skills=["Python"])
    stranger = ready_student("stranger@example.com", skills=["Python"])
    application_id = apply_to(api, student, role).get_json()["application"]["id"]

    detail = f"{CO}/applications/{application_id}"
    assert api.get(detail, headers=owner).status_code == 200
    assert api.get(f"{CO}/roles/{role}/applications", headers=rival).status_code == 404
    assert api.get(detail, headers=rival).status_code == 404
    assert api.patch(detail, json={"status": "shortlisted"}, headers=rival).status_code == 404
    assert api.get(f"{detail}/resume", headers=rival).status_code == 404
    assert api.post(f"{APPS}/{application_id}/withdraw", headers=stranger).status_code == 404
    for path in (detail, f"{detail}/resume", f"{CO}/roles/{role}/applications"):
        assert api.get(path, headers=student).status_code == 403  # a student is not a company
    assert api.patch(detail, json={"status": "shortlisted"}, headers=student).status_code == 403
    assert api.post(f"{APPS}/{application_id}/withdraw", headers=owner).status_code == 403
    assert api.get(detail, headers=owner).get_json()["application"]["status"] == "applied"  # untouched


def test_company_status_flow_follows_the_rules(api, make_account, ready_student, catalogue):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company)
    student = ready_student("student@example.com", skills=["Python"])
    other = ready_student("other@example.com", skills=["Python"])
    first = apply_to(api, student, role).get_json()["application"]["id"]
    second = apply_to(api, other, role).get_json()["application"]["id"]
    patch = lambda app_id, status: api.patch(  # noqa: E731
        f"{CO}/applications/{app_id}", json={"status": status}, headers=company
    )

    resp = patch(first, "shortlisted")
    assert resp.status_code == 200
    assert resp.get_json()["application"]["allowed_statuses"] == ["accepted", "rejected"]
    assert patch(first, "accepted").get_json()["application"]["allowed_statuses"] == []
    assert patch(first, "rejected").status_code == 409  # a final decision stays final
    assert patch(second, "accepted").status_code == 409  # no skipping the shortlist
    for bad in ("applied", "withdrawn", "bogus", None):
        assert patch(second, bad).status_code == 422, bad
    assert api.patch(f"{CO}/applications/{second}", json={"status": "rejected", "x": 1}, headers=company).status_code == 422
    assert patch(second, "rejected").status_code == 200

    mine = {item["id"]: item for item in api.get(APPS, headers=student).get_json()["items"]}
    assert mine[first]["status"] == "accepted" and mine[first]["allowed_actions"] == []
    assert api.post(f"{APPS}/{first}/withdraw", headers=student).status_code == 409  # cannot withdraw once accepted


def test_withdrawing_hides_the_applicant_from_company_actions(api, make_account, ready_student, catalogue):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company)
    student = ready_student("student@example.com", skills=["Python"])
    application_id = apply_to(api, student, role).get_json()["application"]["id"]

    resp = api.post(f"{APPS}/{application_id}/withdraw", headers=student)
    assert resp.status_code == 200
    assert (resp.get_json()["application"]["status"], resp.get_json()["application"]["allowed_actions"]) == ("withdrawn", [])
    assert api.post(f"{APPS}/{application_id}/withdraw", headers=student).status_code == 409
    detail = f"{CO}/applications/{application_id}"
    assert api.patch(detail, json={"status": "shortlisted"}, headers=company).status_code == 409
    assert api.get(f"{detail}/resume", headers=company).status_code == 404
    assert api.get(detail, headers=company).get_json()["application"]["resume"]["available"] is False
    assert apply_to(api, student, role).status_code == 409  # a withdrawn application still counts as applied


def test_company_downloads_the_applicants_resume_and_sees_when_it_changed(
    api, make_account, make_pdf, ready_student, catalogue
):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company)
    student = ready_student("student@example.com", skills=["Python"])
    application_id = apply_to(api, student, role).get_json()["application"]["id"]
    detail = f"{CO}/applications/{application_id}"

    original = make_pdf([RESUME_TEXT])
    resp = api.get(f"{detail}/resume", headers=company)
    assert resp.status_code == 200 and resp.data == original
    assert resp.mimetype == "application/pdf"
    assert resp.headers["Content-Disposition"].startswith("attachment")
    assert resp.headers["Cache-Control"] == "no-store"

    newer = make_pdf(["Rewritten resume with Python, SQL and many other things to say."])
    upload(api, student, newer)
    assert api.get(detail, headers=company).get_json()["application"]["resume"] == {
        "available": True, "changed_since_applied": True,
    }
    assert api.get(f"{detail}/resume", headers=company).data == newer

    assert api.delete(f"{ME}/resume", headers=student).status_code == 204
    assert api.get(detail, headers=company).get_json()["application"]["resume"]["available"] is False
    assert api.get(f"{detail}/resume", headers=company).status_code == 404


def test_a_role_with_applications_can_be_closed_but_not_deleted(api, make_account, ready_student, catalogue):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company)
    unused = make_role(api, company, "Unused Role")
    student = ready_student("student@example.com", skills=["Python"])
    assert apply_to(api, student, role).status_code == 201

    resp = api.delete(f"{CO}/roles/{role}", headers=company)
    assert resp.status_code == 409 and "Close it" in resp.get_json()["error"]["message"]
    body = {
        "title": "Data Intern", "description": "Closed now.", "is_active": False,
        "skills": [{"name": "Python", "is_core": True}],
    }
    assert api.put(f"{CO}/roles/{role}", json=body, headers=company).status_code == 200
    assert api.get(f"{CO}/roles/{role}/applications", headers=company).get_json()["total"] == 1
    assert api.get(APPS, headers=student).get_json()["items"][0]["role"]["is_active"] is False
    assert apply_to(api, ready_student("late@example.com", skills=["Python"]), role).status_code == 404
    assert api.delete(f"{CO}/roles/{unused}", headers=company).status_code == 204  # nobody applied


def test_database_enforces_one_application_per_student_and_role(api, make_account, ready_student, engine, catalogue):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company)
    assert apply_to(api, ready_student("student@example.com", skills=["Python"]), role).status_code == 201

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO applications (student_id, role_id, status, skill_score, ranking_score, "
                "tier, scoring_version, resume_sha256, snapshot) "
                "SELECT student_id, role_id, 'applied', 0, 0, 3, 'x', 'x', '{}' FROM applications"
            ))
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users WHERE email = 'student@example.com'"))
        assert conn.execute(text("SELECT COUNT(*) FROM applications")).scalar() == 0  # cascades


def test_applicant_list_query_count_does_not_grow_with_the_number_of_applicants(
    flask_db_app, api, make_account, ready_student, catalogue
):
    company = make_account("hr@acme.example", kind="company")
    role = make_role(api, company)
    engine = flask_db_app.extensions["db_engine"]
    counter = {"n": 0}

    def on_execute(*args, **kwargs):
        counter["n"] += 1

    def queries() -> int:
        counter["n"] = 0
        event.listen(engine, "before_cursor_execute", on_execute)
        try:
            assert api.get(f"{CO}/roles/{role}/applications", headers=company).status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", on_execute)
        return counter["n"]

    assert apply_to(api, ready_student("s0@example.com", skills=["Python"]), role).status_code == 201
    with_one = queries()
    for i in range(1, 4):
        assert apply_to(api, ready_student(f"s{i}@example.com", skills=["Python"]), role).status_code == 201
    assert queries() == with_one