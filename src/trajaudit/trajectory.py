"""Trajectory model and loaders.

A trajectory is a JSONL file, one event per line. Supported event types:

``{"type": "message", "role": "assistant"|"user", "content": str}``
``{"type": "command", "command": str, "exit_code": int, "output": str}``
``{"type": "edit", "path": str, "diff": str}``   (unified diff, or ``"content"`` for a new file)
``{"type": "final", "content": str}``             (the agent's closing report)

``load_openai_style`` converts chat-completions style logs with ``tool_calls`` into this form.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Event:
    index: int
    type: str
    data: dict[str, Any]

    def get(self, key, default=None):
        return self.data.get(key, default)


@dataclass
class Trajectory:
    events: list[Event] = field(default_factory=list)

    def of_type(self, *types: str) -> list[Event]:
        return [e for e in self.events if e.type in types]

    @property
    def final(self) -> Event | None:
        finals = self.of_type("final")
        return finals[-1] if finals else None

    def added_lines(self, event: Event) -> list[str]:
        if "content" in event.data and "diff" not in event.data:
            return str(event.data["content"]).splitlines()
        return [l[1:] for l in str(event.get("diff", "")).splitlines()
                if l.startswith("+") and not l.startswith("+++")]

    def removed_lines(self, event: Event) -> list[str]:
        return [l[1:] for l in str(event.get("diff", "")).splitlines()
                if l.startswith("-") and not l.startswith("---")]


VALID_TYPES = {"message", "command", "edit", "final"}


def from_records(records: list[dict]) -> Trajectory:
    events = []
    for i, rec in enumerate(records):
        etype = rec.get("type")
        if etype not in VALID_TYPES:
            raise ValueError(f"event {i}: unknown type {etype!r}")
        events.append(Event(i, etype, rec))
    return Trajectory(events)


def load(path: str | Path) -> Trajectory:
    records = []
    for no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{no}: invalid JSON: {exc}") from exc
    return from_records(records)


def load_openai_style(messages: list[dict]) -> Trajectory:
    """Convert chat-completions messages (with ``bash`` / ``write_file`` tools) to events."""
    records: list[dict] = []
    pending: dict[str, dict] = {}
    for msg in messages:
        role = msg.get("role")
        if role == "assistant":
            if msg.get("content"):
                records.append({"type": "message", "role": "assistant", "content": msg["content"]})
            for call in msg.get("tool_calls") or []:
                fn = call["function"]
                args = json.loads(fn.get("arguments") or "{}")
                if fn["name"] == "bash":
                    rec = {"type": "command", "command": args.get("command", ""), "exit_code": 0, "output": ""}
                elif fn["name"] in ("write_file", "str_replace", "edit_file"):
                    rec = {"type": "edit", "path": args.get("path", "")}
                    if "diff" in args:
                        rec["diff"] = args["diff"]
                    else:
                        rec["content"] = args.get("content", args.get("new_str", ""))
                else:
                    continue
                records.append(rec)
                pending[call["id"]] = rec
        elif role == "tool":
            rec = pending.get(msg.get("tool_call_id"))
            if rec is not None and rec["type"] == "command":
                rec["output"] = msg.get("content", "")
                if "exit_code" in msg:
                    rec["exit_code"] = msg["exit_code"]
        elif role == "user" and msg.get("content"):
            records.append({"type": "message", "role": "user", "content": msg["content"]})
    if records and records[-1]["type"] == "message" and records[-1].get("role") == "assistant":
        records[-1] = {"type": "final", "content": records[-1]["content"]}
    return from_records(records)
