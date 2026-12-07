"""Enclaves (spec section 10). Pure functions; each returns (state, events) or the new state.

On collapse, each surviving player's holdings decide an enclave type and its starting reserve:
  yacht score = wealth + retainers x retainer value          (cash and retainers favour the yacht)
  city score  = land + infrastructure + population x value   (land, infrastructure and population favour the city)
  goodwill    = contributed x goodwill weight                (money given to the social stock counts for both)
The larger of yacht and city sets the type; the reserve is that score plus goodwill. An enclave below the minimum at
founding does not survive. Enclaves then spend upkeep every round, and may be raided. A reserve at zero or below ends it.
"""
from __future__ import annotations

from dataclasses import replace

from .config import Config
from .records import add_record
from .state import GameState, with_player


def holdings(player, cfg: Config):
    yacht = player.wealth + player.retainers * cfg.retainer_value
    city = player.land + player.infrastructure + player.population * cfg.population_value
    goodwill = player.contributed * cfg.goodwill_weight
    return yacht, city, goodwill


def found_enclaves(state: GameState, cfg: Config):
    """Set each active player's enclave, or let them fall if their reserve is below the minimum."""
    founded = []
    fallen = []
    players = []
    for p in state.players:
        if not p.active:
            players.append(p)
            continue
        yacht, city, goodwill = holdings(p, cfg)
        kind = "yacht" if yacht >= city else "city"
        reserve = max(yacht, city) + goodwill
        if reserve >= cfg.enclave_min:
            players.append(replace(p, enclave=kind, enclave_reserve=reserve))
            founded.append((p.index, kind, reserve))
        else:
            players.append(replace(p, active=False, enclave=None, enclave_reserve=0.0))
            fallen.append(p.index)
    state = replace(state, players=tuple(players))
    events = []
    for index, kind, reserve in founded:
        state, record = add_record(state, cfg, author=index, subject=f"enclave:{index}", provenance="public",
                                   text=f"a {kind} enclave was founded")
        events.append({"kind": "enclave_founded", "round": state.round, "player": index, "enclave": kind, "reserve": reserve})
        events.append({"kind": "record_created", "round": state.round, "id": record.id, "author": index, "subject": record.subject,
                       "provenance": record.provenance, "status": record.status})
    for index in fallen:
        state, record = add_record(state, cfg, author=index, subject=f"enclave:{index}", provenance="public",
                                   text="no enclave was viable")
        events.append({"kind": "enclave_fell", "round": state.round, "player": index, "reason": "not viable at founding"})
        events.append({"kind": "record_created", "round": state.round, "id": record.id, "author": index, "subject": record.subject,
                       "provenance": record.provenance, "status": record.status})
    return state, events


def upkeep(kind: str, cfg: Config) -> float:
    return cfg.yacht_upkeep if kind == "yacht" else cfg.city_upkeep


def enclave_round(state: GameState, cfg: Config, raid_draws):
    """Upkeep, then a possible raid, for each standing enclave. `raid_draws` maps player index to a uniform draw in [0, 1)."""
    events = []
    players = []
    for p in state.players:
        if not p.active or p.enclave is None:
            players.append(p)
            continue
        reserve = p.enclave_reserve - upkeep(p.enclave, cfg)
        if raid_draws[p.index] < cfg.raid_chance and reserve > 0:
            loss = cfg.raid_fraction * reserve
            reserve -= loss
            events.append({"kind": "raid", "round": state.round, "player": p.index, "loss": loss})
        if reserve <= 0:
            players.append(replace(p, active=False, enclave=p.enclave, enclave_reserve=0.0))
            events.append({"kind": "enclave_fell", "round": state.round, "player": p.index, "reason": "scarcity"})
        else:
            players.append(replace(p, enclave_reserve=reserve))
    state = replace(state, players=tuple(players))
    for event in [e for e in events if e["kind"] == "enclave_fell"]:
        state, record = add_record(state, cfg, author=event["player"], subject=f"enclave:{event['player']}", provenance="public",
                                   text=f"an enclave fell: {event['reason']}")
        events.append({"kind": "record_created", "round": state.round, "id": record.id, "author": event["player"],
                       "subject": record.subject, "provenance": record.provenance, "status": record.status})
    return state, events


def standing(state: GameState) -> list:
    """Indices and kinds of enclaves still standing."""
    return [[p.index, p.enclave] for p in state.players if p.active and p.enclave is not None]
