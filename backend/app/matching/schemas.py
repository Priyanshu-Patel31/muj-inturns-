"""Response shape for a match."""
from app.matching.engine import TIER_LABELS, MatchConfig
from app.matching.service import RoleMatch
from app.roles.schemas import role_to_dict

def ranking_to_dict(match: RoleMatch, cfg: MatchConfig) -> dict:
    ranking, text = match.ranking, match.text_match
    return {
        "score": ranking.score,  # orders the list; it never decides the tier
        "components": {
            "skill": ranking.skill,
            "text": ranking.text,  # null when there is no resume
            "courses": ranking.courses,
            "projects": ranking.projects,
        },
        "weights": {
            "skill": cfg.weight_skill,
            "text": cfg.weight_text,
            "courses": cfg.weight_courses,
            "projects": cfg.weight_projects,
        },
        "has_resume": text is not None,
        "text_similarity": None if text is None else text.similarity,
        "top_terms": [] if text is None else list(text.top_terms),
    }


def match_to_dict(match: RoleMatch, cfg: MatchConfig) -> dict:
    role, outcome = match.role, match.outcome
    names = {link.skill_id: link.skill.name for link in role.skill_links}

    def pick(skill_ids) -> list[str]:
        return sorted((names[skill_id] for skill_id in skill_ids), key=str.lower)

    return {
        "role": role_to_dict(role),
        "match": {
            "score": outcome.score,  # the primary metric; it decides the tier
            "metric": cfg.primary_metric,
            "cosine": outcome.cosine,
            "coverage": outcome.coverage,
            "tier": outcome.tier,
            "tier_label": TIER_LABELS[outcome.tier],
            "matched_skills": {
                "core": pick(outcome.matched_core),
                "secondary": pick(outcome.matched_secondary),
            },
            "missing_skills": {
                "core": pick(outcome.missing_core),
                "secondary": pick(outcome.missing_secondary),
            },
            # Matched skills that also come from a completed course (self-reported, not verified).
            "course_linked_matched": pick(match.course_linked),
            "eligibility": match.eligibility,
            "scoring_version": cfg.scoring_version,
            "ranking": ranking_to_dict(match, cfg),
        },
    }   
