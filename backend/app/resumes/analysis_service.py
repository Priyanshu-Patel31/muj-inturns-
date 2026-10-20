"""Resume analysis: skills mentioned in the resume, and resume-to-role text similarity."""
from sqlalchemy.orm import Session

from app.resumes import service as resume_service
from app.resumes.skill_finder import find_skill_mentions
from app.resumes.text_match import rank_by_text
from app.roles import repository as roles_repository
from app.roles.models import Role
from app.roles.schemas import role_to_dict
from app.skills import repository as skills_repository
from app.students.models import Student
from app.students.skill_service import collect_skills

NOTE = (
    "These are skills mentioned in your resume text. Nothing is added to your profile "
    "until you confirm it."
)


def suggest_skills(db: Session, student: Student) -> dict:
    resume = resume_service.get_resume(db, student)  # 404 when nothing is uploaded
    names, terms = skills_repository.list_terms(db)
    in_profile = {skill["id"] for skill in collect_skills(db, student)}
    suggestions = [
        {
            "skill": {"id": mention.skill_id, "name": names[mention.skill_id]},
            "mentions": mention.mentions,
            "matched_terms": list(mention.matched_terms),
            "in_profile": mention.skill_id in in_profile,
        }
        for mention in find_skill_mentions(resume.extracted_text, terms)
    ]
    suggestions.sort(key=lambda s: (-s["mentions"], s["skill"]["name"].lower()))
    return {"suggestions": suggestions, "note": NOTE}


def _role_text(role: Role) -> str:
    """What a role 'says': its title, description and required skill names."""
    skills = ", ".join(link.skill.name for link in role.skill_links)
    return f"{role.title}\n{role.description}\n{skills}"


def similar_roles(db: Session, student: Student, page: int, per_page: int) -> tuple[list[dict], int]:
    resume = resume_service.get_resume(db, student)
    roles = roles_repository.list_all_active(db)
    matches = rank_by_text(resume.extracted_text, {role.id: _role_text(role) for role in roles})
    ordered = sorted(roles, key=lambda role: (-matches[role.id].similarity, -role.id))
    start = (page - 1) * per_page
    items = [
        {
            "role": role_to_dict(role),
            "text_match": {
                "similarity": matches[role.id].similarity,
                "top_terms": list(matches[role.id].top_terms),
            },
        }
        for role in ordered[start : start + per_page]
    ]
    return items, len(roles)