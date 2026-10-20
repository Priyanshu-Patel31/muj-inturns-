"""Matching use cases: score a student against roles and keep a snapshot in match_results."""
import hashlib
import json
import logging
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.matching.engine import MatchConfig, MatchOutcome, eligibility, score_match
from app.matching.models import MatchResult
from app.roles import repository as roles_repository
from app.roles import service as roles_service
from app.roles.models import Role
from app.students.models import Student
from app.students.skill_service import collect_skills

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class RoleMatch:
    role: Role
    outcome: MatchOutcome
    eligibility: dict
    course_linked: frozenset[int]  # matched skill ids that also have a course source
    student_skills: frozenset[int]  # every skill id the student has (used by gap planning)

def split_role_skills(role: Role) -> tuple[set[int], set[int]]:
    core = {link.skill_id for link in role.skill_links if link.is_core}
    secondary = {link.skill_id for link in role.skill_links if not link.is_core}
    return core, secondary


def _input_hash(cfg: MatchConfig, core: set[int], secondary: set[int], student: set[int]) -> str:
    payload = {
        "cfg": cfg.fingerprint(),
        "core": sorted(core),
        "secondary": sorted(secondary),
        "student": sorted(student),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _dec(value: float) -> Decimal:
    return Decimal(str(value))


def _persist_snapshot(db: Session, student: Student, rows: list[dict]) -> None:
    """Upsert rows whose inputs changed. Best effort: a failure must not break the response.

    A GET that writes is unusual; it is safe here because the response never reads the
    snapshot back, and the upsert is idempotent (two racing requests write the same values).
    """
    try:
        stmt = select(MatchResult.role_id, MatchResult.input_hash).where(
            MatchResult.student_id == student.id
        )
        known = {role_id: input_hash for role_id, input_hash in db.execute(stmt)}
        changed = sorted(
            (row for row in rows if known.get(row["role_id"]) != row["input_hash"]),
            key=lambda row: row["role_id"],  # same lock order for every request
        )
        if changed:
            upsert = mysql_insert(MatchResult.__table__)
            upsert = upsert.on_duplicate_key_update(
                cosine_score=upsert.inserted.cosine_score,
                coverage_score=upsert.inserted.coverage_score,
                final_score=upsert.inserted.final_score,
                tier=upsert.inserted.tier,
                breakdown=upsert.inserted.breakdown,
                input_hash=upsert.inserted.input_hash,
                scoring_version=upsert.inserted.scoring_version,
                computed_at=func.now(),
            )
            db.execute(upsert, changed)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        log.warning("Match snapshot not saved", exc_info=True)  # engine hides SQL parameters


def score_roles(db: Session, student: Student, roles: list[Role], cfg: MatchConfig) -> list[RoleMatch]:
    skills = collect_skills(db, student)
    have = {skill["id"] for skill in skills}
    course_linked = {skill["id"] for skill in skills if skill["sources"]["courses"]}

    matches: list[RoleMatch] = []
    rows: list[dict] = []
    for role in roles:
        core, secondary = split_role_skills(role)
        outcome = score_match(core, secondary, have, cfg)
        status = eligibility(
            min_cgpa=role.min_cgpa,
            required_branch=role.required_branch,
            cgpa=student.cgpa,
            branch=student.branch,
        )
        matches.append(RoleMatch(role, outcome, status, outcome.matched_ids & course_linked, frozenset(have)))
        rows.append(
            {
                "student_id": student.id,
                "role_id": role.id,
                "cosine_score": _dec(outcome.cosine),
                "coverage_score": _dec(outcome.coverage),
                "final_score": _dec(outcome.score),
                "tier": outcome.tier,
                "breakdown": outcome.breakdown(),
                "input_hash": _input_hash(cfg, core, secondary, have),
                "scoring_version": cfg.scoring_version,
            }
        )
    _persist_snapshot(db, student, rows)
    return matches


def recommend_roles(
    db: Session,
    student: Student,
    cfg: MatchConfig,
    *,
    tier: int | None = None,
    eligible_only: bool = False,
) -> list[RoleMatch]:
    """All active roles, best first. Ties: higher coverage, then newer role."""
    matches = score_roles(db, student, roles_repository.list_all_active(db), cfg)
    matches.sort(key=lambda m: (-m.outcome.score, -m.outcome.coverage, -m.role.id))
    if tier is not None:
        matches = [m for m in matches if m.outcome.tier == tier]
    if eligible_only:
        matches = [m for m in matches if m.eligibility["eligible"]]
    return matches


def match_for_role(db: Session, student: Student, role_id: int, cfg: MatchConfig) -> RoleMatch:
    role = roles_service.get_active_role(db, role_id)  # 404 for closed or missing roles
    return score_roles(db, student, [role], cfg)[0]