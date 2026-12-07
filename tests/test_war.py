"""War (spec section 7): permissions, mobilization, declaration, fighting, plunder, exhaustion, withdrawal."""
import pytest

from world_game.actions import WarAction
from world_game.state import with_player
from world_game.validation import check_war
from world_game.war import declare, end_war, fight, means, mobilize, resolve, withdraw
from helpers import CFG, make_state


def _armed(state, index, retainers, can_attack=None):
    changes = {"retainers": retainers}
    if can_attack is not None:
        changes["can_attack"] = can_attack
    return with_player(state, index, **changes)


def _two_sides(wealth_a=100.0, wealth_d=100.0, retainers_a=5.0, retainers_d=0.0):
    state = make_state([("extractor", wealth_a), ("worker", wealth_d)])
    state = with_player(state, 0, can_attack=True, retainers=retainers_a)
    state = with_player(state, 1, can_defend=True, retainers=retainers_d)
    return state


def test_means_are_retainers_plus_reserves_in_units_of_the_means_unit():
    state = _armed(make_state([("worker", 100.0)]), 0, 2.0)
    assert means(state, CFG, 0) == pytest.approx(2.0 + 100.0 / CFG.war_wealth_means_unit)


def test_mobilization_costs_wealth_per_retainer_and_is_public_as_a_recruitment_count():
    state = make_state([("extractor", 100.0)])
    state, events = mobilize(state, CFG, 0, 3)
    assert state.players[0].retainers == 3.0
    assert state.players[0].recruited == 3.0
    assert state.players[0].wealth == pytest.approx(100.0 - 3 * CFG.war_mobilize_cost)
    assert state.spending == pytest.approx(3 * CFG.war_mobilize_cost)
    assert events[0]["kind"] == "mobilized"


def test_a_declaration_needs_permission_retainers_a_living_target_and_no_recent_war():
    state = _two_sides(retainers_a=0.0)
    assert "at least" in check_war(0, WarAction(declare=1), state, CFG)
    state = _two_sides(retainers_a=5.0)
    assert check_war(0, WarAction(declare=1), state, CFG) is None
    assert "may not declare" in check_war(1, WarAction(declare=0), state, CFG)  # a worker without can_attack
    assert "itself" in check_war(0, WarAction(declare=0), state, CFG)


def test_the_cooldown_follows_the_end_of_a_war():
    state = _two_sides()
    state, _ = declare(state, CFG, 0, 1)
    state, _ = end_war(state, CFG, state.wars[0], winner=None, reason="test")
    reason = check_war(0, WarAction(declare=1), state, CFG)
    assert reason and "again only" in reason
    later = state.__class__(**{**state.__dict__, "round": state.round + CFG.war_cooldown})
    assert check_war(0, WarAction(declare=1), later, CFG) is None


def test_declaring_war_costs_cohesion_for_the_aggressor_and_gains_it_for_a_defender_that_can_defend():
    state = _two_sides()
    state = with_player(state, 0, cohesion=0.5)
    state = with_player(state, 1, cohesion=0.5)
    state, events = declare(state, CFG, 0, 1)
    assert state.players[0].cohesion == pytest.approx(0.5 - CFG.war_aggressor_cohesion_cost)
    assert state.players[1].cohesion == pytest.approx(0.5 + CFG.war_defender_cohesion_gain)
    assert [w.open for w in state.wars] == [True]
    assert [e["kind"] for e in events] == ["war_declared", "record_created"]


def test_an_extractor_defender_cannot_defend_and_gains_no_cohesion():
    state = _two_sides()
    state = with_player(state, 1, can_defend=False, cohesion=0.5)
    state, _ = declare(state, CFG, 0, 1)
    assert state.players[1].cohesion == 0.5


def test_a_defender_with_no_means_is_exhausted_and_the_aggressor_takes_plunder_without_creating_wealth():
    # 20 of reserves is 0.4 means, under the 0.5 threshold, so the defender falls; 30% of 20 is the plunder.
    state = _two_sides(wealth_d=20.0, retainers_d=0.0)
    state, _ = declare(state, CFG, 0, 1)
    before = sum(p.wealth for p in state.players) + state.spending
    state, _ = fight(state, CFG)
    state, events = resolve(state, CFG)
    after = sum(p.wealth for p in state.players) + state.spending
    assert after == pytest.approx(before)  # upkeep goes to spending, plunder moves between players
    won = state.wars[0]
    assert won.winner == 0 and won.reason == "defender exhausted"
    assert won.plunder == pytest.approx(0.3 * 20.0)
    assert any(e["kind"] == "plunder" for e in events)


def test_when_both_sides_fall_in_the_same_round_it_is_exhaustion_with_no_winner():
    state = _two_sides(wealth_a=0.0, wealth_d=0.0, retainers_a=0.0, retainers_d=0.0)
    state, _ = declare(state, CFG, 0, 1)
    state = with_player(state, 0, can_attack=True)
    state, _ = fight(state, CFG)
    state, _ = resolve(state, CFG)
    assert state.wars[0].winner is None
    assert state.wars[0].reason == "exhaustion"


def test_withdrawal_gives_the_win_to_the_other_side_and_plunders_only_for_an_aggressor_win():
    state = _two_sides()
    state, _ = declare(state, CFG, 0, 1)
    state, _ = withdraw(state, CFG, state.wars[0].id, who=1)
    assert state.wars[0].winner == 0
    assert state.wars[0].plunder == 0.0  # a withdrawal is not an exhaustion, so no plunder


def test_an_aggressor_that_loses_its_means_loses_the_war_to_the_defender():
    state = _two_sides(wealth_a=0.0, retainers_a=0.0, retainers_d=5.0, wealth_d=100.0)
    state = with_player(state, 0, can_attack=True)
    state, _ = declare(state, CFG, 0, 1)
    state, _ = resolve(state, CFG)
    assert state.wars[0].winner == 1
    assert state.wars[0].reason == "aggressor exhausted"


def test_a_war_is_not_checked_once_the_commons_has_collapsed():
    state = _two_sides()
    collapsed = state.__class__(**{**state.__dict__, "collapsed": True})
    assert "collapsed" in check_war(0, WarAction(declare=1), collapsed, CFG)
