"""Pass 2 end to end: intent stays out of the log, games with wars, records and enclaves replay exactly, a collapse
continues into the enclave phase, and the run report is written from the log."""
import json

import pytest

from world_game.bots import reveal_intents
from world_game.config import Config
from world_game.engine import DEFAULT_SEATS, replay, run_game
from world_game.outcome import OUTCOMES
from world_game.report import render


@pytest.fixture(scope="module")
def collapsing_game():
    """Seed 7 collapses the commons early and founds enclaves; it is the reference game for the pass-2 path."""
    return run_game(seed=7)


def test_intent_is_never_written_to_the_log_during_the_game(collapsing_game):
    text = collapsing_game.log.to_jsonl()
    for appetite in reveal_intents(7, DEFAULT_SEATS).values():
        assert repr(appetite) not in text
        assert f"{appetite:.6f}" not in text


def test_intent_is_recomputable_from_the_seed_after_the_game(collapsing_game):
    first = reveal_intents(7, DEFAULT_SEATS)
    again = reveal_intents(7, DEFAULT_SEATS)
    assert first == again
    assert set(first) == {0, 1, 2, 3, 4}


def test_the_collapse_continues_the_game_with_enclaves_until_they_fall(collapsing_game):
    events = collapsing_game.log.events
    kinds = [e["kind"] for e in events]
    assert "collapse" in kinds
    assert "enclave_founded" in kinds
    collapse_round = next(e["round"] for e in events if e["kind"] == "collapse")
    after = [e for e in events if e["kind"] == "round_ended" and e["round"] > collapse_round]
    assert after, "the game must continue after the collapse while enclaves stand"
    assert all(e["collapsed"] for e in after)
    end = events[-1]
    assert end["kind"] == "game_ended"
    assert end["collapsed"] is True
    assert end["outcome"] in OUTCOMES


def test_no_war_is_declared_after_the_collapse(collapsing_game):
    events = collapsing_game.log.events
    collapse_round = next(e["round"] for e in events if e["kind"] == "collapse")
    assert not [e for e in events if e["kind"] == "war_declared" and e["round"] >= collapse_round]


@pytest.mark.parametrize("seed", [1, 2, 3, 7, 11])
def test_pass_two_games_replay_exactly(seed):
    result = run_game(seed)
    rebuilt = replay(result.log.events)
    assert rebuilt.log.events == result.log.events
    assert rebuilt.state.outcome == result.state.outcome


def test_a_game_with_wars_records_and_forgery_replays_exactly():
    # A forgery is not chosen by the bots; build one by hand through the real driver.
    from world_game.actions import Action, RecordAction, WarAction

    class Scripted:
        def __init__(self):
            self.round = 0

        def submit(self, stage, public, own):
            if stage != "propose":
                return {}
            if public["round"] == 0:
                return {0: Action(war=WarAction(mobilize=3)), 2: Action(record_actions=(RecordAction(kind="monument", text="we held the line"),))}
            if public["round"] == 1:
                return {1: Action(record_actions=(RecordAction(kind="forge", target=2, text="we surrendered"),))}
            return {}

    rich = Config(rounds=3, wealth_low=100.0, wealth_high=100.0)  # enough wealth for the archive, mobilize and forge costs
    result = run_game(seed=5, cfg=rich, seats=DEFAULT_SEATS, policy=Scripted())
    kinds = [e["kind"] for e in result.log.events]
    assert "mobilized" in kinds
    assert any(e["kind"] == "record_created" and e["provenance"] == "forged" for e in result.log.events)
    assert replay(result.log.events).log.events == result.log.events


def test_the_run_report_is_written_from_the_log_and_names_the_outcome(collapsing_game):
    text = render(collapsing_game.log.events)
    assert text.startswith("EMPIRE RUN REPORT")
    assert "outcome: " in text
    assert "THE COMMONS COLLAPSED" in text
    assert "ENCLAVES" in text and "founded a" in text
    assert "RANKING" in text


def test_the_report_marks_a_partial_log():
    result = run_game(seed=2, cfg=Config(rounds=3))
    partial = [e for e in result.log.events if e["kind"] != "game_ended"]
    assert "did not finish" in render(partial)


def test_the_log_is_json_lines_and_each_line_parses(collapsing_game):
    for line in collapsing_game.log.to_jsonl().splitlines():
        json.loads(line)
