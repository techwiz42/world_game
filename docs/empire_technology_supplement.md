# Empire: technology level (supplement to empire_spec.md)

Status: design draft. All numbers are untuned defaults held in config.
OPEN items are marked.

## 1. Why technology matters here
Technology sets what a civilization can extract, how much damage that extraction does,
how large its armed retainers and wars can be, what enclaves are possible after collapse,
and how much of its knowledge survives. It is a setup parameter and also an outcome of play.

## 2. Setup parameter
- `start_tier`: chosen per game, from 0 (hunter-gatherer bands) to 6 (galactic civilization,
  roughly ten thousand years beyond the present).
- All players start at the same tier. Advantages in spec section 3 still vary within it.
- The starting tier is part of the config and appears in the public state.

## 3. How each quantity scales with tier
Tier is an index from 0 to 6. Quantities scale in one of three ways:

**Exponent (capabilities).** Extraction and war means compound from tier to tier:
- `extraction(tier) = 1.0 × K_EXTRACT ^ (tier − 2)`, with `K_EXTRACT = 1.9`
- `war_means(tier) = 1.0 × K_WAR ^ (tier − 2)`, with `K_WAR = 1.9`

Tier 2 is the reference point, so both equal 1.0 there. Resulting values:

| Tier | Extraction and war means |
|---|---|
| 0 | 0.28 |
| 1 | 0.53 |
| 2 | 1.00 |
| 3 | 1.90 |
| 4 | 3.61 |
| 5 | 6.86 |
| 6 | 13.03 |

Each base is a separate config value, so extraction and war can be tuned independently.

**Lookup table (environmental cost).** This is not monotonic, so it is a table, not an exponent.
Tiers 5 and 6 can be cleaner than tiers 3 and 4 because they extract off-world.

| Tier | Environmental cost multiplier | Note |
|---|---|---|
| 0 | 0.2 | |
| 1 | 0.4 | |
| 2 | 0.7 | |
| 3 | 1.5 | Industrial peak |
| 4 | 2.5 | Global reach, highest terrestrial cost |
| 5 | 1.5 | Off-world extraction begins |
| 6 | 0.8 | Off-world extraction dominant |

This is the one place we expect to hand-tune. Investment choices can also move an entry,
so a civilization that pays for cleaner extraction effectively moves to a better row.
OPEN: exact rules for investment-driven shifts.

**Threshold table (knowledge).** Tier advances follow knowledge, which doesn't climb in
equal steps:

| From tier | Knowledge needed to advance |
|---|---|
| 0 → 1 | 10 |
| 1 → 2 | 25 |
| 2 → 3 | 60 |
| 3 → 4 | 120 |
| 4 → 5 | 250 |
| 5 → 6 | 500 |

## 4. Knowledge as the variable that moves the tier
- **Knowledge** accumulates from investment: schools, research, apprenticeships, expeditions,
  and the records that carry them forward.
- **Advance:** knowledge crosses the next threshold, and the tier rises by one. Multipliers
  change from the next round. The event log records the change and its cause.
- **Regress:** knowledge falls below the current tier's threshold, usually through record
  loss, war, or collapse. The tier falls by one, and the event log records the cause.
- **Knowledge lives in records.** Destroying archives can push a civilization back a tier,
  the dark-age pattern. This mechanism should be explicit.
- **Collapse does not reset the tier.** Enclaves inherit the tier of the commons at collapse,
  then advance or regress on their own.

Defaults: tiers move one step at a time, so no skipping. OPEN: whether skipping is ever
allowed (for example, through discovery events).

## 5. Ending tier
The final tier is an outcome as well as a setting. It sets:
- The enclave types available to survivors (spec section 10).
- The era and sources the historian writes from (spec section 9). A tier-1 historian writes
  differently from a tier-5 one.
- The surviving record. A tier-1 civilization's records are mostly stone and oral tradition,
  which decay faster and say less.

## 6. What the tier changes in the engine
- Config and public state carry the current tier. Multipliers are looked up from the tables
  above, and the exponents are evaluated for the current tier.
- Available actions depend on tier. A tier-0 player cannot buy votes through a bank.
  OPEN: full action list per tier.
- The historian's prompt receives the final tier and the surviving records.
- Replay logs record each tier change, so a replayed game shows the same tier history.

## 7. Implications for the rest of the spec
- Starting at tier 0 makes the early game almost pure extraction and cooperation. Legitimacy
  and revolt matter less until tier 2 or higher. The rules apply at every tier but bite differently.
- Starting at tier 6 makes collapse of the commons less plausible, since extraction can move
  off-world. OPEN: whether collapse thresholds should scale with tier.
- At high tiers, new kinds of rules (for example, over off-world resources) should be added
  through config, not code.

## 8. Open items
- Investment-driven shifts in the environmental table.
- Whether tiers can ever skip a step.
- Full action list per tier.
- Whether collapse thresholds scale with tier.
- Tier-specific enclave mapping (spec section 10).
- Historian voice and sources by tier.
