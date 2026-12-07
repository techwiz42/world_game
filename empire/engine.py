"""The round driver, the public view, and game running and replay.

A round, in order (spec section 4, with pass-2 additions):
  propose    extraction rate, gift, proposal, war actions, record actions (all submitted at once)
  economy    extraction, gifts, tax, environment and social costs, economy      [before collapse only]
  war        mobilization, declarations, withdrawals, then fighting and the ends of wars  [before collapse only]
  rule       the window draw, votes, purchases, tally, decree                    [before collapse only]
  legitimacy drift; revolt; elimination; collapse check
  enclaves   on collapse, founding; afterwards upkeep and raids each round
  records    record actions (archive, destroy, monument, forge), then decay of every record
The game ends at the round limit, or when no player remains in the game (enclaves included).

A game is fully described by its log: the seed, the draws, the submissions each stage received, and the events the
phases produced. run_game() draws and records; replay() feeds the logged draws and submissions back through the same
driver and checks that the event list comes out identical.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass, replace
from typing import Dict, Optional

from .actions import DECREE, PROPOSE, PURCHASE, VOTE, Action, action_from_dict, action_to_dict
from .bots import ScriptedPolicy
from .config import Config
from .draws import RecordingSource, ReplayError, ReplaySource
from .enclaves import enclave_round, found_enclaves, standing
from .log import EventLog
from .outcome import classify, ranking
from .phases import (
    collapse_trigger,
    commons_costs,
    economy_update,
    eliminate,
    extraction,
    gifts,
    legitimacy_drift,
    new_game,
    revolt,
    wealth_tax,
)
from .records import add_record, archive, decay, destroy, forge, monument
from .state import EXTRACTOR, GameState, active_players, open_wars
from .validation import check_record, check_war, validate
from .voting import apply_decree, apply_purchase, finalize_rule_change, open_window, record_votes, resolve_tally
from .war import close_all, declare, fight, mobilize, resolve, withdraw

# (role, profile) per seat. Five scripted bots: two extractors, two opportunists, one altruist.
DEFAULT_SEATS = (
    ("extractor", "extractor"),
    ("worker", "opportunist"),
    ("worker", "altruist"),
    ("worker", "opportunist"),
    ("extractor", "extractor"),
)


@dataclass
class GameResult:
    state: GameState
    log: EventLog


def state_digest(state: GameState) -> str:
    return hashlib.sha256(json.dumps(asdict(state), sort_keys=True).encode()).hexdigest()


def public_view(state: GameState, cfg: Config) -> dict:
    """What any player may see. Wealth, retainers, cohesion, holdings, profiles, intent and record survival are absent."""
    pending = state.pending
    return {
        "round": state.round,
        "rounds": cfg.rounds,
        "collapsed": state.collapsed,
        "commons": {
            "economy": state.commons.economy,
            "environment": state.commons.environment,
            "social": state.commons.social,
        },
        "rules": {"cap": state.rules.cap, "tax": state.rules.tax},
        "legitimacy": state.legitimacy,
        "players": [
            {
                "index": p.index,
                "role": p.role,
                "active": p.active,
                "total_extracted": p.total_extracted,
                "recruited": p.recruited,
                "can_attack": p.can_attack,
                "enclave": p.enclave,
                "last_war_ended": max((w.ended for w in state.wars if w.aggressor == p.index and w.ended is not None), default=None),
            }
            for p in state.players
        ],
        "wars": [{"id": w.id, "aggressor": w.aggressor, "defender": w.defender, "declared": w.declared} for w in open_wars(state)],
        "pending": None
        if pending is None
        else {
            "parameter": pending.parameter,
            "value": pending.value,
            "proposer": pending.proposer,
            "votes": [[i, v] for i, v in pending.votes],
            "bought": list(pending.bought),
            "price": pending.price,
            "result": pending.result,
        },
        "vote_record": [asdict(r) for r in state.vote_record[-20:]],
        "record_store": [
            {
                "id": r.id,
                "round": r.round,
                "author": r.author,
                "subject": r.subject,
                "provenance": r.provenance,
                "status": r.status,
                "text": r.text,
            }
            for r in state.records
            if r.status != "lost"
        ],
    }


class _RecordingPolicy:
    """Wraps a policy so that every submission is logged exactly as the policy returned it."""

    def __init__(self, inner, log: EventLog) -> None:
        self._inner = inner
        self._log = log

    def submit(self, stage, public, own):
        raw = self._inner.submit(stage, public, own)
        self._log.append(
            "submissions",
            round=public["round"],
            stage=stage,
            actions={str(i): action_to_dict(a) for i, a in sorted(raw.items())},
        )
        return raw


class _ReplayPolicy:
    """Returns the submissions recorded in the log, checking that the stage and round match."""

    def __init__(self, events) -> None:
        self._submissions = [e for e in events if e["kind"] == "submissions"]
        self._position = 0

    def submit(self, stage, public, own):
        if self._position >= len(self._submissions):
            raise ReplayError("the log has fewer submissions than the replay needs")
        event = self._submissions[self._position]
        self._position += 1
        if event["round"] != public["round"] or event["stage"] != stage:
            raise ReplayError(
                f"the log has {event['stage']} in round {event['round']}; the replay asked for {stage} in round {public['round']}"
            )
        return {int(i): action_from_dict(a) for i, a in event["actions"].items()}


def _collect(stage: str, state: GameState, cfg: Config, policy) -> Dict[int, Action]:
    public = public_view(state, cfg)

    def own(i: int) -> dict:
        p = state.players[i]
        return {"wealth": p.wealth, "retainers": p.retainers}

    return policy.submit(stage, public, own)


def _accept(stage: str, raw: Dict[int, Action], state: GameState, cfg: Config, log: EventLog) -> Dict[int, Action]:
    """Validate the shape of every submission now; log and drop the invalid ones."""
    accepted: Dict[int, Action] = {}
    for i, action in sorted(raw.items()):
        reason = validate(stage, i, action, state, cfg)
        if reason is None:
            accepted[i] = action
        else:
            log.append("rejected", round=state.round, stage=stage, player=i, reason=reason)
    return accepted


def _reject(log: EventLog, state: GameState, stage: str, player: int, reason: str) -> None:
    log.append("rejected", round=state.round, stage=stage, player=player, reason=reason)


def _economy(state: GameState, cfg: Config, rates, fractions, log: EventLog):
    r = state.round
    state, takes, extracted = extraction(state, cfg, rates)
    log.append("extraction", round=r, takes={str(i): v for i, v in sorted(takes.items())}, total=extracted)
    state, given = gifts(state, cfg, fractions, takes)
    log.append("gifts", round=r, gifts={str(i): v for i, v in sorted(given.items())})
    state, taxed = wealth_tax(state, cfg)
    log.append("tax", round=r, total=taxed)
    state = commons_costs(state, cfg, extracted)
    state = economy_update(state, cfg)
    log.append("commons", round=r, economy=state.commons.economy, environment=state.commons.environment, social=state.commons.social)
    return state


def _war_phase(state: GameState, cfg: Config, war_actions, log: EventLog) -> GameState:
    """Mobilization, declarations and withdrawals in player order, each checked against the state at that moment;
    then fighting and the ends of wars."""
    r = state.round
    for i in sorted(war_actions):
        action = war_actions[i]
        war = action.war
        if war.mobilize:
            part = type(war)(mobilize=war.mobilize)
            reason = check_war(i, part, state, cfg)
            if reason:
                _reject(log, state, "propose", i, reason)
            else:
                state, events = mobilize(state, cfg, i, war.mobilize)
                _log_all(log, events)
        if war.declare is not None:
            part = type(war)(declare=war.declare)
            reason = check_war(i, part, state, cfg)
            if reason:
                _reject(log, state, "propose", i, reason)
            else:
                state, events = declare(state, cfg, i, war.declare)
                _log_all(log, events)
        if war.withdraw is not None:
            part = type(war)(withdraw=war.withdraw)
            reason = check_war(i, part, state, cfg)
            if reason:
                _reject(log, state, "propose", i, reason)
            else:
                state, events = withdraw(state, cfg, war.withdraw, i)
                _log_all(log, events)
    state, events = fight(state, cfg)
    _log_all(log, events)
    state, events = resolve(state, cfg)
    _log_all(log, events)
    return state


def _record_phase(state: GameState, cfg: Config, record_actions, log: EventLog) -> GameState:
    for i in sorted(record_actions):
        for record in record_actions[i].record_actions:
            reason = check_record(i, record, state, cfg)
            if reason:
                _reject(log, state, "propose", i, reason)
                continue
            if record.kind == "archive":
                state, events = archive(state, cfg, record.target, i)
            elif record.kind == "destroy":
                state, events = destroy(state, cfg, record.target, i)
            elif record.kind == "monument":
                state, events = monument(state, cfg, i, record.text.strip())
            else:
                state, events = forge(state, cfg, i, record.target, record.text.strip())
            _log_all(log, events)
    state, events = decay(state, cfg)
    _log_all(log, events)
    return state


def _log_all(log: EventLog, events) -> None:
    for event in events:
        log.append(**event)


def _rule_change(state: GameState, cfg: Config, policy, log: EventLog) -> GameState:
    r = state.round

    votes = {i: a.vote is True for i, a in _accept(VOTE, _collect(VOTE, state, cfg, policy), state, cfg, log).items()}
    state = record_votes(state, cfg, votes)
    log.append("votes", round=r, votes=[[i, v] for i, v in state.pending.votes], price=state.pending.price)

    # Purchases are applied one buyer at a time, in player order, each validated against the state so far.
    raw = _collect(PURCHASE, state, cfg, policy)
    for buyer in sorted(raw):
        reason = validate(PURCHASE, buyer, raw[buyer], state, cfg)
        if reason is not None:
            _reject(log, state, PURCHASE, buyer, reason)
            continue
        if raw[buyer].purchases:
            targets = tuple(raw[buyer].purchases)
            state = apply_purchase(state, cfg, buyer, targets)
            log.append("purchase", round=r, buyer=buyer, targets=list(targets), price=state.pending.price)

    state = resolve_tally(state, cfg)
    pending = state.pending
    log.append("tally", round=r, parameter=pending.parameter, value=pending.value, result=pending.result, bought=list(pending.bought))

    if pending.result == "failed" and state.players[pending.proposer].role == EXTRACTOR:
        raw = _collect(DECREE, state, cfg, policy)
        action = raw.get(pending.proposer)
        if action is not None:
            reason = validate(DECREE, pending.proposer, action, state, cfg)
            if reason is not None:
                _reject(log, state, DECREE, pending.proposer, reason)
            elif action.decree:
                at_war = any(w.aggressor == pending.proposer for w in open_wars(state))
                state = apply_decree(state, cfg, at_war=at_war)
                log.append("decree", round=r, proposer=pending.proposer, parameter=pending.parameter, value=pending.value, at_war=at_war)

    state = finalize_rule_change(state)
    if state.pending is None and state.vote_record:
        last = state.vote_record[-1]
        state, record = add_record(
            state, cfg, author=last.proposer, subject=f"rule:{last.parameter}",
            provenance="decree" if last.result == "decreed" else "official",
            text=f"{last.parameter} set to {last.value} ({last.result})",
        )
        log.append("record_created", round=r, id=record.id, author=last.proposer, subject=record.subject,
                   provenance=record.provenance, status=record.status)
    return state


def _collapse(state: GameState, cfg: Config, trigger: str, log: EventLog) -> GameState:
    r = state.round
    state = replace(state, collapsed=True, collapse_round=r)
    log.append("collapse", round=r, trigger=trigger)
    state, record = add_record(state, cfg, author=None, subject=f"collapse:{trigger}", provenance="public",
                               text=f"the commons collapsed ({trigger})")
    log.append("record_created", round=r, id=record.id, author=None, subject=record.subject, provenance="public", status="open")
    state, events = close_all(state, cfg)
    _log_all(log, events)
    state, events = found_enclaves(state, cfg)
    _log_all(log, events)
    return state


def play_round(state: GameState, cfg: Config, source, policy, log: EventLog) -> GameState:
    r = state.round
    log.append("round_started", round=r)

    accepted = _accept(PROPOSE, _collect(PROPOSE, state, cfg, policy), state, cfg, log)
    rates = {i: a.extraction_rate for i, a in accepted.items()}
    fractions = {i: a.gift_fraction for i, a in accepted.items()}
    proposals = [(i, a.proposal) for i, a in sorted(accepted.items()) if a.proposal is not None]
    war_actions = {i: a for i, a in accepted.items() if a.war is not None}
    record_actions = {i: a for i, a in accepted.items() if a.record_actions}

    if not state.collapsed:
        state = _economy(state, cfg, rates, fractions, log)
        state = _war_phase(state, cfg, war_actions, log)

        # Rule change: one draw decides whether a window opens; a second picks among players who proposed this round.
        window = source.uniform("rules.window", 0.0, 1.0) < cfg.rule_change_probability
        if window and proposals:
            k = source.choice("rules.proposer", len(proposals))
            proposer, proposal = proposals[k]
            state = open_window(state, proposer, proposal.parameter, proposal.value)
            log.append("proposal", round=r, proposer=proposer, parameter=proposal.parameter, value=proposal.value)
            state = _rule_change(state, cfg, policy, log)

    state = legitimacy_drift(state, cfg)

    if not state.collapsed:
        state, revolt_event = revolt(state, cfg)
        if revolt_event is not None:
            log.append("revolt", round=r, **revolt_event)
        state, eliminated = eliminate(state)
        if eliminated:
            log.append("eliminated", round=r, players=eliminated)
        trigger = collapse_trigger(state, cfg)
        if trigger is not None:
            state = _collapse(state, cfg, trigger, log)
    elif state.collapse_round is not None and state.collapse_round < r:
        alive = [p.index for p in state.players if p.active and p.enclave is not None]
        draws = {i: source.uniform(f"enclave.raid.{i}", 0.0, 1.0) for i in alive}
        state, events = enclave_round(state, cfg, draws)
        _log_all(log, events)

    state = _record_phase(state, cfg, record_actions, log)

    history = state.history + ((state.commons.environment, state.commons.economy),)
    state = replace(state, history=history, round=r + 1)
    if state.round >= cfg.rounds or not active_players(state):
        state = replace(state, ended=True, outcome=classify(state, cfg))

    log.append(
        "round_ended",
        round=r,
        environment=state.commons.environment,
        social=state.commons.social,
        economy=state.commons.economy,
        legitimacy=state.legitimacy,
        collapsed=state.collapsed,
        ended=state.ended,
        digest=state_digest(state),
    )
    return state


def _play(cfg: Config, seats, seed: Optional[int], source, policy, log: EventLog) -> GameState:
    log.append("game_started", seed=seed, config=asdict(cfg), seats=[list(seat) for seat in seats])
    n = len(seats)
    advantages = [source.uniform(f"setup.advantage.{i}", cfg.advantage_low, cfg.advantage_high) for i in range(n)]
    wealths = [source.uniform(f"setup.wealth.{i}", cfg.wealth_low, cfg.wealth_high) for i in range(n)]
    holdings = [
        (
            source.uniform(f"setup.land.{i}", 0.0, 1.0),
            source.uniform(f"setup.population.{i}", 0.0, 1.0),
            source.uniform(f"setup.infrastructure.{i}", 0.0, 1.0),
        )
        for i in range(n)
    ]
    state = new_game(cfg, seats, advantages, wealths, holdings)
    recorder = _RecordingPolicy(policy, log)
    while not state.ended:
        state = play_round(state, cfg, source, recorder, log)
    log.append(
        "game_ended",
        outcome=state.outcome,
        rounds=state.round,
        collapsed=state.collapsed,
        collapse_round=state.collapse_round,
        ranking=ranking(state),
        standing=standing(state),
    )
    return state


def run_game(seed: int, cfg: Optional[Config] = None, seats=DEFAULT_SEATS, policy=None) -> GameResult:
    cfg = cfg or Config()
    log = EventLog()
    source = RecordingSource(random.Random(seed), log)
    policy = policy or ScriptedPolicy(cfg, seats, seed)
    state = _play(cfg, seats, seed, source, policy, log)
    return GameResult(state=state, log=log)


def replay(events) -> GameResult:
    """Rebuild a game from its logged draws and submissions. Raises ReplayError if the replay does not reproduce the log."""
    start = events[0]
    if start["kind"] != "game_started":
        raise ReplayError("a log must begin with game_started")
    cfg = Config(**start["config"])
    seats = tuple(tuple(seat) for seat in start["seats"])
    log = EventLog()
    state = _play(cfg, seats, start["seed"], ReplaySource(events, log), _ReplayPolicy(events), log)
    if log.events != events:
        first = next((k for k, (a, b) in enumerate(zip(log.events, events)) if a != b), min(len(log.events), len(events)))
        raise ReplayError(f"the replay diverges from the log at event {first}")
    return GameResult(state=state, log=log)
