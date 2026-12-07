"""Every random draw in the engine goes through one of these sources.

RecordingSource draws from a seeded generator and logs each draw (label, arguments, value). ReplaySource returns the
logged values in order, and checks that each request matches the log. Phases never draw; the engine draws and passes
the results in.
"""
from __future__ import annotations


class ReplayError(Exception):
    """The log does not match what the engine asked for. Raised instead of guessing."""


class RecordingSource:
    def __init__(self, rng, log) -> None:
        self._rng = rng
        self._log = log

    def uniform(self, label: str, low: float, high: float) -> float:
        value = low + (high - low) * self._rng.random()
        self._log.append("draw", label=label, args=[low, high], value=value)
        return value

    def choice(self, label: str, n: int) -> int:
        value = self._rng.randrange(n)
        self._log.append("draw", label=label, args=[n], value=value)
        return value


class ReplaySource:
    """Returns logged draws in order. Each one is also written to `log`, so the replay's own log can be compared."""

    def __init__(self, events, log=None) -> None:
        self._draws = [event for event in events if event["kind"] == "draw"]
        self._position = 0
        self._log = log

    def _next(self, label: str, args: list):
        if self._position >= len(self._draws):
            raise ReplayError("the log has fewer draws than the replay needs")
        event = self._draws[self._position]
        self._position += 1
        if event["label"] != label or event["args"] != args:
            raise ReplayError(f"draw {self._position}: the log has {event['label']} {event['args']}, the replay asked for {label} {args}")
        if self._log is not None:
            self._log.append("draw", label=label, args=args, value=event["value"])
        return event["value"]

    def uniform(self, label: str, low: float, high: float) -> float:
        return self._next(label, [low, high])

    def choice(self, label: str, n: int) -> int:
        return self._next(label, [n])
