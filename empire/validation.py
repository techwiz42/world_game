"""Checks an action against the schema and the stage before it may change state.

validate() checks the shape of an action and what its stage allows. It does not check anything that depends on the state
at the time the action runs: wealth for a mobilization, an open war to withdraw from, a record that still exists. Those
are checked by check_war() and check_record() when the engine executes the action, so a stale submission is refused
with the state as it is then. Every function returns None when acceptable, or the reason. None of them changes state.
"""
from __future__ import annotations

import math
from typing import Optional

from .actions import DECREE, PROPOSE, PURCHASE, RECORD_KINDS, STAGES, VOTE, Action, RecordAction, WarAction
from .config import Config
from .state import EXTRACTOR, WORKER, GameState, open_wars, total_wealth

RESERVED = ("message", "alliance")
ALLOWED = {
    PROPOSE: {"extraction_rate", "gift_fraction", "proposal", "war", "record_actions"},
    VOTE: {"vote"},
    PURCHASE: {"purchases"},
    DECREE: {"decree"},
}
TEXT_LIMIT = 500


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _is_fraction(x) -> bool:
    return _is_number(x) and 0.0 <= x <= 1.0


def _is_index(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _used_fields(action: Action) -> set:
    used = set()
    if action.extraction_rate != 0.0:
        used.add("extraction_rate")
    if action.gift_fraction != 0.0:
        used.add("gift_fraction")
    if action.proposal is not None:
        used.add("proposal")
    if action.vote is not None:
        used.add("vote")
    if action.purchases:
        used.add("purchases")
    if action.decree:
        used.add("decree")
    if action.war is not None:
        used.add("war")
    if action.record_actions:
        used.add("record_actions")
    return used


def validate(stage: str, index, action, state: GameState, cfg: Config) -> Optional[str]:
    if stage not in STAGES:
        return f"unknown stage {stage!r}"
    if not isinstance(action, Action):
        return "the submission is not an action"
    if not (_is_index(index) and 0 <= index < len(state.players)):
        return "there is no such player"
    for name in RESERVED:
        if getattr(action, name) is not None:
            return f"{name} is not part of this version of the engine"
    if not state.players[index].active:
        return "this player is out of the game"
    extra = _used_fields(action) - ALLOWED[stage]
    if extra:
        return f"{', '.join(sorted(extra))} cannot be submitted in the {stage} stage"
    if stage == PROPOSE:
        return _check_propose(action, state, cfg)
    if state.pending is None:
        return "no proposal is pending"
    if stage == VOTE:
        return None if action.vote is None or isinstance(action.vote, bool) else "a vote is yes or no"
    if stage == PURCHASE:
        return _check_purchase(index, action, state)
    return _check_decree(index, action, state, cfg)


def _check_propose(action: Action, state: GameState, cfg: Config) -> Optional[str]:
    if state.collapsed and (action.extraction_rate or action.gift_fraction or action.proposal is not None or action.war is not None):
        return "the commons has collapsed; only records can be made now"
    if not _is_fraction(action.extraction_rate):
        return "the extraction rate must be a number from 0 to 1"
    if not _is_fraction(action.gift_fraction):
        return "the gift must be a fraction from 0 to 1"
    if action.proposal is not None:
        proposal = action.proposal
        if proposal.parameter not in ("cap", "tax"):
            return "a proposal changes the cap or the tax"
        if not _is_number(proposal.value):
            return "a proposed value must be a number"
        low, high = (cfg.cap_min, cfg.cap_max) if proposal.parameter == "cap" else (cfg.tax_min, cfg.tax_max)
        if not low <= proposal.value <= high:
            return f"a proposed {proposal.parameter} must be from {low} to {high}"
    if action.war is not None:
        war = action.war
        if war.declare is not None and not _is_index(war.declare):
            return "war is declared on a player number"
        if not (_is_index(war.mobilize) and 0 <= war.mobilize <= cfg.war_max_mobilize):
            return f"a war may recruit from 0 to {cfg.war_max_mobilize} retainers a round"
        if war.withdraw is not None and not _is_index(war.withdraw):
            return "a war is left by its number"
    for record in action.record_actions:
        reason = _check_record_shape(record)
        if reason:
            return reason
    return None


def _check_record_shape(record) -> Optional[str]:
    if not isinstance(record, RecordAction) or record.kind not in RECORD_KINDS:
        return f"a record action is one of {', '.join(RECORD_KINDS)}"
    if record.kind in ("archive", "destroy") and not _is_index(record.target):
        return f"{record.kind} needs a record number"
    if record.kind == "forge" and not _is_index(record.target):
        return "forge needs the player whose name the record bears"
    if record.kind in ("monument", "forge") and not (0 < len(record.text.strip()) <= TEXT_LIMIT):
        return f"a record needs text of 1 to {TEXT_LIMIT} characters"
    return None


def check_war(index: int, war: WarAction, state: GameState, cfg: Config) -> Optional[str]:
    """Checked at execution, against the state at that moment."""
    if state.collapsed:
        return "the commons has collapsed; there are no wars"
    player = state.players[index]
    if war.mobilize:
        if war.mobilize * cfg.war_mobilize_cost > player.wealth:
            return "not enough wealth to recruit those retainers"
    if war.declare is not None:
        target = war.declare
        if not (0 <= target < len(state.players)):
            return "there is no such player to declare war on"
        if target == index:
            return "a player cannot declare war on itself"
        if not player.can_attack:
            return "this player may not declare war"
        if not state.players[target].active:
            return "that player is out of the game"
        if player.retainers < cfg.war_min_retainers:
            return f"a war needs at least {cfg.war_min_retainers} retainers"
        if any(w.aggressor == index for w in open_wars(state)):
            return "this player is already at war as the aggressor"
        ended = [w.ended for w in state.wars if w.aggressor == index and w.ended is not None]
        if ended and state.round - max(ended) < cfg.war_cooldown:
            return f"a player may declare war again only {cfg.war_cooldown} rounds after its last war"
    if war.withdraw is not None:
        if not any(w.id == war.withdraw and index in (w.aggressor, w.defender) for w in open_wars(state)):
            return "there is no open war of this player's with that number"
    return None


def check_record(index: int, record: RecordAction, state: GameState, cfg: Config) -> Optional[str]:
    """Checked at execution, against the state at that moment."""
    player = state.players[index]
    if record.kind in ("archive", "destroy"):
        match = next((r for r in state.records if r.id == record.target), None)
        if match is None or match.status in ("lost", "destroyed"):
            return "that record is not in the store"
        cost = cfg.record_archive_cost if record.kind == "archive" else cfg.record_destroy_cost
        if player.wealth < cost:
            return f"not enough wealth to {record.kind} a record"
    elif record.kind == "forge":
        target = record.target
        if not (0 <= target < len(state.players)) or not state.players[target].active:
            return "the player whose name the record bears is not in the game"
        if player.wealth < cfg.record_forge_cost:
            return "not enough wealth to forge a record"
    return None


def _check_purchase(index: int, action: Action, state: GameState) -> Optional[str]:
    if not action.purchases:
        return None
    if state.players[index].role != EXTRACTOR:
        return "only an extractor may buy votes"
    targets = tuple(action.purchases)
    if not all(_is_index(t) for t in targets):
        return "a vote is bought from a player number"
    if len(set(targets)) != len(targets):
        return "a vote can be bought only once"
    votes = dict(state.pending.votes)
    for t in targets:
        if not (0 <= t < len(state.players)):
            return "there is no such player"
        target = state.players[t]
        if not target.active or target.role != WORKER:
            return "only the vote of an active worker can be bought"
        if votes.get(t, False):
            return f"player {t} has already voted yes"
    cost = state.pending.price * len(targets)
    if state.players[index].wealth < cost:
        return "not enough wealth to buy those votes"
    return None


def _check_decree(index: int, action: Action, state: GameState, cfg: Config) -> Optional[str]:
    if not action.decree:
        return None
    player = state.players[index]
    pending = state.pending
    if player.role != EXTRACTOR or pending.proposer != index:
        return "only the proposer, an extractor, may decree"
    if pending.result != "failed":
        return "only a failed proposal may be decreed"
    total = total_wealth(state)
    if total <= 0 or player.wealth / total <= cfg.decree_wealth_share:
        return f"a decree needs more than {cfg.decree_wealth_share:.0%} of the wealth"
    return None
