"""Scripted profiles (spec section 5). They decide from the public view and their own wealth, nothing else.

extractor:    rate 0.6, desires cap 1.0 and tax 0.0, gives nothing. Buys votes to pass changes it wants.
opportunist:  rate 0.1 + 0.4 x environment x social, desires cap 0.6 and tax 0.05, gives nothing.
altruist:     rate 0.15, desires cap 0.3 and tax 0.15, gives half of its take to the social stock.

Only the lowest-numbered extractor buys votes, so two extractors do not both pay for the same yes.
"""
from __future__ import annotations

from typing import Callable, Dict, Optional

from .actions import PROPOSE, PURCHASE, VOTE, DECREE, Action, ProposalInput
from .config import Config
from .state import EXTRACTOR
from .voting import closer, passes

PROFILES = ("extractor", "opportunist", "altruist")


class ScriptedPolicy:
    def __init__(self, cfg: Config, seats) -> None:
        self.cfg = cfg
        self.seats = [tuple(seat) for seat in seats]
        for role, profile in self.seats:
            if profile is not None and profile not in PROFILES:
                raise ValueError(f"unknown profile {profile!r}")
            if (profile == "extractor") != (role == EXTRACTOR):
                raise ValueError("a scripted extractor has the extractor role, and only extractors have the extractor profile")
        extractors = [i for i, (role, _) in enumerate(self.seats) if role == EXTRACTOR and self.seats[i][1] is not None]
        self.lead_extractor: Optional[int] = min(extractors) if extractors else None

    def submit(self, stage: str, public: dict, own_wealth: Callable[[int], float]) -> Dict[int, Action]:
        out: Dict[int, Action] = {}
        for i, (_, profile) in enumerate(self.seats):
            if profile is None or not public["players"][i]["active"]:
                continue
            action = self._decide(stage, i, profile, public, own_wealth)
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

    def _decide(self, stage: str, i: int, profile: str, public: dict, own_wealth: Callable[[int], float]) -> Optional[Action]:
        desired = self._desired(profile)
        rules = public["rules"]
        pending = public["pending"]

        if stage == PROPOSE:
            proposal = None
            for parameter in ("cap", "tax"):
                if abs(rules[parameter] - desired[parameter]) > 1e-12:
                    proposal = ProposalInput(parameter=parameter, value=desired[parameter])
                    break
            return Action(extraction_rate=self._rate(profile, public), gift_fraction=self._gift(profile), proposal=proposal)

        if pending is None:
            return None
        parameter = pending["parameter"]
        current = rules[parameter]

        if stage == VOTE:
            return Action(vote=closer(pending["value"], current, desired[parameter]))

        if stage == PURCHASE:
            return self._purchase(i, desired, pending, public, own_wealth)

        if stage == DECREE:
            if pending["result"] == "failed" and pending["proposer"] == i and closer(pending["value"], current, desired[parameter]):
                return Action(decree=True)
            return None
        return None

    def _purchase(self, i: int, desired: dict, pending: dict, public: dict, own_wealth: Callable[[int], float]) -> Optional[Action]:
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
                if own_wealth(i) >= pending["price"] * k:
                    return Action(purchases=tuple(targets[:k]))
                return None
        return None
