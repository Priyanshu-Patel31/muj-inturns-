"""Find dictionary skills mentioned in resume text. Pure: no database, no Flask.

Matching rules (chosen for precision, because a wrong suggestion wastes the student's time):
  * a term only matches as a whole token: "Java" does not match inside "JavaScript",
    "SQL" does not match inside "MySQL", and "C" does not match the start of "C++" or "C#";
  * terms of one or two characters ("C", "ML") are matched case-sensitively, longer terms are not;
  * a space inside a term matches any run of whitespace, so "Machine\\nLearning" split across
    a PDF line break is still found.
Terms are escaped before they are put in a pattern, and the pattern is a plain alternation of
literals, so a hostile dictionary entry or resume cannot cause catastrophic backtracking.
"""
import re
from collections import defaultdict
from dataclasses import dataclass

SHORT_TERM_LENGTH = 2  # terms up to this long are case-sensitive
_BOUNDARY_CHARS = "A-Za-z0-9+#"


@dataclass(frozen=True)
class SkillMention:
    skill_id: int
    mentions: int
    matched_terms: tuple[str, ...]  # the dictionary spellings that were found, sorted


def _term_pattern(term: str) -> str:
    escaped = re.sub(r"(?:\\ )+", r"\\s+", re.escape(term))  # spaces match any whitespace
    return escaped if len(term) <= SHORT_TERM_LENGTH else f"(?i:{escaped})"


def _lookup_key(term: str) -> str:
    key = " ".join(term.split())
    return key if len(key) <= SHORT_TERM_LENGTH else key.lower()


def find_skill_mentions(text: str, terms: list[tuple[int, str]]) -> list[SkillMention]:
    """terms: (skill_id, spelling) pairs, i.e. every skill name and alias. Most-mentioned first."""
    cleaned = [(skill_id, term.strip()) for skill_id, term in terms if term.strip()]
    if not text or not cleaned:
        return []
    lookup = {_lookup_key(term): (skill_id, term) for skill_id, term in cleaned}
    ordered = sorted({term for _, term in cleaned}, key=lambda t: (-len(t), t))  # longest first: C++ before C
    pattern = re.compile(
        f"(?<![{_BOUNDARY_CHARS}])(?:{'|'.join(_term_pattern(t) for t in ordered)})(?![{_BOUNDARY_CHARS}])"
    )

    counts: dict[int, int] = defaultdict(int)
    spellings: dict[int, set[str]] = defaultdict(set)
    for match in pattern.finditer(text):
        entry = lookup.get(_lookup_key(match.group(0)))
        if entry is not None:
            counts[entry[0]] += 1
            spellings[entry[0]].add(entry[1])
    found = [SkillMention(sid, counts[sid], tuple(sorted(spellings[sid]))) for sid in counts]
    return sorted(found, key=lambda m: (-m.mentions, m.skill_id))