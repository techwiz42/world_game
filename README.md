# world_game: Empire engine, passes 1 and 2

The core engine for Empire, a multiplayer civilization game. Pass 1: state, economy, rule change (voting, vote
purchase, decree), legitimacy and revolt, collapse, outcome classes, scripted bots, an append-only event log with recorded
draws, and replay. Pass 2: war, hidden intent, the record store, and enclaves after collapse. A plain-text run report
reads a game's log.

The spec is `docs/empire_spec.md`. The supplements are `docs/empire_technology_supplement.md` and
`docs/empire_institutions.md`; neither is built yet. The build order is in `docs/BUILD_PLAN.md`. Every place the spec was ambiguous, and every number that is a decision rather than a spec value, is in
`DESIGN_NOTES.md`. Pass 1 decisions are 1 to 29; pass 2 decisions are 30 to 53.

## Setup

Python 3.11 or later.

```
cd ~/world_game
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[test]"
```

## Run a game

Five scripted bots play a game to its end:

```
python3 -m empire run --seed 7
```

The summary prints the outcome, the commons, legitimacy, rules and the ranking. Add `--rounds 50` for a shorter game, and
`--out game7.jsonl` to save the full event log. Log files are ignored by git.

## Read a game

A plain-text account, written only from the log:

```
python3 -m empire report game7.jsonl
```

It has a timeline (proposals and their votes, purchases, decrees, wars, the collapse, enclaves, records), then sections for
the commons, war, records, enclaves, rules and votes, and the ranking. Rounds are numbered from 1 in the report.

Print the raw log, one event per line:

```
python3 -m empire show game7.jsonl
```

Check that a log replays to exactly the same events:

```
python3 -m empire replay game7.jsonl
```

Reveal the scripted bots' private war appetites. This works only after the game has ended, because the appetites are
recomputed from the seed (decision 52):

```
python3 -m empire intents game7.jsonl
```

## Run the tests

```
pytest
```

Groups:
- `test_voting.py`, `test_phases.py`, `test_outcomes.py`, `test_validation.py`, `test_engine.py`, `test_bots.py`,
  `test_replay.py`, `test_full_game.py`: pass 1.
- `test_war.py`: permissions, mobilization, declaration, the cooldown, cohesion, means, fighting, exhaustion, plunder,
  withdrawal, and that a war is not checked after collapse.
- `test_records.py`: writing, archiving, destroying, decay, loss, forgery and contest.
- `test_enclaves.py`: founding from holdings, goodwill, viability, upkeep, raids and falling.
- `test_pass2.py`: intent never in the log, intent recomputable after the game, collapse continuing into enclaves, no war
  after collapse, pass-2 games replaying exactly, the report, and JSON lines.

## Code layout

- `empire/config.py`: every constant, one frozen dataclass.
- `empire/state.py`: immutable state: players and their holdings, rules, commons, legitimacy, pending proposal, wars,
  records, and the vote record.
- `empire/actions.py`: the action bundle. Stages: propose, vote, purchase, decree. War and record actions are submitted in
  the propose stage and run later in the round.
- `empire/validation.py`: shape checks at submission, and state checks (for war and records) at execution.
- `empire/phases.py`: economy phases, revolt, elimination, collapse triggers.
- `empire/voting.py`: the tally, purchase, consensus, decree.
- `empire/war.py`: mobilization, declaration, withdrawal, fighting, exhaustion and plunder.
- `empire/records.py`: writing, archiving, destroying, forging, monuments, decay.
- `empire/enclaves.py`: founding after collapse, upkeep, raids, falling.
- `empire/bots.py`: the scripted profiles, with private appetites for war.
- `empire/outcome.py`: outcome classes and the ranking.
- `empire/draws.py`: recording and replaying random draws.
- `empire/log.py`: the append-only event log.
- `empire/engine.py`: the round driver, the public view, `run_game`, `replay`.
- `empire/report.py`: the plain-text run report.

## Status

Pass 1 and pass 2 are built, and the 110 tests pass (`pytest`). Every game the bots played in testing (seeds 1 to 11 among them)
replays exactly from its log. The war, record and enclave numbers are decisions (see `DESIGN_NOTES.md`, decisions 30 to 53), and the defaults
that matter most were tuned after the first runs: the war drains and the city's population weight.

Not built: the historian (pass 3), the API and human client (pass 3), messages and alliances, investment in holdings,
negotiation between enclaves, the technology tiers, and record institutions. The order of work is in `docs/BUILD_PLAN.md`.
