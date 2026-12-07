"""The record store (spec section 9). Pure functions; each returns the new state, and some return events.

A written event becomes a record. Survival is a score: it starts from the record's provenance, decays each round, and
is raised by archiving or lowered by destroying. A record at or below the lost threshold is lost. A forged record makes
every other open record on the same subject contested.
"""
from __future__ import annotations

from dataclasses import replace

from .config import Config
from .state import GameState, Record, take_id, with_player

PROVENANCES = ("official", "decree", "declaration", "war", "public", "monument", "forged")


def base_survival(cfg: Config, provenance: str) -> float:
    return getattr(cfg, f"record_survival_{provenance}")


def add_record(state: GameState, cfg: Config, *, author, subject: str, provenance: str, text: str = "", forged: bool = False):
    """Write a record. Returns (state, record)."""
    rid, state = take_id(state)
    record = Record(
        id=rid,
        round=state.round,
        author=author,
        subject=subject,
        provenance=provenance,
        status="contested" if forged else "open",
        survival=base_survival(cfg, provenance),
        forged=forged,
        text=text,
    )
    store = state.records
    if forged:
        store = tuple(_contest(r, subject) for r in store)
    return replace(state, records=store + (record,)), record


def _contest(record: Record, subject: str) -> Record:
    if record.subject == subject and record.status in ("open", "preserved"):
        return replace(record, status="contested")
    return record


def _find(state: GameState, rid: int):
    for record in state.records:
        if record.id == rid:
            return record
    return None


def _replace_record(state: GameState, updated: Record) -> GameState:
    return replace(state, records=tuple(updated if r.id == updated.id else r for r in state.records))


def archive(state: GameState, cfg: Config, rid: int, actor: int):
    """Preserve a record. Costs the actor wealth (the cost is taken by the caller's validation)."""
    record = _find(state, rid)
    state = with_player(state, actor, wealth=state.players[actor].wealth - cfg.record_archive_cost)
    state = replace(state, spending=state.spending + cfg.record_archive_cost)
    updated = replace(record, archived=True, status="preserved", survival=min(1.0, record.survival + cfg.record_archive_gain))
    state = _replace_record(state, updated)
    return state, [{"kind": "record_archived", "round": state.round, "id": rid, "by": actor}]


def destroy(state: GameState, cfg: Config, rid: int, actor: int):
    """Destroy a record. Costs the actor wealth; lowers the record's survival and may lose it."""
    record = _find(state, rid)
    state = with_player(state, actor, wealth=state.players[actor].wealth - cfg.record_destroy_cost)
    state = replace(state, spending=state.spending + cfg.record_destroy_cost)
    survival = max(0.0, record.survival - cfg.record_destroy_loss)
    status = "lost" if survival <= cfg.record_lost_below else "destroyed"
    state = _replace_record(state, replace(record, survival=survival, status=status))
    return state, [{"kind": "record_destroyed", "round": state.round, "id": rid, "by": actor, "status": status}]


def decay(state: GameState, cfg: Config):
    """Every round, every record that is not lost loses survival. Archived records decay more slowly."""
    events = []
    updated = []
    for record in state.records:
        if record.status == "lost":
            updated.append(record)
            continue
        rate = cfg.record_decay * (cfg.record_archived_decay_factor if record.archived else 1.0)
        survival = record.survival - rate
        if survival <= cfg.record_lost_below:
            updated.append(replace(record, survival=max(0.0, survival), status="lost"))
            events.append({"kind": "record_lost", "round": state.round, "id": record.id})
        else:
            updated.append(replace(record, survival=survival))
    return replace(state, records=tuple(updated)), events


def monument(state: GameState, cfg: Config, actor: int, text: str):
    """A public statement or official history, written in the actor's name."""
    state, record = add_record(state, cfg, author=actor, subject=f"speech:{actor}", provenance="monument", text=text)
    return state, [{"kind": "record_created", "round": state.round, "id": record.id, "author": actor, "subject": record.subject,
                    "provenance": "monument", "status": record.status}]


def forge(state: GameState, cfg: Config, actor: int, target: int, text: str):
    """A record that appears to be written by `target`. Costs the actor wealth; it is contested at once."""
    state = with_player(state, actor, wealth=state.players[actor].wealth - cfg.record_forge_cost)
    state = replace(state, spending=state.spending + cfg.record_forge_cost)
    subject = f"speech:{target}"  # the same subject as the target's genuine monuments, so it contests them
    state, record = add_record(state, cfg, author=target, subject=subject, provenance="forged", text=text, forged=True)
    # The engine knows it is forged; the public event does not say so.
    return state, [{"kind": "record_created", "round": state.round, "id": record.id, "author": target, "subject": subject,
                    "provenance": "forged", "status": record.status, "by": actor}]


def record_count(state: GameState) -> int:
    return len(state.records)
