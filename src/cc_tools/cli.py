"""Typer CLI for cc-tools."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from datetime import date, timedelta

from .sessions import (
    DEFAULT_PROJECTS_DIR,
    aggregate,
    filter_events,
    parse_all,
)
from .skill_loader import load_skills
from .triggers import find_collisions
from .validator import validate_all

app = typer.Typer(help="Tooling for Claude Code skills and sessions.")
console = Console()

DEFAULT_SKILLS_DIRS = [
    Path.home() / ".claude" / "skills",
    Path.cwd() / ".claude" / "skills",
]

SEVERITY_STYLE = {"error": "bold red", "warning": "yellow", "info": "dim"}


def _resolve_dirs(dirs: list[Path] | None) -> list[Path]:
    if dirs:
        return [d for d in dirs if d.exists()]
    return [d for d in DEFAULT_SKILLS_DIRS if d.exists()]


@app.command()
def validate(
    skills_dirs: list[Path] = typer.Argument(
        None, help="Skills directories. Defaults to ~/.claude/skills and ./.claude/skills."
    ),
    fail_on: str = typer.Option(
        "error", "--fail-on", help="error | warning — exit code 1 if issues at this severity exist."
    ),
) -> None:
    """Validate SKILL.md frontmatter across one or more skills directories."""
    dirs = _resolve_dirs(skills_dirs)
    if not dirs:
        console.print("[red]No skills directories found.[/red]")
        raise typer.Exit(code=2)

    all_issues = []
    for d in dirs:
        skills = load_skills(d)
        console.print(f"[bold]Loaded {len(skills)} skills from {d}[/bold]")
        issues = validate_all(skills)
        for i in issues:
            all_issues.append((d, i))

    if not all_issues:
        console.print("[green]✓ no issues[/green]")
        return

    table = Table(title="Skill issues", show_header=True, header_style="bold")
    table.add_column("Severity")
    table.add_column("Skill", style="cyan")
    table.add_column("Issue")
    table.add_column("Source", style="dim")
    for d, issue in all_issues:
        style = SEVERITY_STYLE.get(issue.severity, "")
        table.add_row(f"[{style}]{issue.severity}[/{style}]", issue.skill, issue.message, str(d))
    console.print(table)

    threshold = {"error": ("error",), "warning": ("error", "warning")}[fail_on]
    if any(i.severity in threshold for _, i in all_issues):
        raise typer.Exit(code=1)


@app.command()
def collisions(
    skills_dirs: list[Path] = typer.Argument(None),
) -> None:
    """Find quoted trigger phrases that appear in multiple skill descriptions."""
    dirs = _resolve_dirs(skills_dirs)
    if not dirs:
        console.print("[red]No skills directories found.[/red]")
        raise typer.Exit(code=2)

    all_skills = []
    for d in dirs:
        all_skills.extend(load_skills(d))

    cols = find_collisions(all_skills)
    if not cols:
        console.print("[green]✓ no trigger phrase collisions[/green]")
        return

    table = Table(title="Trigger phrase collisions", show_header=True, header_style="bold")
    table.add_column('Phrase ("quoted")', style="magenta")
    table.add_column("Skills", style="cyan")
    for c in cols:
        table.add_row(c.term, ", ".join(c.skills))
    console.print(table)


@app.command()
def list_skills(skills_dirs: list[Path] = typer.Argument(None)) -> None:
    """List all discovered skills with their descriptions."""
    dirs = _resolve_dirs(skills_dirs)
    table = Table(title="Skills", show_header=True, header_style="bold")
    table.add_column("Name", style="cyan")
    table.add_column("Source", style="dim")
    table.add_column("Description", overflow="fold")
    for d in dirs:
        for s in load_skills(d):
            table.add_row(s.name or s.dir_name, str(d), (s.description or "")[:200])
    console.print(table)


def _fmt_int(n: int) -> str:
    return f"{n:,}"


@app.command()
def sessions(
    projects_dir: Path = typer.Option(
        DEFAULT_PROJECTS_DIR, "--projects-dir", "-p", help="Claude projects directory."
    ),
    by: str = typer.Option("day", "--by", "-b", help="day | model | project | session"),
    days: int = typer.Option(
        0, "--days", "-d", help="Limit to the last N days (0 = no limit)."
    ),
    no_subagents: bool = typer.Option(
        False, "--no-subagents", help="Exclude subagent traffic from the aggregation."
    ),
    top: int = typer.Option(20, "--top", "-n", help="Show only the top N rows."),
) -> None:
    """Aggregate Claude Code session token usage from JSONL logs."""
    if not projects_dir.exists():
        console.print(f"[red]No such directory: {projects_dir}[/red]")
        raise typer.Exit(code=1)

    console.print(f"[bold]Scanning {projects_dir}[/bold]")
    events = parse_all(projects_dir)
    since = date.today() - timedelta(days=days) if days > 0 else None
    events = filter_events(events, since=since, include_subagents=not no_subagents)

    if not events:
        console.print("[yellow]No assistant events with usage data found.[/yellow]")
        return

    aggs = aggregate(events, by=by)
    aggs.sort(key=lambda a: a.total_tokens, reverse=True)
    aggs = aggs[:top]

    table = Table(
        title=f"Session usage by {by}  ({len(events)} messages, last {days or '∞'} days)",
        show_header=True,
        header_style="bold",
    )
    table.add_column(by.title(), style="cyan")
    table.add_column("Sessions", justify="right")
    table.add_column("Messages", justify="right")
    table.add_column("Input", justify="right")
    table.add_column("Output", justify="right", style="green")
    table.add_column("Cache read", justify="right", style="dim")
    table.add_column("Cache create", justify="right", style="dim")
    table.add_column("Total", justify="right", style="bold")

    for a in aggs:
        table.add_row(
            a.label,
            _fmt_int(len(a.sessions)),
            _fmt_int(a.messages),
            _fmt_int(a.input_tokens),
            _fmt_int(a.output_tokens),
            _fmt_int(a.cache_read_tokens),
            _fmt_int(a.cache_creation_tokens),
            _fmt_int(a.total_tokens),
        )
    console.print(table)


@app.command()
def version() -> None:
    from . import __version__
    console.print(f"cc-tools {__version__}")


if __name__ == "__main__":
    app()
