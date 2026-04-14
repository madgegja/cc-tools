"""Parse Claude Code session JSONL logs and aggregate usage."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Iterator

DEFAULT_PROJECTS_DIR = Path.home() / ".claude" / "projects"


@dataclass
class MessageEvent:
    session_id: str
    project_dir: str
    timestamp: datetime
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0
    is_subagent: bool = False
    source_file: str = ""

    @property
    def total_tokens(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_tokens
            + self.cache_creation_tokens
        )


def iter_jsonl(root: Path) -> Iterator[Path]:
    yield from sorted(root.rglob("*.jsonl"))


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_file(path: Path) -> Iterator[MessageEvent]:
    """Yield one MessageEvent per assistant message line that carries usage."""
    project_dir = path.parent.name
    is_subagent = "subagents" in path.parts
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("type") != "assistant":
                continue
            msg = obj.get("message") or {}
            usage = msg.get("usage") or {}
            ts = _parse_ts(obj.get("timestamp"))
            if not ts:
                continue
            yield MessageEvent(
                session_id=obj.get("sessionId") or path.stem,
                project_dir=project_dir,
                timestamp=ts,
                model=str(msg.get("model") or "unknown"),
                input_tokens=int(usage.get("input_tokens") or 0),
                output_tokens=int(usage.get("output_tokens") or 0),
                cache_read_tokens=int(usage.get("cache_read_input_tokens") or 0),
                cache_creation_tokens=int(usage.get("cache_creation_input_tokens") or 0),
                is_subagent=is_subagent,
                source_file=str(path),
            )


def parse_all(root: Path = DEFAULT_PROJECTS_DIR) -> list[MessageEvent]:
    events: list[MessageEvent] = []
    for path in iter_jsonl(root):
        events.extend(parse_file(path))
    return events


@dataclass
class Aggregate:
    label: str
    messages: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0
    sessions: set[str] = field(default_factory=set)

    def add(self, e: MessageEvent) -> None:
        self.messages += 1
        self.input_tokens += e.input_tokens
        self.output_tokens += e.output_tokens
        self.cache_read_tokens += e.cache_read_tokens
        self.cache_creation_tokens += e.cache_creation_tokens
        self.sessions.add(e.session_id)

    @property
    def total_tokens(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_tokens
            + self.cache_creation_tokens
        )


def aggregate(events: Iterable[MessageEvent], by: str = "day") -> list[Aggregate]:
    """by: day | model | project | session"""
    bucket: dict[str, Aggregate] = {}
    for e in events:
        key = _key_for(e, by)
        agg = bucket.setdefault(key, Aggregate(label=key))
        agg.add(e)
    return sorted(bucket.values(), key=lambda a: a.label)


def _key_for(e: MessageEvent, by: str) -> str:
    if by == "day":
        return e.timestamp.date().isoformat()
    if by == "model":
        return e.model
    if by == "project":
        return e.project_dir
    if by == "session":
        return e.session_id
    raise ValueError(f"unknown aggregation key: {by}")


def filter_events(
    events: Iterable[MessageEvent],
    *,
    since: date | None = None,
    until: date | None = None,
    include_subagents: bool = True,
) -> list[MessageEvent]:
    out = []
    for e in events:
        d = e.timestamp.date()
        if since and d < since:
            continue
        if until and d > until:
            continue
        if not include_subagents and e.is_subagent:
            continue
        out.append(e)
    return out
