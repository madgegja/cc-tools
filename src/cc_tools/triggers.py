"""Extract trigger keywords from skill descriptions and detect collisions."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from .skill_loader import Skill

# Phrases inside double quotes are treated as explicit trigger keywords.
_QUOTED = re.compile(r'"([^"]{2,40})"')
# After "TRIGGER" / "Use when" / "auto-apply" etc., grab nearby quoted/listed terms.
_TRIGGER_LEADIN = re.compile(
    r"(?i)\b(?:trigger|use\s+when|auto[-\s]?apply|auto[-\s]?trigger)\b",
)


def extract_trigger_terms(description: str) -> set[str]:
    """Return a normalized set of likely trigger phrases."""
    if not description:
        return set()
    terms: set[str] = set()
    for m in _QUOTED.finditer(description):
        term = m.group(1).strip().lower()
        if term:
            terms.add(term)
    return terms


@dataclass(frozen=True)
class Collision:
    term: str
    skills: list[str]


def find_collisions(skills: list[Skill]) -> list[Collision]:
    by_term: dict[str, list[str]] = defaultdict(list)
    for s in skills:
        if not s.description:
            continue
        for term in extract_trigger_terms(s.description):
            by_term[term].append(s.dir_name)
    collisions = [
        Collision(term=term, skills=sorted(set(owners)))
        for term, owners in by_term.items()
        if len(set(owners)) > 1
    ]
    collisions.sort(key=lambda c: (-len(c.skills), c.term))
    return collisions
