"""Economy phases of a round (spec section 4), and revolt (section 6).

Each function takes a state and returns a new state (or a new state plus a summary). None of them draws random numbers.
Wealth moves between players and the social reserve; it is never created or destroyed by tax, gifts or revolt.
Extraction moves wealth out of the economy into players' hands.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Mapping, Optional, Sequence

from .config import Config
from .state import EXTRACTOR, Commons, GameState, Player, Rules, active_players, top_wealth_share


def clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


def new_game(cfg: Config, seats: Sequence[tuple], advantages: Sequence[float], wealths: Sequence[float],
             holdings: Sequence[tuple]) -> GameState:
    """holdings[i] is (land, population, infrastructure) for seat i.

    War permissions (decision 31): an extractor, or an opportunist, may declare war. A defender may be defended unless it
    is an extractor. Scripted profiles and human seats follow the same rule, keyed on role and profile.
    """
    players = []
    for i, (role, profile) in enumerate(seats):
        land, population, infrastructure = holdings[i]
        players.append(Player(
            index=i,
            role=role,
            profile=profile,
            advantage=advantages[i],
            wealth=wealths[i],
            cohesion=cfg.cohesion_start,
            land=land,
            population=population,
            infrastructure=infrastructure,
            can_attack=role == EXTRACTOR or profile == "opportunist",
            can_defend=role != EXTRACTOR,
        ))
    players = tuple(players)
    return GameState(
        round=0,
        players=players,
        rules=Rules(cap=cfg.start_cap, tax=cfg.start_tax),
        commons=Commons(economy=cfg.economy_start, environment=cfg.environment_start, social=cfg.social_start),
        legitimacy=cfg.legitimacy_start,
    )


def extraction(state: GameState, cfg: Config, rates: Mapping[int, float]):
    """Each active player takes min(rate, cap) x economy x base x advantage. Total take is capped at the economy."""
    takes = {}
    for p in active_players(state):
        rate = min(rates.get(p.index, 0.0), state.rules.cap)
        takes[p.index] = rate * state.commons.economy * cfg.extraction_base * p.advantage
    total = sum(takes.values())
    if total > state.commons.economy:
        scale = state.commons.economy / total
        takes = {i: take * scale for i, take in takes.items()}
        total = sum(takes.values())
    players = tuple(
        replace(p, wealth=p.wealth + takes[p.index], total_extracted=p.total_extracted + takes[p.index]) if p.index in takes else p
        for p in state.players
    )
    commons = replace(state.commons, economy=max(0.0, state.commons.economy - total))
    return replace(state, players=players, commons=commons), takes, total


def gifts(state: GameState, cfg: Config, fractions: Mapping[int, float], takes: Mapping[int, float]):
    """A player may give part of this round's take to the social stock. The money goes to the social reserve."""
    given = {p.index: fractions.get(p.index, 0.0) * takes.get(p.index, 0.0) for p in active_players(state)}
    total = sum(given.values())
    players = tuple(
        replace(p, wealth=p.wealth - given[p.index], contributed=p.contributed + given[p.index]) if p.index in given else p
        for p in state.players
    )
    commons = replace(state.commons, social=state.commons.social + total / cfg.social_wealth_unit)
    return replace(state, players=players, commons=commons, social_reserve=state.social_reserve + total), given


def wealth_tax(state: GameState, cfg: Config):
    """Tax x wealth from every active player. Half goes to the social reserve; half is shared out equally."""
    actives = active_players(state)
    rate = state.rules.tax
    taken = {p.index: rate * p.wealth for p in actives}
    total = sum(taken.values())
    to_reserve = total * cfg.tax_social_share
    dividend = (total - to_reserve) / len(actives) if actives else 0.0
    players = tuple(
        replace(p, wealth=p.wealth - taken[p.index] + dividend, contributed=p.contributed + taken[p.index] * cfg.tax_social_share)
        if p.index in taken else p
        for p in state.players
    )
    commons = replace(state.commons, social=state.commons.social + to_reserve / cfg.social_wealth_unit)
    return replace(state, players=players, commons=commons, social_reserve=state.social_reserve + to_reserve), total


def commons_costs(state: GameState, cfg: Config, extracted: float) -> GameState:
    """Environment and social stock: the costs of this round's extraction, then recovery."""
    env = state.commons.environment - cfg.environment_cost * extracted / cfg.environment_scale
    env = max(0.0, env)
    env += cfg.environment_recovery * (1.0 - env)

    actives = active_players(state)
    fair_share = 1.0 / len(actives) if actives else 0.0
    social = state.commons.social - cfg.social_cost * max(top_wealth_share(state) - fair_share, 0.0)
    social = max(0.0, social)
    social += cfg.social_recovery * (1.0 - social)
    return replace(state, commons=replace(state.commons, environment=env, social=social))


def economy_update(state: GameState, cfg: Config) -> GameState:
    econ = state.commons.economy + cfg.economy_recovery * state.commons.environment * (cfg.economy_base - state.commons.economy)
    return replace(state, commons=replace(state.commons, economy=max(0.0, econ)))


def legitimacy_drift(state: GameState, cfg: Config) -> GameState:
    drifted = state.legitimacy + cfg.legitimacy_drift * (cfg.legitimacy_target - state.legitimacy)
    return replace(state, legitimacy=clamp01(drifted))


def revolt(state: GameState, cfg: Config):
    """Below the threshold, the richest active player loses a share of wealth, split equally among all active players."""
    if state.legitimacy >= cfg.revolt_threshold:
        return state, None
    actives = active_players(state)
    if not actives:
        return replace(state, legitimacy=cfg.revolt_reset), None
    richest = max(actives, key=lambda p: (p.wealth, -p.index))  # ties go to the lower index
    loss = richest.wealth * cfg.revolt_loss
    share = loss / len(actives)
    players = tuple(
        p if not p.active else replace(p, wealth=p.wealth + share - (loss if p.index == richest.index else 0.0))
        for p in state.players
    )
    event = {"richest": richest.index, "loss": loss, "share": share}
    return replace(state, players=players, legitimacy=cfg.revolt_reset), event


def eliminate(state: GameState):
    """A player whose wealth reaches zero is out."""
    eliminated = []
    players = []
    for p in state.players:
        if p.active and p.wealth <= 1e-9:
            players.append(replace(p, wealth=0.0, active=False))
            eliminated.append(p.index)
        else:
            players.append(p)
    return replace(state, players=tuple(players)), eliminated


def collapse_trigger(state: GameState, cfg: Config) -> Optional[str]:
    """Which threshold has been crossed, or None. Thresholds are hidden from players; this is engine-internal."""
    if state.commons.environment < cfg.collapse_environment:
        return "environment"
    if state.commons.social < cfg.collapse_social:
        return "social"
    if state.commons.economy < cfg.collapse_economy:
        return "economy"
    return None
