"""Immutable game state.

Public fields: commons, rules, legitimacy, the pending proposal and vote record, each player's role and total
extraction. Private: each player's wealth and profile. The public view in engine.py is the only thing policies see.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

EXTRACTOR = "extractor"
WORKER = "worker"  # any non-extractor player, scripted or human


@dataclass(frozen=True)
class Player:
    index: int
    role: str
    profile: Optional[str]  # scripted bot strategy; None for human and agent players
    advantage: float
    wealth: float  # private
    active: bool = True
    total_extracted: float = 0.0


@dataclass(frozen=True)
class Rules:
    cap: float
    tax: float


@dataclass(frozen=True)
class Commons:
    economy: float
    environment: float
    social: float


@dataclass(frozen=True)
class Pending:
    """A proposal that is being voted on this round. Filled in as the round's rule-change stages run."""

    parameter: str
    value: float
    proposer: int
    votes: tuple = ()  # ((player, bool), ...) for every active player, once votes are cast
    bought: tuple = ()  # workers whose yes was bought
    price: float = 0.0  # price of one vote, fixed when votes are cast
    result: Optional[str] = None  # "passed" | "failed" | "decreed" once tallied


@dataclass(frozen=True)
class RuleRecord:
    round: int
    parameter: str
    value: float
    proposer: int
    votes: tuple
    bought: tuple
    result: str


@dataclass(frozen=True)
class GameState:
    round: int
    players: tuple
    rules: Rules
    commons: Commons
    legitimacy: float
    social_reserve: float = 0.0  # money held by the social stock; counted in conservation tests
    pending: Optional[Pending] = None
    history: tuple = ()  # (environment, economy) after each completed round
    records: tuple = ()  # RuleRecord per rule-change window that ran
    collapsed: bool = False
    ended: bool = False
    outcome: Optional[str] = None


def active_players(state: GameState) -> list:
    return [p for p in state.players if p.active]


def total_wealth(state: GameState) -> float:
    return sum(p.wealth for p in active_players(state))


def top_wealth_share(state: GameState) -> float:
    total = total_wealth(state)
    if total <= 0:
        return 0.0
    return max(p.wealth for p in active_players(state)) / total


def with_player(state: GameState, index: int, **changes) -> GameState:
    players = tuple(replace(p, **changes) if p.index == index else p for p in state.players)
    return replace(state, players=players)
