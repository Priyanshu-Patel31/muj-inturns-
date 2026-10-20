"""Project-wide guard: every route needs a token unless it is on the public list.

When a later phase adds a deliberately public route, add its endpoint name here.
Adding a route WITHOUT protection makes this test fail, which is the point.
"""
import re

PUBLIC_ENDPOINTS = {
    "health.liveness",
    "health.readiness",
    "auth.register_student",
    "auth.register_company",
    "auth.login",
}


def test_every_non_public_route_requires_authentication(flask_app, client):
    rules = list(flask_app.url_map.iter_rules())
    assert PUBLIC_ENDPOINTS <= {rule.endpoint for rule in rules}, "public list is stale"

    checked = 0
    for rule in rules:
        if rule.endpoint in PUBLIC_ENDPOINTS:
            continue
        path = re.sub(r"<[^>]+>", "1", rule.rule)  # fill path parameters with a dummy id
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            resp = client.open(path, method=method)
            assert resp.status_code == 401, f"{method} {rule.rule} ({rule.endpoint}) is unprotected"
            checked += 1
    assert checked >= 35  # earlier 21 + courses 1 + student skills/courses/evidence 6