"""Build a student's gap report for one role."""
from sqlalchemy.orm import Session

from app.learning import repository
from app.learning.models import LearningResource
from app.matching import service as matching_service
from app.matching.engine import TIER_LABELS, MatchConfig
from app.matching.gap import plan_gap_closure
from app.students.models import Student

MAX_SUGGESTIONS_PER_SKILL = 3
DATA_NOTICE = "Suggested courses and resources are DEMO DATA: not verified and not partner-endorsed."


def _resource_to_dict(resource: LearningResource) -> dict:
    return {
        "title": resource.title,
        "provider": resource.provider,
        "url": resource.url,
        "estimated_hours": resource.estimated_hours,
        "is_demo": resource.is_demo,
    }


def gap_report(db: Session, student: Student, role_id: int, cfg: MatchConfig) -> dict:
    match = matching_service.match_for_role(db, student, role_id, cfg)  # 404 for closed roles
    role, outcome = match.role, match.outcome
    core, secondary = matching_service.split_role_skills(role)
    plan = plan_gap_closure(core, secondary, match.student_skills, cfg)

    names = {link.skill_id: link.skill.name for link in role.skill_links}
    missing_ids = [step.skill_id for step in plan.steps]
    resources = repository.resources_for_skills(db, missing_ids)
    courses = repository.courses_for_skills(db, missing_ids)

    steps = []
    any_demo = False
    for order, step in enumerate(plan.steps, start=1):
        step_courses = courses.get(step.skill_id, [])[:MAX_SUGGESTIONS_PER_SKILL]
        step_resources = [
            _resource_to_dict(r) for r in resources.get(step.skill_id, [])[:MAX_SUGGESTIONS_PER_SKILL]
        ]
        any_demo = any_demo or any(item["is_demo"] for item in step_courses + step_resources)
        steps.append(
            {
                "order": order,
                "skill": {"id": step.skill_id, "name": names[step.skill_id]},
                "is_core": step.is_core,
                "score_gain": step.score_gain,
                "score_after": step.score_after,
                "tier_after": step.tier_after,
                "university_courses": step_courses,  # MUJ courses first: the platform's core idea
                "resources": step_resources,
            }
        )

    next_tier = None
    if plan.next_tier_after_steps is not None:
        reached = steps[plan.next_tier_after_steps - 1]
        next_tier = {"tier": reached["tier_after"], "after_steps": plan.next_tier_after_steps}

    return {
        "role": {"id": role.id, "title": role.title, "company": role.company.name},
        "current": {
            "score": outcome.score,
            "metric": cfg.primary_metric,
            "cosine": outcome.cosine,
            "coverage": outcome.coverage,
            "tier": outcome.tier,
            "tier_label": TIER_LABELS[outcome.tier],
        },
        "eligibility": match.eligibility,  # CGPA/branch shortfalls are not skill gaps
        "next_tier": next_tier,
        "steps": steps,
        "data_notice": DATA_NOTICE if any_demo else None,
    }