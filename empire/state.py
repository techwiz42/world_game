"""Immutable game state.

Public: commons, rules, legitimacy, the pending proposal and vote record, open wars, the record store (except survival
scores), each player's role, permissions, recruited count, total extraction, and enclave kind.
Private: each player's wealth, retainers, cohesion, holdings, and contribution. Intent is not in the state at all: it
lives in the scripted policy, and it is never written to the log during play.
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
    retainers: float = 0.0  # private: armed retainers (means in war)
    recruited: float = 0.0  # public signal: retainers ever recruited
    cohesion: float = 0.5  # private: social cohesion (will in war)
    land: float = 0.0  # private holdings
    population: float = 0.0
    infrastructure: float = 0.0
    contributed: float = 0.0  # private: money this player has given to the social reserve
    can_attack: bool = False  # public permission: may declare aggressive war
    can_defend: bool = True  # public permission: may be defended by its own side in war
    enclave: Optional[str] = None  # "yacht" or "city" once enclaves form; public
    enclave_reserve: float = 0.0  # private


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
    """A proposal being voted on this round. Filled in as the rule-change stages run."""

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
class War:
    id: int
    aggressor: int
    defender: int
    declared: int  # round
    open: bool = True
    winner: Optional[int] = None  # None for a draw by exhaustion or collapse
    reason: str = ""
    plunder: float = 0.0
    ended: Optional[int] = None  # round


@dataclass(frozen=True)
class Record:
    """A written record. `survival` is a score in [0, 1], not a chance drawn each round (decision 45).
    `forged` is the engine's ground truth; it is never shown in the public view."""

    id: int
    round: int
    author: Optional[int]
    subject: str
    provenance: str  # official | decree | declaration | war | public | monument | forged
    status: str  # open | preserved | destroyed | contested | lost
    survival: float
    forged: bool = False
    archived: bool = False
    text: str = ""


@dataclass(frozen=True)
class GameState:
    round: int
    players: tuple
    rules: Rules
    commons: Commons
    legitimacy: float
    social_reserve: float = 0.0  # money held by the social stock
    pending: Optional[Pending] = None
    history: tuple = ()  # (environment, economy) after each completed round
    vote_record: tuple = ()  # RuleRecord per rule-change window that ran
    wars: tuple = ()  # every War, open and closed, by id
    records: tuple = ()  # the record store, including lost records
    spending: float = 0.0  # wealth spent on mobilization, war upkeep, archives, destruction and forgery
    next_id: int = 0  # counter for war and record ids
    collapsed: bool = False
    collapse_round: Optional[int] = None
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


def open_wars(state: GameState) -> list:
    return [w for w in state.wars if w.open]


def with_player(state: GameState, index: int, **changes) -> GameState:
    players = tuple(replace(p, **changes) if p.index == index else p for p in state.players)
    return replace(state, players=players)


def take_id(state: GameState):
    """Return (id, state) with the id counter advanced. Ids are deterministic, so replay gives the same ids."""
    return state.next_id, replace(state, next_id=state.next_id + 1)
