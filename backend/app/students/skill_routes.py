"""HTTP layer for the student's skills, completed courses and skill evidence.

Student-only, and always about the CALLER: the student is never taken from the URL or body.
"""
from flask import Blueprint, jsonify

from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.common.validation import parse_json
from app.students import service as students_service
from app.students import skill_service as service
from app.students.models import Certification, Project
from app.students.skill_schemas import CoursesIn, ItemSkillNamesIn, SkillNamesIn

bp = Blueprint("student_skills", __name__, url_prefix="/api/students/me")
student_required = roles_required(UserRole.STUDENT)


def _current_student():
    return students_service.get_student(get_db(), get_current_user())


def _skills_response(student):
    return jsonify(skills=service.collect_skills(get_db(), student))


def _courses_response(student):
    rows = service.list_completed_courses(get_db(), student)
    return jsonify(courses=[service.course_to_dict(course, grade) for course, grade in rows])


def _item_skills_response(model, item_id: int):
    data = parse_json(ItemSkillNamesIn)
    item = service.set_item_skills(get_db(), _current_student(), model, item_id, data.skills)
    ordered = sorted(item.skills, key=lambda skill: skill.name.lower())
    return jsonify(skills=[{"id": skill.id, "name": skill.name} for skill in ordered])


@bp.get("/skills")
@student_required
def get_skills():
    return _skills_response(_current_student())


@bp.put("/skills")
@student_required
def replace_skills():
    data = parse_json(SkillNamesIn)
    student = _current_student()
    service.set_declared_skills(get_db(), student, data.skills)
    return _skills_response(student)

@bp.post("/skills")
@student_required
def add_skills():
    data = parse_json(SkillNamesIn)
    student = _current_student()
    service.add_declared_skills(get_db(), student, data.skills)
    return _skills_response(student)


@bp.get("/courses")
@student_required
def get_courses():
    return _courses_response(_current_student())


@bp.put("/courses")
@student_required
def replace_courses():
    data = parse_json(CoursesIn)
    student = _current_student()
    service.replace_completed_courses(get_db(), student, data.courses)
    return _courses_response(student)


@bp.put("/projects/<int:item_id>/skills")
@student_required
def replace_project_skills(item_id: int):
    return _item_skills_response(Project, item_id)


@bp.put("/certifications/<int:item_id>/skills")
@student_required
def replace_certification_skills(item_id: int):
    return _item_skills_response(Certification, item_id)