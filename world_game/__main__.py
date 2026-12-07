"""Command line: run a game, show its log, or check that a log replays.

  python3 -m world_game run --seed 7 [--rounds 300] [--out game.jsonl]
  python3 -m world_game show game.jsonl
  python3 -m world_game replay game.jsonl
  python3 -m world_game report game.jsonl
  python3 -m world_game intents game.jsonl      (only after the game has ended)
"""
from __future__ import annotations

import argparse
import json
import sys

from .config import Config
from .draws import ReplayError
from .engine import replay, run_game
from .log import EventLog
from .bots import reveal_intents
from .outcome import ranking
from .report import render


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m world_game")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="run a game with the scripted bots")
    run.add_argument("--seed", type=int, default=1)
    run.add_argument("--rounds", type=int, default=None)
    run.add_argument("--out", help="write the log here as JSON lines")

    show = commands.add_parser("show", help="print a log, one event per line")
    show.add_argument("log")

    check = commands.add_parser("replay", help="replay a log and confirm it reproduces exactly")
    check.add_argument("log")

    report = commands.add_parser("report", help="print a plain-text account of a game from its log")
    report.add_argument("log")

    intents = commands.add_parser("intents", help="reveal the scripted bots' private war appetites (after the game only)")
    intents.add_argument("log")

    args = parser.parse_args(argv)
    if args.command == "run":
        cfg = Config(rounds=args.rounds) if args.rounds else Config()
        result = run_game(args.seed, cfg)
        if args.out:
            result.log.save(args.out)
        state = result.state
        print(f"outcome: {state.outcome}  rounds: {state.round}  collapsed: {state.collapsed}")
        print(f"commons: economy {state.commons.economy:.1f}, environment {state.commons.environment:.3f}, social {state.commons.social:.3f}")
        print(f"legitimacy: {state.legitimacy:.3f}  rules: cap {state.rules.cap}, tax {state.rules.tax}")
        print(f"ranking (survivors by extraction): {json.dumps(ranking(state))}")
        print(f"events: {len(result.log.events)}")
        return 0
    if args.command == "show":
        for event in EventLog.load(args.log):
            print(json.dumps(event, sort_keys=True))
        return 0
    if args.command == "report":
        print(render(EventLog.load(args.log)), end="")
        return 0
    if args.command == "intents":
        events = EventLog.load(args.log)
        if not any(e["kind"] == "game_ended" for e in events):
            print("the game has not ended; intents are revealed only after it does", file=sys.stderr)
            return 1
        start = events[0]
        seats = [tuple(seat) for seat in start["seats"]]
        for index, appetite in sorted(reveal_intents(start["seed"], seats).items()):
            print(f"player {index}: war appetite {appetite:.3f}")
        return 0
    try:
        result = replay(EventLog.load(args.log))
    except ReplayError as error:
        print(f"replay failed: {error}", file=sys.stderr)
        return 1
    print(f"replay matches: {len(result.log.events)} events, outcome {result.state.outcome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
