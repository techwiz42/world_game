"""Rule change (spec section 5): voting, vote purchase, the tally, decree, and their legitimacy effects.

The tally rule is a plain function of (proposer role, active roles, votes) so that the engine and the scripted bots use
the same rule and the bots see only public information.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Mapping, Sequence

from .config import Config
from .phases import clamp01
from .state import EXTRACTOR, WORKER, GameState, Pending, RuleRecord, active_players, with_player


def closer(proposed: float, current: float, desired: float) -> bool:
    """A voter says yes when the proposal is strictly closer to their desired value than the current rule is."""
    return abs(proposed - desired) < abs(current - desired)


def purchase_price(active_wealths: Sequence[float], active_workers: int, cfg: Config) -> float:
    """Price of one vote: 0.05 x average wealth x (1 + 5 x pressure x workers). Average is over active players."""
    average = sum(active_wealths) / len(active_wealths) if active_wealths else 0.0
    return cfg.purchase_price_factor * average * (1.0 + cfg.purchase_pressure_factor * cfg.purchase_pressure * active_workers)


def passes(proposer_role: str, roles: Mapping[int, str], votes: Mapping[int, bool]) -> bool:
    """The tally before any decree.

    roles: active players' roles. votes: active players' votes (missing counts as no).
    Extractor proposal: passes with a majority of all active players, unless every active worker votes no.
      With no workers, that block does not apply.
    Worker proposal: passes only if every active worker votes yes.
    """
    voters = list(roles)
    yes = sum(1 for i in voters if votes.get(i, False))
    workers = [i for i in voters if roles[i] == WORKER]
    if proposer_role == EXTRACTOR:
        if 2 * yes <= len(voters):
            return False
        if workers and not any(votes.get(i, False) for i in workers):
            return False
        return True
    return all(votes.get(i, False) for i in workers)


def open_window(state: GameState, proposer: int, parameter: str, value: float) -> GameState:
    return replace(state, pending=Pending(parameter=parameter, value=value, proposer=proposer))


def record_votes(state: GameState, cfg: Config, votes: Mapping[int, bool]) -> GameState:
    actives = active_players(state)
    workers = sum(1 for p in actives if p.role == WORKER)
    price = purchase_price([p.wealth for p in actives], workers, cfg)
    cast = tuple((p.index, bool(votes.get(p.index, False))) for p in actives)
    return replace(state, pending=replace(state.pending, votes=cast, price=price))


def apply_purchase(state: GameState, cfg: Config, buyer: int, targets: Sequence[int]) -> GameState:
    """Assumes validation has passed. Each target is paid the vote price; the buyer pays for all of them."""
    price = state.pending.price
    cost = price * len(targets)
    st = with_player(state, buyer, wealth=state.players[buyer].wealth - cost)
    for t in targets:
        st = with_player(st, t, wealth=st.players[t].wealth + price)
    pend = st.pending
    cast = tuple((i, True if i in targets else v) for i, v in pend.votes)
    pend = replace(pend, votes=cast, bought=pend.bought + tuple(targets))
    legitimacy = clamp01(st.legitimacy - cfg.purchase_legitimacy_cost * len(targets))
    return replace(st, pending=pend, legitimacy=legitimacy)


def _set_parameter(state: GameState, parameter: str, value: float) -> GameState:
    if parameter == "cap":
        return replace(state, rules=replace(state.rules, cap=value))
    return replace(state, rules=replace(state.rules, tax=value))


def resolve_tally(state: GameState, cfg: Config) -> GameState:
    pend = state.pending
    roles = {p.index: p.role for p in active_players(state)}
    passed = passes(state.players[pend.proposer].role, roles, dict(pend.votes))
    st = replace(state, pending=replace(pend, result="passed" if passed else "failed"))
    if passed:
        st = _set_parameter(st, pend.parameter, pend.value)
        if not pend.bought:  # consensus: passed with no purchases
            st = replace(st, legitimacy=clamp01(st.legitimacy + cfg.consensus_legitimacy_gain * (1.0 - st.legitimacy)))
    return st


def apply_decree(state: GameState, cfg: Config, at_war: bool = False) -> GameState:
    """Assumes validation has passed: the failed proposal is imposed unilaterally.
    An aggressor at war pays the reduced emergency cost (decision 41)."""
    pend = state.pending
    st = _set_parameter(state, pend.parameter, pend.value)
    st = replace(st, pending=replace(pend, result="decreed"))
    cost = cfg.decree_legitimacy_cost * (cfg.war_decree_factor if at_war else 1.0)
    return replace(st, legitimacy=clamp01(st.legitimacy - cost))


def finalize_rule_change(state: GameState) -> GameState:
    pend = state.pending
    record = RuleRecord(
        round=state.round,
        parameter=pend.parameter,
        value=pend.value,
        proposer=pend.proposer,
        votes=pend.votes,
        bought=pend.bought,
        result=pend.result,
    )
    return replace(state, vote_record=state.vote_record + (record,), pending=None)
