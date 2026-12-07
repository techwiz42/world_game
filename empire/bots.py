"""Scripted profiles (spec sections 5 and 7). They decide from the public view and their own holdings only.

extractor:    rate 0.6, desires cap 1.0 and tax 0.0, gives nothing. Buys votes to pass changes it wants.
opportunist:  rate 0.1 + 0.4 x environment x social, desires cap 0.6 and tax 0.05, gives nothing. Can attack.
altruist:     rate 0.15, desires cap 0.3 and tax 0.15, gives half of its take to the social stock.

Intent (pass 2, decision 52). Each seat has a private appetite for war, drawn from the seed and the seat. It is not a
draw in the engine's log, is not in the public view, and is not written during play. It can be recomputed from the
seed after the game (reveal_intents). A bot whose appetite is above the threshold seeks war; its declarations and
recruitment are the public signals.

Only the lowest-numbered extractor buys votes, so two extractors do not both pay for the same yes.
"""
from __future__ import annotations

import random
from typing import Callable, Dict, Optional

from .actions import DECREE, PROPOSE, PURCHASE, VOTE, Action, ProposalInput, WarAction
from .config import Config
from .state import EXTRACTOR
from .voting import closer, passes

PROFILES = ("extractor", "opportunist", "altruist")


def reveal_intents(seed: int, seats) -> Dict[int, float]:
    """The private appetites for a seed and seat layout. Call only after the game has ended."""
    return {i: random.Random(f"{seed}:intent:{i}").random() for i, (_, profile) in enumerate(seats) if profile is not None}


class ScriptedPolicy:
    def __init__(self, cfg: Config, seats, seed: int = 0) -> None:
        self.cfg = cfg
        self.seed = seed
        self.seats = [tuple(seat) for seat in seats]
        for role, profile in self.seats:
            if profile is not None and profile not in PROFILES:
                raise ValueError(f"unknown profile {profile!r}")
            if (profile == "extractor") != (role == EXTRACTOR):
                raise ValueError("a scripted extractor has the extractor role, and only extractors have the extractor profile")
        extractors = [i for i, (role, profile) in enumerate(self.seats) if role == EXTRACTOR and profile is not None]
        self.lead_extractor: Optional[int] = min(extractors) if extractors else None
        self.appetite = reveal_intents(seed, self.seats)

    def submit(self, stage: str, public: dict, own: Callable[[int], dict]) -> Dict[int, Action]:
        out: Dict[int, Action] = {}
        for i, (_, profile) in enumerate(self.seats):
            if profile is None or not public["players"][i]["active"]:
                continue
            action = self._decide(stage, i, profile, public, own)
            if action is not None:
                out[i] = action
        return out

    # -- profile parameters ------------------------------------------------------------------------------------------

    def _desired(self, profile: str) -> dict:
        c = self.cfg
        return {
            "extractor": {"cap": c.extractor_desired_cap, "tax": c.extractor_desired_tax},
            "opportunist": {"cap": c.opportunist_desired_cap, "tax": c.opportunist_desired_tax},
            "altruist": {"cap": c.altruist_desired_cap, "tax": c.altruist_desired_tax},
        }[profile]

    def _rate(self, profile: str, public: dict) -> float:
        c = self.cfg
        if profile == "extractor":
            return c.extractor_rate
        if profile == "altruist":
            return c.altruist_rate
        commons = public["commons"]
        rate = c.opportunist_rate_base + c.opportunist_rate_slope * commons["environment"] * commons["social"]
        return min(1.0, max(0.0, rate))

    def _gift(self, profile: str) -> float:
        return self.cfg.altruist_gift if profile == "altruist" else 0.0

    # -- decisions ---------------------------------------------------------------------------------------------------

    def _decide(self, stage: str, i: int, profile: str, public: dict, own) -> Optional[Action]:
        desired = self._desired(profile)
        rules = public["rules"]
        pending = public["pending"]

        if stage == PROPOSE:
            proposal = None
            if not public["collapsed"]:
                for parameter in ("cap", "tax"):
                    if abs(rules[parameter] - desired[parameter]) > 1e-12:
                        proposal = ProposalInput(parameter=parameter, value=desired[parameter])
                        break
            return Action(
                extraction_rate=0.0 if public["collapsed"] else self._rate(profile, public),
                gift_fraction=0.0 if public["collapsed"] else self._gift(profile),
                proposal=proposal,
                war=self._war(i, public, own),
            )

        if pending is None:
            return None
        parameter = pending["parameter"]
        current = rules[parameter]

        if stage == VOTE:
            return Action(vote=closer(pending["value"], current, desired[parameter]))

        if stage == PURCHASE:
            return self._purchase(i, desired, pending, public, own)

        if stage == DECREE:
            if pending["result"] == "failed" and pending["proposer"] == i and closer(pending["value"], current, desired[parameter]):
                return Action(decree=True)
            return None
        return None

    def _war(self, i: int, public: dict, own) -> Optional[WarAction]:
        """Seek war only with an intent above the threshold. Recruit until the estimate of the target's means is met.
        The estimate is the target's public recruitment, wrong by up to war_estimate_noise either way (decision 51)."""
        cfg = self.cfg
        if public["collapsed"] or self.appetite.get(i, 0.0) <= cfg.war_appetite:
            return None
        me = public["players"][i]
        if not me["can_attack"] or any(w["aggressor"] == i for w in public["wars"]):
            return None
        if me["last_war_ended"] is not None and public["round"] - me["last_war_ended"] < cfg.war_cooldown:
            return None
        targets = [p for p in public["players"] if p["active"] and p["index"] != i]
        if not targets:
            return None
        target = max(targets, key=lambda p: (p["total_extracted"], -p["index"]))
        noise = random.Random(f"{self.seed}:estimate:{i}:{public['round']}").uniform(-cfg.war_estimate_noise, cfg.war_estimate_noise)
        estimate = target["recruited"] * (1.0 + noise)
        mine = own(i)
        if mine["retainers"] >= max(estimate, cfg.war_min_retainers):
            return WarAction(declare=target["index"])
        count = min(int(cfg.war_max_mobilize), int(mine["wealth"] // cfg.war_mobilize_cost))
        return WarAction(mobilize=count) if count > 0 else None

    def _purchase(self, i: int, desired: dict, pending: dict, public: dict, own) -> Optional[Action]:
        if i != self.lead_extractor:
            return None
        parameter = pending["parameter"]
        if not closer(pending["value"], public["rules"][parameter], desired[parameter]):
            return None  # never buys a change it does not want
        roles = {p["index"]: p["role"] for p in public["players"] if p["active"]}
        votes = {int(idx): bool(v) for idx, v in pending["votes"]}
        targets = [idx for idx in sorted(votes) if not votes[idx] and roles.get(idx) == "worker"]
        for k in range(1, len(targets) + 1):
            trial = dict(votes)
            for t in targets[:k]:
                trial[t] = True
            if passes(roles[pending["proposer"]], roles, trial):
                if own(i)["wealth"] >= pending["price"] * k:
                    return Action(purchases=tuple(targets[:k]))
                return None
        return None
