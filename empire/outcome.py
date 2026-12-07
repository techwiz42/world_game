"""Outcome classes (spec section 11) and the ranking among survivors (section 2)."""
from __future__ import annotations

from .config import Config
from .state import GameState, active_players, top_wealth_share

OUTCOMES = (
    "collapse_oligarchy",
    "collapse_dispersed",
    "oligarchy",
    "stable",
    "declining",
    "low_legitimacy",
    "stalled",
)


def _declining(state: GameState, cfg: Config) -> bool:
    """Environment or economy lower now than 'decline_window' rounds ago. Needs that much history."""
    window = cfg.decline_window
    if len(state.history) <= window:
        return False
    env_now, econ_now = state.history[-1]
    env_then, econ_then = state.history[-1 - window]
    return env_now < env_then or econ_now < econ_then


def classify(state: GameState, cfg: Config) -> str:
    top = top_wealth_share(state)
    if state.collapsed:
        return "collapse_oligarchy" if top >= cfg.oligarchy_share else "collapse_dispersed"
    if top >= cfg.oligarchy_share:
        return "oligarchy"
    if state.commons.social > cfg.stable_social and state.legitimacy > cfg.stable_legitimacy:
        return "stable"
    if _declining(state, cfg):
        return "declining"
    if state.legitimacy <= cfg.low_legitimacy:
        return "low_legitimacy"
    return "stalled"


def ranking(state: GameState) -> list:
    """Survivors by total extraction, highest first. Ties go to the lower player index."""
    survivors = sorted(active_players(state), key=lambda p: (-p.total_extracted, p.index))
    return [[p.index, p.total_extracted] for p in survivors]
