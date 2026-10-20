"""Course catalogue queries: two fixed queries, grouped in Python (no N+1)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.skills.models import Course, CourseMapping, Skill


def list_catalogue(db: Session) -> list[dict]:
    courses = list(db.scalars(select(Course).order_by(Course.code)))
    rows = db.execute(
        select(CourseMapping.course_id, CourseMapping.topic, Skill.name)
        .join(Skill, Skill.id == CourseMapping.skill_id)
        .order_by(CourseMapping.topic, Skill.name)
    )
    topics: dict[int, list[dict]] = {}
    for course_id, topic, skill in rows:
        topics.setdefault(course_id, []).append({"topic": topic, "skill": skill})
    return [
        {
            "id": course.id,
            "code": course.code,
            "name": course.name,
            "is_demo": course.is_demo,
            "topics": topics.get(course.id, []),
        }
        for course in courses
    ]