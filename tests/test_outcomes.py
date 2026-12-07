"""Outcome classes (spec section 11), each with a hand-built final state that falls clearly into it, and the ranking."""
from world_game.outcome import classify, ranking
from world_game.state import with_player
from helpers import CFG, make_state

EVEN = [("worker", 100.0), ("worker", 100.0), ("worker", 100.0)]


def _falling_env_history(length):
    """Environment falls by 0.01 a round from 0.9; economy flat."""
    return tuple((0.9 - 0.01 * i, 500.0) for i in range(length))


def test_collapse_with_an_oligarch_is_collapse_oligarchy():
    state = make_state([("worker", 900.0), ("worker", 50.0), ("worker", 50.0)], collapsed=True)
    assert classify(state, CFG) == "collapse_oligarchy"


def test_collapse_with_wealth_spread_out_is_collapse_dispersed():
    assert classify(make_state(EVEN, collapsed=True), CFG) == "collapse_dispersed"


def test_a_top_share_of_at_least_half_without_collapse_is_oligarchy_even_when_stable_would_fit():
    state = make_state([("worker", 800.0), ("worker", 100.0), ("worker", 100.0)], social=0.9, legitimacy=0.9)
    assert classify(state, CFG) == "oligarchy"


def test_high_social_stock_and_legitimacy_is_stable():
    assert classify(make_state(EVEN, social=0.8, legitimacy=0.6), CFG) == "stable"


def test_a_falling_environment_over_fifty_rounds_is_declining():
    state = make_state(EVEN, social=0.3, legitimacy=0.6, history=_falling_env_history(51))
    assert classify(state, CFG) == "declining"


def test_fifty_rounds_of_history_is_not_enough_to_call_decline():
    state = make_state(EVEN, social=0.3, legitimacy=0.6, history=_falling_env_history(50))
    assert classify(state, CFG) == "stalled"


def test_low_legitimacy_without_decline_is_low_legitimacy():
    assert classify(make_state(EVEN, social=0.3, legitimacy=0.3), CFG) == "low_legitimacy"


def test_neither_stable_nor_declining_nor_low_legitimacy_is_stalled():
    assert classify(make_state(EVEN, social=0.3, legitimacy=0.5), CFG) == "stalled"


def test_ranking_orders_survivors_by_total_extraction():
    state = make_state([("worker", 1.0), ("worker", 1.0), ("worker", 1.0)])
    state = with_player(state, 0, total_extracted=5.0)
    state = with_player(state, 1, total_extracted=9.0)
    state = with_player(state, 2, total_extracted=9.0)
    assert ranking(state) == [[1, 9.0], [2, 9.0], [0, 5.0]]


def test_an_eliminated_player_is_not_ranked():
    state = make_state([("worker", 1.0), ("worker", 1.0)])
    state = with_player(state, 0, active=False, total_extracted=50.0)
    state = with_player(state, 1, total_extracted=1.0)
    assert ranking(state) == [[1, 1.0]]
