"""Schema tests against a real MySQL 8.4 (constraints are MySQL's job, not Python's)."""
from decimal import Decimal

import pytest
from sqlalchemy import delete, func, insert, inspect, select
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.auth.models import User, UserRole
from app.companies.models import Company
from app.roles.models import Role, RoleSkill
from app.skills.models import Course, CourseMapping, Skill
from app.students.models import Student

EXPECTED_TABLES = {
    "users", "students", "companies", "skills", "courses", "course_mappings",
    "student_courses", "student_skills", "roles", "role_skills",
}


def _user(session, email="a@example.com", role=UserRole.STUDENT) -> User:
    user = User(email=email, password_hash="test-hash", role=role)
    session.add(user)
    session.flush()
    return user


def test_expected_tables_exist(engine):
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_email_unique_ignoring_case(session):
    _user(session, "Priya@Example.com")
    with pytest.raises(IntegrityError):
        _user(session, "priya@example.com")


def test_one_student_profile_per_user(session):
    user = _user(session)
    session.add(Student(user_id=user.id, full_name="One"))
    session.flush()
    session.add(Student(user_id=user.id, full_name="Two"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_cgpa_above_ten_is_rejected(session):
    user = _user(session)
    session.add(Student(user_id=user.id, full_name="Bad", cgpa=Decimal("11.00")))
    # Driver-level exception class for CHECK violations varies; DBAPIError covers it.
    with pytest.raises(DBAPIError):
        session.flush()


def test_role_cannot_list_same_skill_twice(session):
    company_user = _user(session, "c@example.com", UserRole.COMPANY)
    company = Company(user_id=company_user.id, name="Demo Co")
    skill = Skill(name="Python")
    session.add_all([company, skill])
    session.flush()
    role = Role(company_id=company.id, title="Intern", description="demo")
    session.add(role)
    session.flush()

    row = {"role_id": role.id, "skill_id": skill.id, "is_core": True}
    session.execute(insert(RoleSkill).values(**row))
    with pytest.raises(IntegrityError):
        session.execute(insert(RoleSkill).values(**row))


def test_course_mapping_row_is_unique(session):
    course = Course(code="DEMO101", name="Demo Course", is_demo=True)
    skill = Skill(name="Algorithms")
    session.add_all([course, skill])
    session.flush()

    row = {"course_id": course.id, "skill_id": skill.id, "topic": "Sorting"}
    session.execute(insert(CourseMapping).values(**row))
    with pytest.raises(IntegrityError):
        session.execute(insert(CourseMapping).values(**row))


def test_deleting_company_cascades_to_roles_and_role_skills(session):
    company_user = _user(session, "c2@example.com", UserRole.COMPANY)
    company = Company(user_id=company_user.id, name="Cascade Co")
    skill = Skill(name="SQL")
    session.add_all([company, skill])
    session.flush()
    role = Role(company_id=company.id, title="Intern", description="demo")
    session.add(role)
    session.flush()
    session.execute(
        insert(RoleSkill).values(role_id=role.id, skill_id=skill.id, is_core=False)
    )

    # Core DELETE: tests the database's ON DELETE CASCADE, not ORM behaviour.
    session.execute(delete(Company).where(Company.id == company.id))

    roles_left = session.scalar(
        select(func.count()).select_from(Role).where(Role.id == role.id)
    )
    links_left = session.scalar(
        select(func.count()).select_from(RoleSkill).where(RoleSkill.role_id == role.id)
    )
    assert (roles_left, links_left) == (0, 0)   