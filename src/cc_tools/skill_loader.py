"""Load skill metadata from <skills-dir>/<name>/SKILL.md frontmatter."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\s*\n?", re.DOTALL)


@dataclass
class Skill:
    dir_name: str
    path: Path
    frontmatter: dict[str, Any] = field(default_factory=dict)
    body: str = ""
    parse_error: str | None = None

    @property
    def name(self) -> str | None:
        v = self.frontmatter.get("name")
        return str(v) if v is not None else None

    @property
    def description(self) -> str | None:
        v = self.frontmatter.get("description")
        return str(v) if v is not None else None


def parse_skill(path: Path) -> Skill:
    text = path.read_text(encoding="utf-8")
    m = _FRONTMATTER_RE.match(text)
    skill = Skill(dir_name=path.parent.name, path=path)
    if not m:
        skill.parse_error = "missing YAML frontmatter (--- ... ---)"
        skill.body = text
        return skill
    try:
        loaded = yaml.safe_load(m.group(1)) or {}
        if not isinstance(loaded, dict):
            skill.parse_error = "frontmatter is not a mapping"
        else:
            skill.frontmatter = loaded
    except yaml.YAMLError as exc:
        skill.parse_error = f"YAML error: {exc}"
    skill.body = text[m.end() :]
    return skill


def load_skills(skills_dir: Path) -> list[Skill]:
    skills: list[Skill] = []
    for d in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        candidate = d / "SKILL.md"
        if candidate.exists():
            skills.append(parse_skill(candidate))
    return skills
