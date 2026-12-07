"""Every numeric constant of the Empire engine, in one frozen dataclass.

Defaults are the values stated in empire_spec.md. Where the spec gives no number, the default is a decision and is
recorded in DESIGN_NOTES.md. Nothing else in the package holds a tuning constant.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # Length of the game (section 2).
    rounds: int = 300

    # Setup (section 3).
    advantage_low: float = 0.7
    advantage_high: float = 1.3
    wealth_low: float = 0.0
    wealth_high: float = 5.0
    economy_start: float = 500.0
    environment_start: float = 1.0
    social_start: float = 1.0
    legitimacy_start: float = 0.5  # not stated in the spec (DESIGN_NOTES 3)

    # Rules (section 5).
    start_cap: float = 1.0
    start_tax: float = 0.0
    cap_min: float = 0.0
    cap_max: float = 1.0
    tax_min: float = 0.0
    tax_max: float = 1.0  # not stated (DESIGN_NOTES 5)

    # Extraction, costs and recovery (section 4).
    extraction_base: float = 0.02
    economy_base: float = 500.0
    environment_cost: float = 1.0
    environment_scale: float = 500.0
    environment_recovery: float = 0.02
    social_cost: float = 0.05
    social_recovery: float = 0.01
    economy_recovery: float = 0.1
    tax_social_share: float = 0.5  # "half goes to the social stock"
    social_wealth_unit: float = 500.0  # wealth per point of social stock (DESIGN_NOTES 2)

    # Rule change and vote purchase (section 5).
    rule_change_probability: float = 0.25
    purchase_price_factor: float = 0.05
    purchase_pressure: float = 0.0
    purchase_pressure_factor: float = 5.0
    decree_wealth_share: float = 0.30

    # Legitimacy (section 6).
    consensus_legitimacy_gain: float = 0.05
    purchase_legitimacy_cost: float = 0.05
    decree_legitimacy_cost: float = 0.15
    legitimacy_target: float = 0.5
    legitimacy_drift: float = 0.02  # "slowly" (DESIGN_NOTES 4)
    revolt_threshold: float = 0.2
    revolt_loss: float = 0.30
    revolt_reset: float = 0.40

    # Collapse (section 4) and outcome classes (section 11).
    collapse_environment: float = 0.25
    collapse_social: float = 0.25
    collapse_economy: float = 50.0
    oligarchy_share: float = 0.5
    stable_social: float = 0.5
    stable_legitimacy: float = 0.4
    low_legitimacy: float = 0.4
    decline_window: int = 50

    # Scripted profiles (section 5).
    extractor_rate: float = 0.6
    extractor_desired_cap: float = 1.0
    extractor_desired_tax: float = 0.0
    opportunist_rate_base: float = 0.1
    opportunist_rate_slope: float = 0.4
    opportunist_desired_cap: float = 0.6
    opportunist_desired_tax: float = 0.05
    altruist_rate: float = 0.15
    altruist_desired_cap: float = 0.3
    altruist_desired_tax: float = 0.15
    altruist_gift: float = 0.5
