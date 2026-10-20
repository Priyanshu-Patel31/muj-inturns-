"""DEMO DATA: an invented course catalogue so the course-to-skill mapping can be demonstrated.

NOT YET VALIDATED against the real MUJ syllabus. Codes start with DEMO- and every row has
is_demo = True. Replace with real data before claiming otherwise.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.skills.models import Course, CourseMapping, Skill

# (code, name, ((topic, skill name), ...))
DEMO_COURSES: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    ("DEMO-CS101", "Programming Fundamentals", (
        ("Python syntax and functions", "Python"),
        ("Algorithmic thinking", "Problem Solving"),
    )),
    ("DEMO-CS102", "Object-Oriented Programming", (
        ("Classes, inheritance and interfaces", "Java"),
    )),
    ("DEMO-CS201", "Data Structures", (
        ("Arrays, lists, trees and graphs", "Data Structures"),
        ("Sorting and searching", "Algorithms"),
    )),
    ("DEMO-CS202", "Design and Analysis of Algorithms", (
        ("Complexity analysis and paradigms", "Algorithms"),
        ("Dynamic programming", "Problem Solving"),
    )),
    ("DEMO-CS210", "Database Management Systems", (
        ("Relational model and SQL queries", "SQL"),
    )),
    ("DEMO-CS301", "Machine Learning", (
        ("Supervised learning", "Machine Learning"),
        ("Data wrangling", "Pandas"),
        ("Programming for data science", "Python"),
    )),
    ("DEMO-CS302", "Natural Language Processing", (
        ("Text representation", "NLP"),
        ("Neural sequence models", "Deep Learning"),
    )),
    ("DEMO-CS310", "Web Application Development", (
        ("REST APIs", "Flask"),
        ("Component-based user interfaces", "React"),
    )),
)


def seed_demo_courses(db: Session) -> tuple[int, int]:
    """Insert missing demo courses and mappings; return (courses added, mappings added).

    The caller commits. Fails loudly if a mapping names a skill that is not seeded.
    """
    skills = {skill.name.lower(): skill for skill in db.scalars(select(Skill))}
    courses = {course.code: course for course in db.scalars(select(Course))}
    existing = {
        (m.course_id, m.skill_id, m.topic.lower()) for m in db.scalars(select(CourseMapping))
    }
    courses_added = mappings_added = 0
    for code, name, topics in DEMO_COURSES:
        course = courses.get(code)
        if course is None:
            course = Course(code=code, name=name, is_demo=True)
            db.add(course)
            db.flush()  # assigns course.id
            courses_added += 1
        for topic, skill_name in topics:
            skill = skills.get(skill_name.lower())
            if skill is None:
                raise ValueError(f"Mapping for {code} names unknown skill {skill_name!r}.")
            if (course.id, skill.id, topic.lower()) not in existing:
                db.add(CourseMapping(course=course, skill=skill, topic=topic))
                mappings_added += 1
    return courses_added, mappings_added