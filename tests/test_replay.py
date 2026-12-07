"""Replay: a logged game reconstructs exactly from its log. Tampering with the log is refused."""
import copy

import pytest

from world_game.config import Config
from world_game.draws import ReplayError
from world_game.engine import replay, run_game, state_digest
from world_game.log import EventLog


@pytest.fixture(scope="module")
def game():
    return run_game(seed=3, cfg=Config(rounds=40))


def test_a_logged_game_reconstructs_exactly_from_its_log(game):
    rebuilt = replay(game.log.events)
    assert rebuilt.log.events == game.log.events
    assert state_digest(rebuilt.state) == state_digest(game.state)
    assert rebuilt.state.outcome == game.state.outcome


def test_the_log_survives_a_round_trip_through_a_file(game, tmp_path):
    path = tmp_path / "game.jsonl"
    game.log.save(path)
    events = EventLog.load(path)
    assert replay(events).log.events == game.log.events


def test_a_changed_draw_is_refused(game):
    events = copy.deepcopy(game.log.events)
    draw = next(e for e in events if e["kind"] == "draw" and e["label"] == "setup.wealth.0")
    draw["value"] = draw["value"] + 1.0
    with pytest.raises(ReplayError):
        replay(events)


def test_a_changed_submission_is_refused(game):
    events = copy.deepcopy(game.log.events)
    submission = next(e for e in events if e["kind"] == "submissions" and e["stage"] == "propose")
    submission["actions"]["0"]["extraction_rate"] = 0.123
    with pytest.raises(ReplayError):
        replay(events)


def test_a_log_without_its_start_is_refused(game):
    with pytest.raises(ReplayError):
        replay(game.log.events[1:])


def test_different_seeds_give_different_games():
    cfg = Config(rounds=40)
    assert state_digest(run_game(seed=1, cfg=cfg).state) != state_digest(run_game(seed=2, cfg=cfg).state)
