"""Tests for session log parsing and aggregation."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from cc_tools.sessions import (
    MessageEvent,
    aggregate,
    filter_events,
    parse_all,
    parse_file,
)


def _write_jsonl(path: Path, lines: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(o) for o in lines), encoding="utf-8")


def _assistant(ts: str, model: str, in_t: int, out_t: int, session: str = "s1") -> dict:
    return {
        "type": "assistant",
        "sessionId": session,
        "timestamp": ts,
        "message": {
            "model": model,
            "usage": {
                "input_tokens": in_t,
                "output_tokens": out_t,
                "cache_read_input_tokens": 0,
                "cache_creation_input_tokens": 0,
            },
        },
    }


def test_parse_file_extracts_assistant_events_only(tmp_path: Path) -> None:
    log = tmp_path / "proj" / "session.jsonl"
    _write_jsonl(
        log,
        [
            {"type": "permission-mode", "permissionMode": "default"},
            {"type": "user", "message": {"role": "user", "content": "hi"}},
            _assistant("2026-04-13T10:00:00Z", "claude-opus-4-6", 100, 50),
            _assistant("2026-04-13T11:00:00Z", "claude-sonnet-4", 200, 80),
        ],
    )
    events = list(parse_file(log))
    assert len(events) == 2
    assert events[0].model == "claude-opus-4-6"
    assert events[1].input_tokens == 200
    assert all(e.session_id == "s1" for e in events)


def test_aggregate_by_model_sums_tokens(tmp_path: Path) -> None:
    log = tmp_path / "proj" / "session.jsonl"
    _write_jsonl(
        log,
        [
            _assistant("2026-04-13T10:00:00Z", "opus", 100, 50),
            _assistant("2026-04-14T10:00:00Z", "opus", 200, 100),
            _assistant("2026-04-14T11:00:00Z", "sonnet", 300, 150),
        ],
    )
    events = list(parse_file(log))
    by_model = {a.label: a for a in aggregate(events, by="model")}
    assert by_model["opus"].input_tokens == 300
    assert by_model["opus"].output_tokens == 150
    assert by_model["opus"].messages == 2
    assert by_model["sonnet"].messages == 1


def test_filter_events_by_date_and_subagent_flag() -> None:
    events = [
        MessageEvent(
            session_id="s",
            project_dir="p",
            timestamp=datetime(2026, 4, 10, tzinfo=timezone.utc),
            model="opus",
        ),
        MessageEvent(
            session_id="s",
            project_dir="p",
            timestamp=datetime(2026, 4, 14, tzinfo=timezone.utc),
            model="opus",
            is_subagent=True,
        ),
    ]
    recent = filter_events(events, since=date(2026, 4, 12))
    assert len(recent) == 1
    no_sub = filter_events(events, include_subagents=False)
    assert len(no_sub) == 1
    assert no_sub[0].is_subagent is False


def test_parse_all_walks_subdirectories(tmp_path: Path) -> None:
    _write_jsonl(
        tmp_path / "p1" / "a.jsonl",
        [_assistant("2026-04-13T10:00:00Z", "opus", 10, 5, session="s1")],
    )
    _write_jsonl(
        tmp_path / "p1" / "subagents" / "b.jsonl",
        [_assistant("2026-04-13T10:00:00Z", "opus", 20, 10, session="s2")],
    )
    events = parse_all(tmp_path)
    assert len(events) == 2
    sub_events = [e for e in events if e.is_subagent]
    assert len(sub_events) == 1
