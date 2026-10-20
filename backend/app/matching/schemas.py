"""Response shape for a match."""
from app.matching.engine import TIER_LABELS, MatchConfig
from app.matching.service import RoleMatch
from app.roles.schemas import role_to_dict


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
        },
    }   
