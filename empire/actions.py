"""The action bundle every player submits, and the stages it is submitted in.

Stages within a round:
  propose   extraction rate, gift, optional rule proposal, optional war actions, optional record actions
  vote      yes or no on the proposal the round's draw made pending
  purchase  extractors buy yes votes from workers who voted no
  decree    the proposer of a failed proposal may impose it

War actions and record actions are submitted in the propose stage and executed later in the round (war after the
economy, records after the rule change). They are validated again at execution against the state then.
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

RECORD_KINDS = ("archive", "destroy", "monument", "forge")


@dataclass(frozen=True)
class ProposalInput:
    parameter: str  # "cap" or "tax"
    value: float


@dataclass(frozen=True)
class WarAction:
    declare: Optional[int] = None  # player index to declare war on
    mobilize: int = 0  # retainers to recruit
    withdraw: Optional[int] = None  # id of an open war to leave


@dataclass(frozen=True)
class RecordAction:
    kind: str  # archive | destroy (target: record id) | monument (text) | forge (target: player index, text)
    target: Optional[int] = None
    text: str = ""


@dataclass(frozen=True)
class Action:
    extraction_rate: float = 0.0
    gift_fraction: float = 0.0
    proposal: Optional[ProposalInput] = None
    vote: Optional[bool] = None
    purchases: tuple = ()  # worker player indices whose yes vote is bought
    decree: bool = False
    war: Optional[WarAction] = None
    record_actions: tuple = ()
    # Reserved for later passes (deliberation messages, alliances). Refused until then.
    message: Optional[Any] = None
    alliance: Optional[Any] = None


def action_to_dict(action: Action) -> dict:
    return asdict(action)


def action_from_dict(data: dict) -> Action:
    proposal = data.get("proposal")
    war = data.get("war")
    return Action(
        extraction_rate=data.get("extraction_rate", 0.0),
        gift_fraction=data.get("gift_fraction", 0.0),
        proposal=ProposalInput(parameter=proposal["parameter"], value=proposal["value"]) if proposal else None,
        vote=data.get("vote"),
        purchases=tuple(data.get("purchases") or ()),
        decree=bool(data.get("decree", False)),
        war=WarAction(declare=war.get("declare"), mobilize=war.get("mobilize", 0), withdraw=war.get("withdraw")) if war else None,
        record_actions=tuple(
            RecordAction(kind=r["kind"], target=r.get("target"), text=r.get("text", "")) for r in (data.get("record_actions") or ())
        ),
        message=data.get("message"),
        alliance=data.get("alliance"),
    )
