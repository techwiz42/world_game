"""Each voting rule in isolation: the tally, the purchase, the consensus gain and the decree."""
import pytest

from world_game.actions import Action
from world_game.state import Pending
from world_game.voting import (
    apply_decree,
    apply_purchase,
    closer,
    finalize_rule_change,
    open_window,
    passes,
    purchase_price,
    record_votes,
    resolve_tally,
)
from helpers import CFG, make_state


def test_closer_means_strictly_nearer_the_desired_value():
    assert closer(0.6, 1.0, 0.6) is True  # 0.0 away, against 0.4 now
    assert closer(1.0, 1.0, 0.6) is False  # no change: 0.4 away, the same as now
    assert closer(0.8, 1.0, 0.6) is True  # 0.2 away, against 0.4 now
    assert closer(0.7, 0.5, 0.6) is False  # a tie (0.1 each way) is not strictly closer
    assert closer(0.2, 0.4, 0.6) is False  # moves away from the desired value


def test_extractor_proposal_passes_with_a_majority_of_all_players():
    roles = {0: "extractor", 1: "extractor", 2: "worker", 3: "worker", 4: "worker"}
    assert passes("extractor", roles, {0: True, 1: True, 2: True, 3: False, 4: False}) is True
    assert passes("extractor", roles, {0: True, 1: True, 2: False, 3: False, 4: False}) is False


def test_extractor_proposal_is_blocked_when_every_worker_votes_no():
    roles = {0: "extractor", 1: "extractor", 2: "extractor", 3: "worker", 4: "worker"}
    everyone_but_workers = {0: True, 1: True, 2: True, 3: False, 4: False}
    assert passes("extractor", roles, everyone_but_workers) is False
    one_worker_yes = {0: True, 1: True, 2: True, 3: True, 4: False}
    assert passes("extractor", roles, one_worker_yes) is True


def test_the_worker_block_does_not_apply_when_there_are_no_workers():
    roles = {0: "extractor", 1: "extractor", 2: "extractor"}
    assert passes("extractor", roles, {0: True, 1: True, 2: True}) is True


def test_worker_proposal_needs_every_worker_to_vote_yes():
    roles = {0: "extractor", 1: "worker", 2: "worker"}
    assert passes("worker", roles, {0: True, 1: True, 2: False}) is False
    assert passes("worker", roles, {0: False, 1: True, 2: True}) is True  # extractors may vote no


def test_purchase_price_scales_with_average_wealth_and_pressure():
    assert purchase_price([100.0, 0.0, 20.0], 1, CFG) == pytest.approx(0.05 * 40.0)
    pressured = CFG.__class__(purchase_pressure=0.5)
    assert purchase_price([100.0], 2, pressured) == pytest.approx(0.05 * 100.0 * (1 + 5 * 0.5 * 2))


def _blocked_extractor_proposal():
    """Two extractors and one worker. Extractors vote yes, the worker votes no: blocked until the worker's yes is bought."""
    state = make_state([("extractor", 100.0), ("extractor", 0.0), ("worker", 20.0)])
    state = open_window(state, proposer=0, parameter="cap", value=0.6)
    return record_votes(state, CFG, {0: True, 1: True, 2: False})


def test_a_bought_vote_breaks_the_block_and_costs_legitimacy_and_wealth():
    state = _blocked_extractor_proposal()
    assert state.pending.price == pytest.approx(0.05 * 40.0)  # average of 100, 0, 20 is 40
    state = apply_purchase(state, CFG, buyer=0, targets=(2,))
    state = resolve_tally(state, CFG)
    assert state.pending.result == "passed"
    assert state.rules.cap == 0.6
    assert state.legitimacy == pytest.approx(0.5 - 0.05)
    assert state.players[0].wealth == pytest.approx(100.0 - 2.0)
    assert state.players[2].wealth == pytest.approx(20.0 + 2.0)
    assert state.pending.bought == (2,)


def test_a_passed_change_with_no_purchase_earns_the_consensus_gain():
    state = make_state([("extractor", 10.0), ("worker", 10.0)])
    state = open_window(state, proposer=0, parameter="tax", value=0.0)
    state = record_votes(state, CFG, {0: True, 1: True})
    state = resolve_tally(state, CFG)
    assert state.pending.result == "passed"
    assert state.legitimacy == pytest.approx(0.5 + 0.05 * 0.5)


def test_a_failed_change_changes_no_rule_and_no_legitimacy():
    state = make_state([("extractor", 10.0), ("worker", 10.0), ("worker", 10.0)])
    state = open_window(state, proposer=0, parameter="cap", value=0.3)
    state = record_votes(state, CFG, {0: True, 1: False, 2: False})
    state = resolve_tally(state, CFG)
    assert state.pending.result == "failed"
    assert state.rules.cap == 1.0
    assert state.legitimacy == 0.5


def test_a_decree_imposes_the_failed_proposal_and_costs_fifteen_points_of_legitimacy():
    state = make_state([("extractor", 60.0), ("worker", 20.0), ("worker", 20.0)])
    state = open_window(state, proposer=0, parameter="tax", value=0.1)
    state = record_votes(state, CFG, {0: True, 1: False, 2: False})
    state = resolve_tally(state, CFG)
    assert state.pending.result == "failed"
    state = apply_decree(state, CFG)
    assert state.rules.tax == 0.1
    assert state.legitimacy == pytest.approx(0.5 - 0.15)
    assert state.pending.result == "decreed"


def test_finalize_records_the_window_and_clears_the_pending_proposal():
    state = make_state([("extractor", 10.0), ("worker", 10.0)])
    state = open_window(state, proposer=0, parameter="cap", value=0.5)
    state = record_votes(state, CFG, {0: True, 1: True})
    state = resolve_tally(state, CFG)
    state = finalize_rule_change(state)
    assert state.pending is None
    assert len(state.vote_record) == 1
    assert state.vote_record[0].result == "passed"
    assert state.vote_record[0].votes == ((0, True), (1, True))
