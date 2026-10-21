"""Unit tests for the application status rules. No database."""
import pytest

from app.applications.status import COMPANY, STUDENT, ApplicationStatus, allowed_targets, can_change

A, S, R, C, W = (
    ApplicationStatus.APPLIED,
    ApplicationStatus.SHORTLISTED,
    ApplicationStatus.REJECTED,
    ApplicationStatus.ACCEPTED,
    ApplicationStatus.WITHDRAWN,
)


def test_company_moves_forward_only():
    assert allowed_targets(COMPANY, A) == [R, S]
    assert allowed_targets(COMPANY, S) == [C, R]
    assert can_change(COMPANY, A, S) and can_change(COMPANY, S, C) and can_change(COMPANY, S, R)
    assert not can_change(COMPANY, A, C)  # cannot skip the shortlist
    assert not can_change(COMPANY, S, A)  # cannot go back
    assert not can_change(COMPANY, A, W)  # only the student withdraws


def test_student_can_only_withdraw_a_live_application():
    assert allowed_targets(STUDENT, A) == [W]
    assert allowed_targets(STUDENT, S) == [W]
    assert not can_change(STUDENT, A, S) and not can_change(STUDENT, A, C)  # no self-shortlisting


@pytest.mark.parametrize("final", [R, C, W])
def test_final_statuses_cannot_change(final):
    for actor in (COMPANY, STUDENT):
        assert allowed_targets(actor, final) == []
        assert not any(can_change(actor, final, target) for target in ApplicationStatus)


def test_no_status_can_change_to_itself():
    assert not any(can_change(actor, status, status) for actor in (COMPANY, STUDENT) for status in ApplicationStatus)