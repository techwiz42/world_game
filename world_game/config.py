"""Every numeric constant of the Empire engine, in one frozen dataclass.

Defaults are the values stated in the spec. Where the spec gives no number, the default is a decision recorded in
DESIGN_NOTES.md (pass 1 decisions 1 to 29, pass 2 decisions 30 to 52). Nothing else in the package holds a tuning constant.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # Length of the game (section 2).
    rounds: int = 300

    # Setup (section 3). Holdings land, population and infrastructure are drawn in [0, 1] (pass 2, decision 35).
    advantage_low: float = 0.7
    advantage_high: float = 1.3
    wealth_low: float = 0.0
    wealth_high: float = 5.0
    economy_start: float = 500.0
    environment_start: float = 1.0
    social_start: float = 1.0
    legitimacy_start: float = 0.5  # decision 3
    cohesion_start: float = 0.5  # decision 30: social cohesion of each player, 0 to 1

    # Rules (section 5).
    start_cap: float = 1.0
    start_tax: float = 0.0
    cap_min: float = 0.0
    cap_max: float = 1.0
    tax_min: float = 0.0
    tax_max: float = 1.0  # decision 5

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
    social_wealth_unit: float = 500.0  # decision 2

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
    legitimacy_drift: float = 0.02  # decision 4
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

    # War (section 7; decisions 31 to 42).
    war_mobilize_cost: float = 10.0  # wealth per retainer recruited
    war_max_mobilize: float = 5.0  # retainers a player may recruit in one round
    war_min_retainers: float = 1.0  # retainers needed to declare war
    war_wealth_means_unit: float = 50.0  # means = retainers + wealth / this (decision 32: reserves count as means)
    war_cooldown: int = 10  # rounds an aggressor must wait after a war before declaring another (decision 53)
    war_upkeep: float = 0.5  # wealth per retainer per round of war
    war_fight_rate: float = 0.1  # share of the opponent's retainers lost per round
    war_min_means: float = 0.5  # a side with fewer retainers than this is spent
    war_min_will: float = 0.2  # a side with less will than this gives up
    war_will_decay: float = 0.02  # cohesion lost per round of war, both sides
    war_aggressor_cohesion_cost: float = 0.1  # paid when declaring
    war_defender_cohesion_gain: float = 0.1  # gained when attacked, if the defender can defend
    war_plunder_rate: float = 0.3  # share of the defender's wealth the aggressor takes on winning
    war_economy_drain: float = 0.2  # economy lost per open war per round (decision 33, tuned, see notes)
    war_environment_drain: float = 0.001  # environment lost per open war per round (decision 33, tuned)
    war_decree_factor: float = 0.5  # an aggressor at war decrees at this multiple of the usual legitimacy cost

    # Records (section 9; decisions 43 to 47). Survival is a score, not a per-round random draw.
    record_survival_official: float = 0.8
    record_survival_decree: float = 0.6
    record_survival_declaration: float = 0.7
    record_survival_war: float = 0.7
    record_survival_public: float = 0.6
    record_survival_monument: float = 0.5
    record_survival_forged: float = 0.3
    record_decay: float = 0.005  # survival lost per round
    record_archived_decay_factor: float = 0.5  # archived records decay at this fraction of the rate
    record_archive_gain: float = 0.2
    record_destroy_loss: float = 0.3
    record_lost_below: float = 0.05  # at or below this a record is lost
    record_archive_cost: float = 1.0  # wealth to archive a record
    record_destroy_cost: float = 1.0  # wealth to destroy a record
    record_forge_cost: float = 2.0  # wealth to forge a record in another player's name

    # Enclaves (section 10; decisions 48 to 50).
    retainer_value: float = 10.0  # holdings value of one retainer (yacht side)
    population_value: float = 150.0  # holdings value of one unit of population (city side; decision 48, tuned)
    goodwill_weight: float = 3.0  # holdings value of each unit of wealth given to the social stock
    enclave_min: float = 20.0  # an enclave with less than this at founding does not survive
    yacht_upkeep: float = 3.0  # reserve spent per round by a yacht enclave
    city_upkeep: float = 2.0  # reserve spent per round by a city enclave
    raid_chance: float = 0.1  # chance per round that an enclave is raided
    raid_fraction: float = 0.3  # share of the reserve lost in a raid

    # Scripted bots' war behaviour (decisions 51 and 52).
    war_appetite: float = 0.6  # an intent above this makes a bot seek war
    war_estimate_noise: float = 0.5  # how far a bot's estimate of an opponent's means can be wrong
