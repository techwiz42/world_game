"""Economy phases (spec section 4), revolt (section 6), and the collapse triggers (section 4)."""
import pytest

from world_game.config import Config
from world_game.phases import (
    collapse_trigger,
    commons_costs,
    economy_update,
    eliminate,
    extraction,
    gifts,
    legitimacy_drift,
    revolt,
    wealth_tax,
)
from world_game.state import active_players, total_wealth
from helpers import CFG, make_state


def test_extraction_is_the_capped_rate_times_economy_times_base_times_advantage():
    state = make_state([("worker", 0.0), ("worker", 0.0)], cap=0.5, economy=500.0)
    state, takes, total = extraction(state, CFG, {0: 1.0, 1: 0.2})
    assert takes[0] == pytest.approx(0.5 * 500.0 * 0.02 * 1.0)  # rate 1.0 is capped to 0.5
    assert takes[1] == pytest.approx(0.2 * 500.0 * 0.02)  # below the cap, so as stated
    assert total == pytest.approx(7.0)
    assert state.commons.economy == pytest.approx(493.0)


def test_extraction_is_capped_at_the_size_of_the_economy():
    cfg = Config(extraction_base=1.0)  # every player would take 10 from a 10-sized economy
    state = make_state([("worker", 0.0)] * 3, economy=10.0)
    state, takes, total = extraction(state, cfg, {0: 1.0, 1: 1.0, 2: 1.0})
    assert total == pytest.approx(10.0)
    assert state.commons.economy == pytest.approx(0.0)
    assert total_wealth(state) == pytest.approx(10.0)


def test_extraction_moves_wealth_out_of_the_economy_and_creates_none():
    state = make_state([("worker", 3.0), ("worker", 1.0), ("extractor", 0.0)], advantages=[0.7, 1.3, 1.0])
    before = total_wealth(state) + state.commons.economy
    state, _, _ = extraction(state, CFG, {0: 0.6, 1: 0.6, 2: 0.6})
    assert total_wealth(state) + state.commons.economy == pytest.approx(before)


def test_gifts_move_money_from_players_into_the_social_reserve():
    state = make_state([("worker", 100.0), ("worker", 100.0)])
    state, given = gifts(state, CFG, {0: 0.5}, {0: 5.0, 1: 0.0})
    assert given[0] == pytest.approx(2.5)
    assert state.players[0].wealth == pytest.approx(97.5)
    assert state.social_reserve == pytest.approx(2.5)
    assert state.commons.social == pytest.approx(1.0 + 2.5 / CFG.social_wealth_unit)
    assert total_wealth(state) + state.social_reserve == pytest.approx(200.0)


def test_tax_takes_a_share_from_everyone_and_gives_half_back_equally():
    state = make_state([("worker", 100.0), ("worker", 200.0)], tax=0.1)
    state, total = wealth_tax(state, CFG)
    assert total == pytest.approx(30.0)
    assert state.social_reserve == pytest.approx(15.0)
    assert state.players[0].wealth == pytest.approx(100.0 - 10.0 + 7.5)
    assert state.players[1].wealth == pytest.approx(200.0 - 20.0 + 7.5)
    assert total_wealth(state) + state.social_reserve == pytest.approx(300.0)


def test_revolt_takes_thirty_percent_from_the_richest_and_shares_it_out_and_resets_legitimacy():
    state = make_state([("worker", 300.0), ("worker", 100.0), ("worker", 100.0)], legitimacy=0.1)
    state, event = revolt(state, CFG)
    assert event["richest"] == 0
    assert event["loss"] == pytest.approx(90.0)
    assert state.players[0].wealth == pytest.approx(240.0)
    assert state.players[1].wealth == pytest.approx(130.0)
    assert state.players[2].wealth == pytest.approx(130.0)
    assert total_wealth(state) == pytest.approx(500.0)
    assert state.legitimacy == pytest.approx(CFG.revolt_reset)


def test_revolt_does_not_happen_at_or_above_the_threshold():
    state = make_state([("worker", 300.0), ("worker", 100.0)], legitimacy=0.3)
    after, event = revolt(state, CFG)
    assert event is None
    assert after == state


def test_environment_pays_for_extraction_then_recovers():
    state = make_state([("worker", 300.0), ("worker", 100.0), ("worker", 100.0)])
    state = commons_costs(state, CFG, extracted=500.0)
    assert state.commons.environment == pytest.approx(0.02)  # 1.0 - 500/500 clamps to 0, then recovers by 0.02


def test_social_stock_pays_for_wealth_above_a_fair_share_then_recovers():
    state = make_state([("worker", 300.0), ("worker", 100.0), ("worker", 100.0)], social=1.0)
    state = commons_costs(state, CFG, extracted=0.0)
    top = 300.0 / 500.0
    after_cost = 1.0 - 0.05 * (top - 1.0 / 3.0)
    expected = after_cost + 0.01 * (1.0 - after_cost)
    assert state.commons.social == pytest.approx(expected)


def test_the_economy_recovers_toward_its_base_in_proportion_to_the_environment():
    state = make_state([("worker", 1.0)], economy=400.0, environment=1.0)
    state = economy_update(state, CFG)
    assert state.commons.economy == pytest.approx(410.0)


def test_legitimacy_drifts_slowly_toward_one_half():
    state = make_state([("worker", 1.0)], legitimacy=0.1)
    assert legitimacy_drift(state, CFG).legitimacy == pytest.approx(0.1 + 0.02 * 0.4)


def test_a_player_whose_wealth_reaches_zero_is_out():
    state = make_state([("worker", 0.0), ("worker", 5.0)])
    state, eliminated = eliminate(state)
    assert eliminated == [0]
    assert [p.index for p in active_players(state)] == [1]


@pytest.mark.parametrize(
    "changes, trigger",
    [
        ({"environment": 0.2}, "environment"),
        ({"social": 0.2}, "social"),
        ({"economy": 40.0}, "economy"),
        ({}, None),
    ],
)
def test_each_collapse_threshold_triggers_collapse(changes, trigger):
    state = make_state([("worker", 1.0)], **{k: v for k, v in changes.items() if k in ("environment", "social")},
                       economy=changes.get("economy", 500.0))
    assert collapse_trigger(state, CFG) == trigger
