"""Hand-built states for tests. Each entry of `players` is (role, wealth); advantage is 1.0 unless given."""
from world_game.config import Config
from world_game.state import Commons, GameState, Player, Rules


def make_state(
    players,
    *,
    cap=1.0,
    tax=0.0,
    economy=500.0,
    environment=1.0,
    social=1.0,
    legitimacy=0.5,
    pending=None,
    history=(),
    collapsed=False,
    round_no=0,
    advantages=None,
):
    advantages = advantages or [1.0] * len(players)
    people = tuple(
        Player(index=i, role=role, profile=None, advantage=advantages[i], wealth=wealth)
        for i, (role, wealth) in enumerate(players)
    )
    return GameState(
        round=round_no,
        players=people,
        rules=Rules(cap=cap, tax=tax),
        commons=Commons(economy=economy, environment=environment, social=social),
        legitimacy=legitimacy,
        pending=pending,
        history=tuple(history),
        collapsed=collapsed,
    )


CFG = Config()
