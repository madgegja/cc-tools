# cc-tools

Static tooling for Claude Code skills.

## Install

```bash
cd /home/jooyu/cc-tools
uv venv && source .venv/bin/activate
uv pip install -e '.[dev]'
```

## Use

```bash
# Validate all skills in default locations (~/.claude/skills, ./.claude/skills)
cc-tools validate

# Or specify dirs
cc-tools validate ~/.claude/skills /path/to/project/.claude/skills

# Find quoted trigger phrases that appear in multiple skill descriptions
cc-tools collisions

# List discovered skills with descriptions
cc-tools list-skills
```

## Checks

`validate` walks each `<skills-dir>/<name>/SKILL.md`, parses YAML frontmatter, and reports:

- **error**: missing frontmatter, missing `name` or `description`, malformed `allowed-tools`, duplicate skill name across dirs
- **warning**: name ≠ directory name, description too short (<30) or too long (>600), empty body

`collisions` extracts double-quoted phrases from descriptions (treated as trigger keywords) and reports any that appear in more than one skill — useful for catching ambiguous auto-trigger setups.

## Layout

```
src/cc_tools/
  skill_loader.py  # parse SKILL.md + YAML frontmatter
  validator.py     # static checks → Issue list
  triggers.py      # quoted-phrase extraction + collision detection
  cli.py           # typer: validate | collisions | list-skills | version
```
