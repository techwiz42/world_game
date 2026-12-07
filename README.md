# world_game: Empire engine, pass 1

The core engine for Empire: a multiplayer civilization game. This pass covers state, config, the round phases,
rule change (voting, vote purchase, decree), legitimacy and revolt, collapse and outcome classes, scripted bots,
an append-only event log with recorded draws, and replay.

The spec is `empire_spec.md` (not yet saved in this folder) and the technology supplement is
`docs/empire_technology_supplement.md`. Where the spec was ambiguous, `DESIGN_NOTES.md` records the choice.

## Setup

Python 3.11 or later.

```
cd ~/world_game
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[test]"
```

## Run the tests

```
pytest
```

The tests are in `tests/`. Groups:

- `test_voting.py`: each voting rule in isolation: the tally, worker unanimity, vote purchase and its effects on
  legitimacy and wealth, the consensus gain, and decree.
- `test_phases.py`: extraction, gifts, tax, costs and recovery, revolt, elimination, and each collapse trigger.
- `test_outcomes.py`: each outcome class from a hand-built final state, and the ranking.
- `test_validation.py`: each refusal reason; a rejected action never changes state.
- `test_engine.py`: a rejected action leaves the game as if it had not been made; the public view hides wealth.
- `test_bots.py`: the scripted profiles use only public information and their own wealth.
- `test_replay.py`: a logged game reconstructs exactly from its log; changed draws or submissions are refused.
- `test_full_game.py`: five scripted bots play to an outcome (three seeds, full 300 rounds).

## Run a game and print its log

Run a game with the five scripted bots, and print the summary:

```
python -m empire run --seed 7
```

Write the full log (every draw, submission, rejection and phase event) to a file:

```
python -m empire run --seed 7 --out game7.jsonl
```

Print the log, one event per line:

```
python -m empire show game7.jsonl
```

Check that a log replays to the same events:

```
python -m empire replay game7.jsonl
```

Shorter games are useful for looking at a log: `python -m empire run --seed 7 --rounds 20 --out short.jsonl`.

## Code layout

- `empire/config.py`: every constant, one frozen dataclass. Defaults are the spec's values; other defaults are decisions
  listed in `DESIGN_NOTES.md`.
- `empire/state.py`: immutable state: players, rules, commons, legitimacy, pending proposal, records.
- `empire/actions.py`: the action bundle and its four stages (propose, vote, purchase, decree).
- `empire/validation.py`: checks an action against its schema and stage; never changes state.
- `empire/phases.py`: economy phases and revolt. Pure functions.
- `empire/voting.py`: the tally, purchase, consensus, decree, rule records. Pure functions.
- `empire/outcome.py`: outcome classes and the ranking.
- `empire/bots.py`: the three scripted profiles.
- `empire/draws.py`: recording and replaying random draws.
- `empire/log.py`: the append-only event log.
- `empire/engine.py`: the round driver, the public view, `run_game` and `replay`.

## Extension points (not built in pass 1)

- War: a new stage after the economy phases; the `war` action field is refused until then.
- Intent, records, enclaves: the `message` and `alliance` fields are refused until then; enclaves replace the end of game
  at collapse (see DESIGN_NOTES 18).
- Technology tiers: `Config` and the public view are where the tier enters.

## Status

All 72 tests pass (`python3 -m pytest -q`). Two replay tests failed on the first run because the replay did not write
its own draws to its log; fixed in `empire/draws.py`. The tests do not cover the full 300-round outcome distribution,
and no game has been reviewed by hand beyond the tests.
