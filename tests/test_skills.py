"""Tests for skill loading, validation, and trigger collisions."""

from __future__ import annotations

from pathlib import Path

from cc_tools.skill_loader import load_skills, parse_skill
from cc_tools.triggers import extract_trigger_terms, find_collisions
from cc_tools.validator import validate_all


def _write_skill(root: Path, name: str, frontmatter: str, body: str = "Body content here.") -> None:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(f"---\n{frontmatter}\n---\n\n{body}", encoding="utf-8")


def test_parse_well_formed_skill(tmp_path: Path) -> None:
    _write_skill(
        tmp_path,
        "alpha",
        "name: alpha\ndescription: A reasonably long description for the alpha skill.",
    )
    skill = parse_skill(tmp_path / "alpha" / "SKILL.md")
    assert skill.name == "alpha"
    assert skill.parse_error is None
    assert "Body content" in skill.body


def test_validator_flags_missing_fields_and_name_mismatch(tmp_path: Path) -> None:
    _write_skill(tmp_path, "good", "name: good\ndescription: A reasonably long description here.")
    _write_skill(tmp_path, "no-desc", "name: no-desc")
    _write_skill(tmp_path, "wrong-dir", "name: actually-different\ndescription: long enough description for skill.")

    skills = load_skills(tmp_path)
    issues = validate_all(skills)
    messages = {(i.skill, i.severity, i.message) for i in issues}

    assert any("missing required key: description" in m for _, _, m in messages)
    assert any("does not match directory" in m for _, _, m in messages)


def test_validator_flags_missing_frontmatter(tmp_path: Path) -> None:
    d = tmp_path / "raw"
    d.mkdir()
    (d / "SKILL.md").write_text("Just a body, no frontmatter at all.", encoding="utf-8")
    skills = load_skills(tmp_path)
    issues = validate_all(skills)
    assert any("frontmatter" in i.message.lower() for i in issues)


def test_extract_trigger_terms_picks_up_quoted_phrases() -> None:
    desc = 'TRIGGER when user says "review", "PR", or "리뷰". Ignore plain words.'
    terms = extract_trigger_terms(desc)
    assert terms == {"review", "pr", "리뷰"}


def test_find_collisions_across_skills(tmp_path: Path) -> None:
    _write_skill(
        tmp_path, "a", 'name: a\ndescription: TRIGGER when user says "build" or "ship".'
    )
    _write_skill(
        tmp_path, "b", 'name: b\ndescription: Auto-trigger on "build" requests.'
    )
    _write_skill(
        tmp_path, "c", 'name: c\ndescription: Handles "deploy" only.'
    )
    skills = load_skills(tmp_path)
    cols = find_collisions(skills)
    terms = {c.term: sorted(c.skills) for c in cols}
    assert terms == {"build": ["a", "b"]}
