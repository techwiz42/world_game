"""War (spec section 7). Pure functions; each returns (state, events).

Means are retainers. Will is 0.5 x social cohesion + 0.5 x legitimacy. A war is between one aggressor and one defender.
A defender with the defence permission gains cohesion when attacked; that is the defensive side of a war, and it
requires a recorded aggressor (the war record), so a defence without an attack never starts.
"""
from __future__ import annotations

from dataclasses import replace

from .config import Config
from .phases import clamp01
from .records import add_record
from .state import GameState, War, open_wars, take_id, with_player


def means(state: GameState, cfg: Config, index: int) -> float:
    """Retainers plus reserves (wealth) in units of war_wealth_means_unit."""
    p = state.players[index]
    return p.retainers + p.wealth / cfg.war_wealth_means_unit


def will(state: GameState, index: int) -> float:
    return 0.5 * state.players[index].cohesion + 0.5 * state.legitimacy


def mobilize(state: GameState, cfg: Config, index: int, count: int):
    if count <= 0:
        return state, []
    cost = count * cfg.war_mobilize_cost
    player = state.players[index]
    state = with_player(state, index, wealth=player.wealth - cost, retainers=player.retainers + count, recruited=player.recruited + count)
    state = replace(state, spending=state.spending + cost)
    return state, [{"kind": "mobilized", "round": state.round, "player": index, "count": count, "cost": cost}]


def declare(state: GameState, cfg: Config, aggressor: int, defender: int):
    wid, state = take_id(state)
    war = War(id=wid, aggressor=aggressor, defender=defender, declared=state.round)
    state = replace(state, wars=state.wars + (war,))
    a = state.players[aggressor]
    state = with_player(state, aggressor, cohesion=clamp01(a.cohesion - cfg.war_aggressor_cohesion_cost))
    if state.players[defender].can_defend:
        d = state.players[defender]
        state = with_player(state, defender, cohesion=clamp01(d.cohesion + cfg.war_defender_cohesion_gain))
    state, record = add_record(
        state, cfg, author=aggressor, subject=f"war:{wid}", provenance="declaration",
        text=f"player {aggressor} declared war on player {defender}",
    )
    return state, [
        {"kind": "war_declared", "round": state.round, "war": wid, "aggressor": aggressor, "defender": defender},
        {"kind": "record_created", "round": state.round, "id": record.id, "author": aggressor, "subject": record.subject,
         "provenance": record.provenance, "status": record.status},
    ]


def end_war(state: GameState, cfg: Config, war: War, winner, reason: str, plunder: float = 0.0):
    closed = replace(war, open=False, winner=winner, reason=reason, plunder=plunder, ended=state.round)
    state = replace(state, wars=tuple(closed if w.id == war.id else w for w in state.wars))
    state, record = add_record(
        state, cfg, author=winner, subject=f"war:{war.id}", provenance="war",
        text=f"war {war.id} ended: {reason}",
    )
    return state, [
        {"kind": "war_ended", "round": state.round, "war": war.id, "winner": winner, "reason": reason},
        {"kind": "record_created", "round": state.round, "id": record.id, "author": winner, "subject": record.subject,
         "provenance": record.provenance, "status": record.status},
    ]


def withdraw(state: GameState, cfg: Config, war_id: int, who: int):
    war = next(w for w in open_wars(state) if w.id == war_id)
    winner = war.defender if who == war.aggressor else war.aggressor
    return end_war(state, cfg, war, winner, f"player {who} withdrew")


def fight(state: GameState, cfg: Config):
    """One round of attrition in every open war: casualties, upkeep, cohesion loss, and the economic and environmental drain."""
    events = []
    for war in open_wars(state):
        a = state.players[war.aggressor]
        d = state.players[war.defender]
        retainers_a, retainers_d = a.retainers, d.retainers
        state = with_player(state, war.aggressor, retainers=max(0.0, retainers_a - cfg.war_fight_rate * retainers_d))
        state = with_player(state, war.defender, retainers=max(0.0, retainers_d - cfg.war_fight_rate * retainers_a))
        for index in (war.aggressor, war.defender):
            p = state.players[index]
            paid = min(p.wealth, cfg.war_upkeep * p.retainers)
            state = with_player(state, index, wealth=p.wealth - paid, cohesion=clamp01(p.cohesion - cfg.war_will_decay))
            state = replace(state, spending=state.spending + paid)
        commons = state.commons
        state = replace(
            state,
            commons=replace(
                commons,
                economy=max(0.0, commons.economy - cfg.war_economy_drain),
                environment=max(0.0, commons.environment - cfg.war_environment_drain),
            ),
        )
        events.append({"kind": "war_fought", "round": state.round, "war": war.id})
    return state, events


def resolve(state: GameState, cfg: Config):
    """A side falls when its means or its will is below threshold. Both fall: exhaustion. One falls: the other wins,
    and the aggressor who wins takes a share of the defender's wealth."""
    events = []
    for war in open_wars(state):
        a = state.players[war.aggressor]
        d = state.players[war.defender]
        a_fallen = means(state, cfg, war.aggressor) < cfg.war_min_means or will(state, war.aggressor) < cfg.war_min_will
        d_fallen = means(state, cfg, war.defender) < cfg.war_min_means or will(state, war.defender) < cfg.war_min_will
        if a_fallen and d_fallen:
            state, ev = end_war(state, cfg, war, None, "exhaustion")
        elif a_fallen:
            state, ev = end_war(state, cfg, war, war.defender, "aggressor exhausted")
        elif d_fallen:
            plunder = min(d.wealth, cfg.war_plunder_rate * d.wealth)
            state = with_player(state, war.defender, wealth=d.wealth - plunder)
            state = with_player(state, war.aggressor, wealth=state.players[war.aggressor].wealth + plunder)
            state, ev = end_war(state, cfg, war, war.aggressor, "defender exhausted", plunder)
            events.append({"kind": "plunder", "round": state.round, "war": war.id, "amount": plunder})
        else:
            continue
        events.extend(ev)
    return state, events


def close_all(state: GameState, cfg: Config):
    """On collapse of the commons every open war ends with no winner."""
    events = []
    for war in open_wars(state):
        state, ev = end_war(state, cfg, war, None, "the commons collapsed")
        events.extend(ev)
    return state, events
