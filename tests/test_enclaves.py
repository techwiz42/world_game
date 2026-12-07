"""Enclaves (spec section 10): founding from holdings, viability, upkeep, raids, and falling."""
import pytest

from world_game.enclaves import enclave_round, found_enclaves, holdings
from world_game.state import with_player
from helpers import CFG, make_state


def _holding(state, index, **kw):
    return with_player(state, index, **kw)


def test_cash_and_retainers_make_a_yacht_and_land_and_population_make_a_city():
    state = make_state([("extractor", 300.0), ("worker", 5.0)])
    state = _holding(state, 0, retainers=0.0)
    state = _holding(state, 1, land=10.0, infrastructure=10.0, population=1.0)
    state, events = found_enclaves(state, CFG)
    kinds = {e["player"]: e["enclave"] for e in events if e["kind"] == "enclave_founded"}
    assert kinds[0] == "yacht"
    assert kinds[1] == "city"


def test_retainers_count_toward_the_yacht():
    state = make_state([("worker", 10.0)])
    state = _holding(state, 0, retainers=20.0)
    yacht, city, goodwill = holdings(state.players[0], CFG)
    assert yacht == pytest.approx(10.0 + 20.0 * CFG.retainer_value)
    assert goodwill == 0.0


def test_money_given_to_the_social_stock_is_goodwill_that_keeps_an_altruist_alive():
    poor_altruist = _holding(make_state([("worker", 0.0)]), 0, contributed=0.0)
    kind_money = _holding(make_state([("worker", 0.0)]), 0, contributed=20.0)
    _, _, none_good = holdings(poor_altruist.players[0], CFG)
    _, _, good = holdings(kind_money.players[0], CFG)
    assert none_good == 0.0 and good == pytest.approx(20.0 * CFG.goodwill_weight)
    _, events = found_enclaves(kind_money, CFG)
    assert any(e["kind"] == "enclave_founded" for e in events)
    _, events = found_enclaves(poor_altruist, CFG)
    assert any(e["kind"] == "enclave_fell" for e in events)


def test_a_player_below_the_viability_minimum_does_not_found_an_enclave():
    state = make_state([("worker", 1.0)])
    state, events = found_enclaves(state, CFG)
    assert state.players[0].active is False
    assert [e["kind"] for e in events if e["kind"] != "record_created"] == ["enclave_fell"]


def test_upkeep_is_spent_each_round_and_a_standing_enclave_is_reported_with_its_reserve():
    state = make_state([("extractor", 300.0)])
    state, _ = found_enclaves(state, CFG)
    reserve = state.players[0].enclave_reserve
    state, events = enclave_round(state, CFG, {0: 0.99})  # no raid: draw above the chance
    assert state.players[0].enclave_reserve == pytest.approx(reserve - CFG.yacht_upkeep)
    assert events == []


def test_a_raid_takes_a_share_of_the_reserve():
    state = make_state([("extractor", 300.0)])
    state, _ = found_enclaves(state, CFG)
    reserve = state.players[0].enclave_reserve - CFG.yacht_upkeep
    state, events = enclave_round(state, CFG, {0: 0.0})  # a draw under the raid chance
    assert events[0]["kind"] == "raid"
    assert state.players[0].enclave_reserve == pytest.approx(reserve * (1 - CFG.raid_fraction))


def test_an_enclave_falls_when_its_reserve_is_used_up_and_the_player_is_out():
    state = make_state([("worker", 300.0)])
    state, _ = found_enclaves(state, CFG)
    state = _holding(state, 0, enclave_reserve=CFG.city_upkeep - 0.5, enclave="city")
    state, events = enclave_round(state, CFG, {0: 0.99})
    assert state.players[0].active is False
    assert any(e["kind"] == "enclave_fell" and e["reason"] == "scarcity" for e in events)
