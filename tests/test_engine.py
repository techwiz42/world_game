"""The driver: rejected actions change nothing, and the public view hides private state."""
import json

from world_game.actions import Action
from world_game.config import Config
from world_game.engine import public_view, run_game
from helpers import CFG, make_state


class Scripted:
    """A policy that answers each stage with whatever the function returns."""

    def __init__(self, fn):
        self.fn = fn

    def submit(self, stage, public, own_wealth):
        return self.fn(stage, public)


def test_a_rejected_action_leaves_the_game_exactly_as_if_it_had_not_been_made():
    cfg = Config(rounds=1)
    invalid = Scripted(lambda stage, public: {0: Action(extraction_rate=5.0)} if stage == "propose" else {})
    empty = Scripted(lambda stage, public: {})
    rejected_game = run_game(seed=11, cfg=cfg, policy=invalid)
    empty_game = run_game(seed=11, cfg=cfg, policy=empty)
    assert rejected_game.state == empty_game.state
    rejections = [e for e in rejected_game.log.events if e["kind"] == "rejected"]
    assert len(rejections) == 1 and rejections[0]["player"] == 0


def test_the_public_view_never_shows_wealth_or_profiles():
    state = make_state([("extractor", 123.0), ("worker", 456.0)])
    text = json.dumps(public_view(state, CFG))
    assert "wealth" not in text
    assert "profile" not in text
    assert "123.0" not in text and "456.0" not in text


def test_the_public_view_shows_commons_rules_and_roles():
    state = make_state([("extractor", 1.0), ("worker", 1.0)], cap=0.6, tax=0.05, environment=0.7)
    view = public_view(state, CFG)
    assert view["rules"] == {"cap": 0.6, "tax": 0.05}
    assert view["commons"]["environment"] == 0.7
    assert [p["role"] for p in view["players"]] == ["extractor", "worker"]
