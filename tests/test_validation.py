"""Every action is checked against its schema and its stage. Rejections are reasons, and never change state."""
import pytest

from world_game.actions import DECREE, PROPOSE, PURCHASE, VOTE, Action, ProposalInput
from world_game.state import with_player
from world_game.validation import validate
from world_game.voting import open_window, record_votes, resolve_tally
from helpers import CFG, make_state


def _voting_state():
    """Two extractors (one proposer with lots of wealth) and two workers. Proposal pending; the first worker voted no."""
    state = make_state([("extractor", 100.0), ("extractor", 0.0), ("worker", 20.0), ("worker", 20.0)])
    state = open_window(state, proposer=0, parameter="cap", value=0.6)
    return record_votes(state, CFG, {0: True, 1: True, 2: False, 3: True})  # worker 2 said no, worker 3 said yes


def test_an_empty_action_is_valid_in_every_stage():
    state = _voting_state()
    for stage in (PROPOSE, VOTE, PURCHASE, DECREE):
        assert validate(stage, 2, Action(), state, CFG) is None


@pytest.mark.parametrize("field", ["message", "alliance"])
def test_reserved_fields_are_refused_in_this_pass(field):
    reason = validate(PROPOSE, 0, Action(**{field: {"x": 1}}), make_state([("worker", 1.0)]), CFG)
    assert field in reason


@pytest.mark.parametrize("rate", [-0.1, 1.5, float("nan"), True])
def test_an_extraction_rate_must_be_a_number_from_zero_to_one(rate):
    assert validate(PROPOSE, 0, Action(extraction_rate=rate), make_state([("worker", 1.0)]), CFG) is not None


def test_a_proposal_must_name_cap_or_tax_and_stay_in_bounds():
    state = make_state([("worker", 1.0)])
    assert validate(PROPOSE, 0, Action(proposal=ProposalInput("war", 0.1)), state, CFG) is not None
    assert validate(PROPOSE, 0, Action(proposal=ProposalInput("cap", 2.0)), state, CFG) is not None
    assert validate(PROPOSE, 0, Action(proposal=ProposalInput("cap", 0.6)), state, CFG) is None


def test_a_vote_is_refused_in_the_propose_stage_and_a_proposal_in_the_vote_stage():
    state = _voting_state()
    assert "cannot be submitted" in validate(PROPOSE, 0, Action(vote=True), state, CFG)
    assert "cannot be submitted" in validate(VOTE, 0, Action(proposal=ProposalInput("cap", 0.5)), state, CFG)


def test_nothing_can_be_voted_on_when_no_proposal_is_pending():
    state = make_state([("worker", 1.0), ("worker", 1.0)])
    assert validate(VOTE, 0, Action(vote=True), state, CFG) == "no proposal is pending"


def test_only_an_extractor_may_buy_votes():
    state = _voting_state()
    assert "only an extractor" in validate(PURCHASE, 2, Action(purchases=(3,)), state, CFG)


def test_only_an_active_workers_no_vote_can_be_bought():
    state = _voting_state()
    assert "only the vote of an active worker" in validate(PURCHASE, 0, Action(purchases=(1,)), state, CFG)
    assert "already voted yes" in validate(PURCHASE, 0, Action(purchases=(3,)), state, CFG)


def test_a_purchase_the_buyer_cannot_afford_is_refused():
    state = _voting_state()  # average wealth (100+0+20+20)/4 = 35, so one vote costs 1.75
    assert validate(PURCHASE, 0, Action(purchases=(2,)), state, CFG) is None
    poor = make_state([("extractor", 0.1), ("extractor", 0.0), ("worker", 20.0), ("worker", 20.0)])
    poor = record_votes(open_window(poor, 0, "cap", 0.6), CFG, {0: True, 1: True, 2: False, 3: True})
    assert "not enough wealth" in validate(PURCHASE, 0, Action(purchases=(2,)), poor, CFG)


def test_a_decree_needs_a_failed_proposal_from_its_extractor_proposer_holding_over_thirty_percent():
    state = _voting_state()
    assert "only a failed proposal" in validate(DECREE, 0, Action(decree=True), state, CFG)

    failed = make_state([("extractor", 60.0), ("worker", 20.0), ("worker", 20.0)])
    failed = resolve_tally(record_votes(open_window(failed, 0, "tax", 0.1), CFG, {0: True, 1: False, 2: False}), CFG)
    assert validate(DECREE, 0, Action(decree=True), failed, CFG) is None
    assert "only the proposer" in validate(DECREE, 1, Action(decree=True), failed, CFG)

    thin = make_state([("extractor", 10.0), ("worker", 90.0), ("worker", 0.0)])
    thin = resolve_tally(record_votes(open_window(thin, 0, "tax", 0.1), CFG, {0: True, 1: False, 2: False}), CFG)
    assert "needs more than" in validate(DECREE, 0, Action(decree=True), thin, CFG)


def test_an_out_player_cannot_act_and_a_missing_player_is_refused():
    state = with_player(make_state([("worker", 0.0), ("worker", 5.0)]), 0, active=False)
    assert "out of the game" in validate(PROPOSE, 0, Action(), state, CFG)
    assert "no such player" in validate(PROPOSE, 9, Action(), state, CFG)
