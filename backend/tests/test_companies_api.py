"""API tests for the company module, against real MySQL."""
PROFILE_URL = "/api/company/me"

FULL_PROFILE = {
    "name": "Acme Technologies",
    "description": "We build demo software.",
    "website": "https://acme.example",
    "location": "Jaipur",
}


def test_new_company_profile_has_only_the_name(api, make_account):
    headers = make_account("hr@acme.example", kind="company")
    resp = api.get(PROFILE_URL, headers=headers)
    company = resp.get_json()["company"]
    assert resp.status_code == 200
    assert company["name"] == "Acme Pvt Ltd"
    assert company["email"] == "hr@acme.example"
    assert company["description"] is None
    assert company["profile_completion"] == 0


def test_patch_updates_profile_and_completion(api, make_account):
    headers = make_account("hr@acme.example", kind="company")
    resp = api.patch(PROFILE_URL, json=FULL_PROFILE, headers=headers)
    company = resp.get_json()["company"]
    assert resp.status_code == 200
    assert company["name"] == "Acme Technologies"
    assert company["profile_completion"] == 100
    assert api.get(PROFILE_URL, headers=headers).get_json()["company"] == company


def test_patch_is_partial_and_null_clears_a_field(api, make_account):
    headers = make_account("hr@acme.example", kind="company")
    api.patch(PROFILE_URL, json=FULL_PROFILE, headers=headers)
    api.patch(PROFILE_URL, json={"location": "Delhi"}, headers=headers)
    company = api.get(PROFILE_URL, headers=headers).get_json()["company"]
    assert company["location"] == "Delhi"
    assert company["website"] == "https://acme.example"  # untouched
    cleared = api.patch(PROFILE_URL, json={"website": None}, headers=headers).get_json()["company"]
    assert cleared["website"] is None
    assert cleared["profile_completion"] == 67


def test_patch_rejects_invalid_values(api, make_account):
    headers = make_account("hr@acme.example", kind="company")
    cases = [
        ({"website": "javascript:alert(1)"}, "website"),
        ({"website": "acme.example"}, "website"),
        ({"description": "x" * 2001}, "description"),
        ({"name": None}, "name"),
        ({"name": "   "}, "name"),
        ({"location": ""}, "location"),
    ]
    for payload, field in cases:
        resp = api.patch(PROFILE_URL, json=payload, headers=headers)
        assert resp.status_code == 422, payload
        fields = {d["field"].split(".")[0] for d in resp.get_json()["error"]["details"]}
        assert field in fields, payload


def test_patch_rejects_unknown_fields(api, make_account):
    headers = make_account("hr@acme.example", kind="company")
    for payload in ({"email": "x@y.z"}, {"user_id": 5}, {"id": 9}, {"role": "admin"}):
        assert api.patch(PROFILE_URL, json=payload, headers=headers).status_code == 422, payload


def test_student_account_cannot_use_company_routes(api, make_account):
    headers = make_account("student@example.com", kind="student")
    assert api.get(PROFILE_URL, headers=headers).status_code == 403
    assert api.patch(PROFILE_URL, json={"location": "X"}, headers=headers).status_code == 403


def test_each_company_sees_only_its_own_profile(api, make_account):
    first = make_account("a@example.com", kind="company")
    second = make_account("b@example.com", kind="company")
    api.patch(PROFILE_URL, json={"name": "First Corp"}, headers=first)
    assert api.get(PROFILE_URL, headers=first).get_json()["company"]["name"] == "First Corp"
    assert api.get(PROFILE_URL, headers=second).get_json()["company"]["name"] == "Acme Pvt Ltd"