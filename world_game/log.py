"""The append-only event log. Every event is stored in JSON-canonical form, so a log read back from disk compares equal
to the one that was written.
"""
from __future__ import annotations

import json
from pathlib import Path


class EventLog:
    def __init__(self) -> None:
        self.events: list = []

    def append(self, kind: str, **data) -> dict:
        event = json.loads(json.dumps({"kind": kind, **data}, sort_keys=True))
        self.events.append(event)
        return event

    def to_jsonl(self) -> str:
        return "".join(json.dumps(event, sort_keys=True) + "\n" for event in self.events)

    def save(self, path) -> None:
        Path(path).write_text(self.to_jsonl())

    @staticmethod
    def load(path) -> list:
        return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
