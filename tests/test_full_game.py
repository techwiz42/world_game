"""A full game with the five scripted bots runs to completion, under the default rules and length."""
import pytest

from world_game.config import Config
from world_game.engine import run_game
from world_game.outcome import OUTCOMES


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_five_scripted_bots_play_a_full_game_to_an_outcome(seed):
    result = run_game(seed)
    state = result.state
    assert state.ended is True
    assert state.outcome in OUTCOMES
    cfg = Config()
    assert state.round <= cfg.rounds
    # The game stops for one of three reasons: collapse, the round limit, or no active players left.
    assert state.collapsed or state.round == cfg.rounds or not any(p.active for p in state.players)
    last = result.log.events[-1]
    assert last["kind"] == "game_ended"
    assert last["outcome"] == state.outcome
    assert len([e for e in result.log.events if e["kind"] == "round_ended"]) == state.round
