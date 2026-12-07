"""The scripted profiles decide from public information and their own wealth only."""
from world_game.actions import PROPOSE, PURCHASE, VOTE, DECREE
from world_game.bots import ScriptedPolicy
from world_game.config import Config
from world_game.engine import DEFAULT_SEATS

CFG = Config()


def _public(*, players, rules=None, env=1.0, social=1.0, pending=None):
    return {
        "round": 0,
        "rounds": 300,
        "commons": {"economy": 500.0, "environment": env, "social": social},
        "rules": rules or {"cap": 1.0, "tax": 0.0},
        "legitimacy": 0.5,
        "collapsed": False,
        "players": [
            {"index": i, "role": role, "active": True, "total_extracted": 0.0, "recruited": 0.0,
             "can_attack": role == "extractor", "enclave": None}
            for i, role in enumerate(players)
        ],
        "wars": [],
        "pending": pending,
        "vote_record": [],
        "record_store": [],
    }


def test_an_opportunist_extracts_at_a_rate_that_follows_the_commons_and_proposes_its_cap():
    policy = ScriptedPolicy(CFG, [("worker", "opportunist")])
    action = policy.submit(PROPOSE, _public(players=["worker"], env=1.0, social=1.0), lambda i: {'wealth': 0.0, 'retainers': 0.0})[0]
    assert abs(action.extraction_rate - 0.5) < 1e-12  # 0.1 + 0.4 x 1.0 x 1.0
    assert action.proposal.parameter == "cap" and action.proposal.value == CFG.opportunist_desired_cap


def test_an_opportunist_pulls_back_as_the_commons_declines():
    policy = ScriptedPolicy(CFG, [("worker", "opportunist")])
    action = policy.submit(PROPOSE, _public(players=["worker"], env=0.25, social=0.5), lambda i: {'wealth': 0.0, 'retainers': 0.0})[0]
    assert abs(action.extraction_rate - 0.15) < 1e-12  # 0.1 + 0.4 x 0.25 x 0.5


def test_an_altruist_gives_half_its_take_and_extracts_at_its_stated_rate():
    policy = ScriptedPolicy(CFG, [("worker", "altruist")])
    action = policy.submit(PROPOSE, _public(players=["worker"]), lambda i: {'wealth': 0.0, 'retainers': 0.0})[0]
    assert action.gift_fraction == 0.5
    assert action.extraction_rate == CFG.altruist_rate


def test_a_bot_votes_for_a_change_only_when_it_moves_nearer_its_desired_value():
    extractor = ScriptedPolicy(CFG, [("extractor", "extractor")])
    pending = {"parameter": "cap", "value": 0.6, "proposer": 1, "votes": [], "bought": [], "price": 0.0, "result": None}
    vote = extractor.submit(VOTE, _public(players=["extractor"], pending=pending), lambda i: {'wealth': 0.0, 'retainers': 0.0})[0]
    assert vote.vote is False  # the extractor wants cap 1.0; 0.6 is further away than 1.0 is

    altruist = ScriptedPolicy(CFG, [("worker", "altruist")])
    assert altruist.submit(VOTE, _public(players=["worker"], pending=pending), lambda i: {'wealth': 0.0, 'retainers': 0.0})[0].vote is True


def test_the_lead_extractor_buys_only_a_change_it_wants_and_only_enough_votes_to_pass_it():
    policy = ScriptedPolicy(CFG, DEFAULT_SEATS)  # extractors at 0 and 4, workers at 1, 2, 3
    players = ["extractor", "worker", "worker", "worker", "extractor"]
    votes = [[0, True], [1, False], [2, False], [3, False], [4, True]]

    unwanted = {"parameter": "cap", "value": 0.6, "proposer": 4, "votes": votes, "bought": [], "price": 1.0, "result": None}
    out = policy.submit(PURCHASE, _public(players=players, pending=unwanted), lambda i: {'wealth': 100.0, 'retainers': 0.0})
    assert 0 not in out

    wanted = {"parameter": "tax", "value": 0.0, "proposer": 0, "votes": votes, "bought": [], "price": 1.0, "result": None}
    public = _public(players=players, rules={"cap": 1.0, "tax": 0.1}, pending=wanted)
    out = policy.submit(PURCHASE, public, lambda i: {'wealth': 100.0, 'retainers': 0.0})
    # Two yes votes of five is short of a majority; buying worker 1 makes three, which also ends the all-workers-no block.
    assert out[0].purchases == (1,)


def test_the_lead_extractor_only_asks_for_its_own_wealth():
    policy = ScriptedPolicy(CFG, DEFAULT_SEATS)
    players = ["extractor", "worker", "worker", "worker", "extractor"]
    votes = [[0, True], [1, False], [2, False], [3, False], [4, True]]
    wanted = {"parameter": "tax", "value": 0.0, "proposer": 0, "votes": votes, "bought": [], "price": 1.0, "result": None}
    asked = []
    policy.submit(PURCHASE, _public(players=players, rules={"cap": 1.0, "tax": 0.1}, pending=wanted), lambda i: asked.append(i) or {'wealth': 100.0, 'retainers': 0.0})
    assert set(asked) <= {0}


def test_a_bot_decrees_only_a_failed_proposal_it_made_and_wants():
    policy = ScriptedPolicy(CFG, DEFAULT_SEATS)
    failed = {"parameter": "tax", "value": 0.0, "proposer": 0, "votes": [], "bought": [], "price": 1.0, "result": "failed"}
    players = ["extractor", "worker", "worker", "worker", "extractor"]
    out = policy.submit(DECREE, _public(players=players, rules={"cap": 1.0, "tax": 0.1}, pending=failed), lambda i: {'wealth': 0.0, 'retainers': 0.0})
    assert out[0].decree is True
    not_its = dict(failed, proposer=4)
    assert 0 not in policy.submit(DECREE, _public(players=players, rules={"cap": 1.0, "tax": 0.1}, pending=not_its), lambda i: {'wealth': 0.0, 'retainers': 0.0})
