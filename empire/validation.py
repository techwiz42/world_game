"""Checks an action against the schema and the stage before it may change state.

validate() returns None when the action is acceptable, or the reason it is not. It never changes anything. A rejected
action leaves the state as it was; the engine records the reason in the log.
"""
from __future__ import annotations

import math
from typing import Optional

from .actions import DECREE, PROPOSE, PURCHASE, STAGES, VOTE, Action
from .config import Config
from .state import EXTRACTOR, WORKER, GameState, total_wealth

RESERVED = ("war", "message", "alliance")
ALLOWED = {
    PROPOSE: {"extraction_rate", "gift_fraction", "proposal"},
    VOTE: {"vote"},
    PURCHASE: {"purchases"},
    DECREE: {"decree"},
}


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _is_fraction(x) -> bool:
    return _is_number(x) and 0.0 <= x <= 1.0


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
    return used


def validate(stage: str, index, action, state: GameState, cfg: Config) -> Optional[str]:
    if stage not in STAGES:
        return f"unknown stage {stage!r}"
    if not isinstance(action, Action):
        return "the submission is not an action"
    if not (isinstance(index, int) and not isinstance(index, bool) and 0 <= index < len(state.players)):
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
        return _check_propose(action, cfg)
    if state.pending is None:
        return "no proposal is pending"
    if stage == VOTE:
        return None if action.vote is None or isinstance(action.vote, bool) else "a vote is yes or no"
    if stage == PURCHASE:
        return _check_purchase(index, action, state)
    return _check_decree(index, action, state, cfg)


def _check_propose(action: Action, cfg: Config) -> Optional[str]:
    if not _is_fraction(action.extraction_rate):
        return "the extraction rate must be a number from 0 to 1"
    if not _is_fraction(action.gift_fraction):
        return "the gift must be a fraction from 0 to 1"
    if action.proposal is None:
        return None
    proposal = action.proposal
    if proposal.parameter not in ("cap", "tax"):
        return "a proposal changes the cap or the tax"
    if not _is_number(proposal.value):
        return "a proposed value must be a number"
    low, high = (cfg.cap_min, cfg.cap_max) if proposal.parameter == "cap" else (cfg.tax_min, cfg.tax_max)
    if not low <= proposal.value <= high:
        return f"a proposed {proposal.parameter} must be from {low} to {high}"
    return None


def _check_purchase(index: int, action: Action, state: GameState) -> Optional[str]:
    if not action.purchases:
        return None
    if state.players[index].role != EXTRACTOR:
        return "only an extractor may buy votes"
    targets = tuple(action.purchases)
    if not all(isinstance(t, int) and not isinstance(t, bool) for t in targets):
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
