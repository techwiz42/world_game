"""The action bundle every player submits, and the stages it is submitted in.

A round has four submission stages:
  propose  extraction rate, gift, and (optionally) a rule proposal
  vote     yes or no on the proposal that the round's draw made pending
  purchase extractors buy yes votes from workers who voted no
  decree   the proposer of a failed proposal may impose it

A player who submits nothing in a stage is treated as submitting an empty action.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Optional

PROPOSE = "propose"
VOTE = "vote"
PURCHASE = "purchase"
DECREE = "decree"
STAGES = (PROPOSE, VOTE, PURCHASE, DECREE)


@dataclass(frozen=True)
class ProposalInput:
    parameter: str  # "cap" or "tax"
    value: float


@dataclass(frozen=True)
class Action:
    extraction_rate: float = 0.0
    gift_fraction: float = 0.0
    proposal: Optional[ProposalInput] = None
    vote: Optional[bool] = None
    purchases: tuple = ()  # worker player indices whose yes vote is bought
    decree: bool = False
    # Reserved for later passes (war, deliberation messages, alliances). Pass 1 rejects any value here.
    war: Optional[Any] = None
    message: Optional[Any] = None
    alliance: Optional[Any] = None


def action_to_dict(action: Action) -> dict:
    return asdict(action)


def action_from_dict(data: dict) -> Action:
    proposal = data.get("proposal")
    return Action(
        extraction_rate=data.get("extraction_rate", 0.0),
        gift_fraction=data.get("gift_fraction", 0.0),
        proposal=ProposalInput(parameter=proposal["parameter"], value=proposal["value"]) if proposal else None,
        vote=data.get("vote"),
        purchases=tuple(data.get("purchases") or ()),
        decree=bool(data.get("decree", False)),
        war=data.get("war"),
        message=data.get("message"),
        alliance=data.get("alliance"),
    )
