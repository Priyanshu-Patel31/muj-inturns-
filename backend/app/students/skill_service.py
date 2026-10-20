"""A student's skills, and where each one comes from.

The queries are small and used only here, so they live next to the rules.
Every query is scoped to the caller's student id.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.errors import NotFoundError, ValidationError
from app.skills.models import Course, CourseMapping, Skill
from app.skills.resolver import resolve_skills
from app.students import repository
from app.students.models import (
    Certification,
    Project,
    Student,
    StudentCourse,
    project_skills,
    certification_skills,
    student_skills,
)
from app.students.schemas import CertificationIn  # noqa: F401  (kept for type discoverability)
from app.students.skill_schemas import CourseEntryIn

OwnedItem = Certification | Project


def collect_skills(db: Session, student: Student) -> list[dict]:
    """Every skill the student has, with its sources. Four fixed queries.

    Sources are SELF-REPORTED or inferred from self-reported courses. None is verified.
    """
    skills: dict[int, dict] = {}

    def entry(skill_id: int, name: str, category: str | None) -> dict:
        return skills.setdefault(
            skill_id,
            {
                "id": skill_id,
                "name": name,
                "category": category,
                "sources": {"declared": False, "courses": [], "projects": [], "certifications": []},
            },
        )

    declared = db.execute(
        select(Skill.id, Skill.name, Skill.category)
        .join(student_skills, student_skills.c.skill_id == Skill.id)
        .where(student_skills.c.student_id == student.id)
    )
    for skill_id, name, category in declared:
        entry(skill_id, name, category)["sources"]["declared"] = True

    from_courses = db.execute(
        select(Skill.id, Skill.name, Skill.category, Course.code, Course.name, CourseMapping.topic)
        .select_from(StudentCourse)
        .join(Course, Course.id == StudentCourse.course_id)
        .join(CourseMapping, CourseMapping.course_id == Course.id)
        .join(Skill, Skill.id == CourseMapping.skill_id)
        .where(StudentCourse.student_id == student.id)
        .order_by(Course.code, CourseMapping.topic)
    )
    for skill_id, name, category, code, course_name, topic in from_courses:
        entry(skill_id, name, category)["sources"]["courses"].append(
            {"code": code, "name": course_name, "topic": topic}
        )

    from_projects = db.execute(
        select(Skill.id, Skill.name, Skill.category, Project.title)
        .select_from(Project)
        .join(project_skills, project_skills.c.project_id == Project.id)
        .join(Skill, Skill.id == project_skills.c.skill_id)
        .where(Project.student_id == student.id)
        .order_by(Project.title)
    )
    for skill_id, name, category, title in from_projects:
        entry(skill_id, name, category)["sources"]["projects"].append(title)

    from_certifications = db.execute(
        select(Skill.id, Skill.name, Skill.category, Certification.name)
        .select_from(Certification)
        .join(certification_skills, certification_skills.c.certification_id == Certification.id)
        .join(Skill, Skill.id == certification_skills.c.skill_id)
        .where(Certification.student_id == student.id)
        .order_by(Certification.name)
    )
    for skill_id, name, category, cert_name in from_certifications:
        entry(skill_id, name, category)["sources"]["certifications"].append(cert_name)

    return sorted(skills.values(), key=lambda item: item["name"].lower())


def set_declared_skills(db: Session, student: Student, names: list[str]) -> None:
    student.skills = resolve_skills(db, names)  # SQLAlchemy writes only the difference
    db.commit()


def list_completed_courses(db: Session, student: Student) -> list[tuple[Course, str | None]]:
    stmt = (
        select(Course, StudentCourse.grade)
        .join(StudentCourse, StudentCourse.course_id == Course.id)
        .where(StudentCourse.student_id == student.id)
        .order_by(Course.code)
    )
    return [(course, grade) for course, grade in db.execute(stmt)]


def course_to_dict(course: Course, grade: str | None) -> dict:
    return {
        "id": course.id,
        "code": course.code,
        "name": course.name,
        "is_demo": course.is_demo,
        "grade": grade,
    }


def replace_completed_courses(db: Session, student: Student, entries: list[CourseEntryIn]) -> None:
    found = {
        course.code.lower(): course
        for course in db.scalars(select(Course).where(Course.code.in_([e.code for e in entries])))
    }
    unknown = [e.code for e in entries if e.code.lower() not in found]
    if unknown:
        raise ValidationError(
            details=[{"field": "courses", "message": f"Unknown course: {code}"} for code in unknown]
        )

    wanted = {found[e.code.lower()].id: (found[e.code.lower()], e.grade) for e in entries}
    for link in list(student.course_links):  # diff: update grade, or drop
        if link.course_id in wanted:
            link.grade = wanted.pop(link.course_id)[1]
        else:
            student.course_links.remove(link)  # delete-orphan removes the row
    for course, grade in wanted.values():  # whatever is left is new
        student.course_links.append(StudentCourse(course=course, grade=grade))
    db.commit()


def set_item_skills(
    db: Session, student: Student, model: type[OwnedItem], item_id: int, names: list[str]
) -> OwnedItem:
    # Ownership first (404 for someone else's item), before looking at the skill names.
    item = repository.get_owned(db, model, student.id, item_id)
    if item is None:
        raise NotFoundError("Item not found.")
    item.skills = resolve_skills(db, names)
    db.commit()
    return item

MAX_DECLARED_SKILLS = 50  # keep equal to the limit in SkillNamesIn


def add_declared_skills(db: Session, student: Student, names: list[str]) -> None:
    """Add skills to the declared set without touching the others. Idempotent."""
    merged = {skill.id: skill for skill in student.skills}
    for skill in resolve_skills(db, names):
        merged.setdefault(skill.id, skill)
    if len(merged) > MAX_DECLARED_SKILLS:
        raise ValidationError(f"You can declare at most {MAX_DECLARED_SKILLS} skills.")
    student.skills = list(merged.values())
    db.commit()