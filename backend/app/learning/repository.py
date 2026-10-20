"""Queries for suggestions. Each is ONE query regardless of how many skills are asked for."""
from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.learning.models import LearningResource
from app.skills.models import Course, CourseMapping


def resources_for_skills(db: Session, skill_ids: Collection[int]) -> dict[int, list[LearningResource]]:
    if not skill_ids:
        return {}
    stmt = (
        select(LearningResource)
        .where(LearningResource.skill_id.in_(skill_ids))
        .order_by(LearningResource.skill_id, LearningResource.id)
    )
    grouped: dict[int, list[LearningResource]] = {}
    for resource in db.scalars(stmt):
        grouped.setdefault(resource.skill_id, []).append(resource)
    return grouped


def courses_for_skills(db: Session, skill_ids: Collection[int]) -> dict[int, list[dict]]:
    """MUJ courses whose mapping teaches each skill. For a MISSING skill none of these can be
    completed already (a completed course would have made the skill 'course-linked')."""
    if not skill_ids:
        return {}
    stmt = (
        select(CourseMapping.skill_id, Course.code, Course.name, Course.is_demo, CourseMapping.topic)
        .join(Course, Course.id == CourseMapping.course_id)
        .where(CourseMapping.skill_id.in_(skill_ids))
        .order_by(CourseMapping.skill_id, Course.code, CourseMapping.topic)
    )
    grouped: dict[int, list[dict]] = {}
    for skill_id, code, name, is_demo, topic in db.execute(stmt):
        grouped.setdefault(skill_id, []).append(
            {"code": code, "name": name, "topic": topic, "is_demo": is_demo}
        )
    return grouped