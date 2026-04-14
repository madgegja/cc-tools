"""Static checks for skill frontmatter and structure."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .skill_loader import Skill

Severity = Literal["error", "warning", "info"]

DESCRIPTION_MIN = 30
DESCRIPTION_MAX = 600


@dataclass(frozen=True)
class Issue:
    severity: Severity
    skill: str
    message: str


def validate_skill(skill: Skill) -> list[Issue]:
    issues: list[Issue] = []
    label = skill.name or skill.dir_name

    if skill.parse_error:
        issues.append(Issue("error", label, skill.parse_error))
        return issues

    if not skill.name:
        issues.append(Issue("error", label, "frontmatter missing required key: name"))
    elif skill.name != skill.dir_name:
        issues.append(
            Issue(
                "warning",
                label,
                f"frontmatter name '{skill.name}' does not match directory '{skill.dir_name}'",
            )
        )

    if not skill.description:
        issues.append(Issue("error", label, "frontmatter missing required key: description"))
    else:
        n = len(skill.description)
        if n < DESCRIPTION_MIN:
            issues.append(
                Issue("warning", label, f"description is short ({n} chars < {DESCRIPTION_MIN})")
            )
        elif n > DESCRIPTION_MAX:
            issues.append(
                Issue("warning", label, f"description is long ({n} chars > {DESCRIPTION_MAX})")
            )

    if skill.body.strip() == "":
        issues.append(Issue("warning", label, "skill body is empty"))

    allowed = skill.frontmatter.get("allowed-tools")
    if allowed is not None and not isinstance(allowed, (str, list)):
        issues.append(Issue("error", label, "allowed-tools must be a string or list"))

    return issues


def validate_all(skills: list[Skill]) -> list[Issue]:
    issues: list[Issue] = []
    for s in skills:
        issues.extend(validate_skill(s))
    # cross-skill: duplicate names
    by_name: dict[str, list[str]] = {}
    for s in skills:
        if s.name:
            by_name.setdefault(s.name, []).append(s.dir_name)
    for name, dirs in by_name.items():
        if len(dirs) > 1:
            issues.append(
                Issue("error", name, f"duplicate skill name '{name}' across dirs: {dirs}")
            )
    return issues
