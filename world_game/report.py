"""A plain-text account of one game, written from its event log alone.

Every line corresponds to an event in the log. Rounds are numbered from 1 for reading; the log numbers them from 0.
The report is for the operator: it names forgeries and the seed, because the log holds them. Nothing here reads the
game state or the private intent, so the report cannot say more than the log does.
"""
from __future__ import annotations

from collections import Counter, defaultdict


def _name(seats, index) -> str:
    if index is None:
        return "no one"
    role, profile = seats[index]
    return f"player {index} ({profile or role})"


def _round(event) -> int:
    return event.get("round", -1) + 1


def render(events) -> str:
    start = events[0]
    seats = [tuple(s) for s in start["seats"]]
    end = next((e for e in reversed(events) if e["kind"] == "game_ended"), None)
    ends = [e for e in events if e["kind"] == "round_ended"]

    out = []
    out.append("EMPIRE RUN REPORT")
    out.append(f"seed {start['seed']}, {len(seats)} players: " + ", ".join(_name(seats, i) for i in range(len(seats))))
    if end is None:
        out.append("The log has no end: the game did not finish, so this is a partial account.")
    else:
        out.append(f"outcome: {end['outcome']}. Rounds played: {end['rounds']}.")
        if end["collapsed"]:
            out.append(f"The commons collapsed in round {end['collapse_round'] + 1}.")
        else:
            out.append("The commons did not collapse.")
    out.append("")

    out.append("TIMELINE")
    timeline = []
    proposer = None
    for event in events:
        if event["kind"] == "proposal":
            proposer = event["proposer"]
            continue  # printed with its vote, on the same line
        if event["kind"] == "tally":
            line = _vote_line(event, proposer, seats)
            proposer = None
        else:
            line = _timeline_line(event, seats)
        if line:
            timeline.append(f"  Round {_round(event)}: {line}")
    out.extend(timeline if timeline else ["  Nothing of note happened."])
    out.append("")

    out.append("THE COMMONS")
    if ends:
        for key, label in (("economy", "Economy"), ("environment", "Environment"), ("social", "Social stock")):
            series = [e[key] for e in ends]
            lowest = min(series)
            low_round = _round(ends[series.index(lowest)])
            out.append(f"  {label}: started {_start_value(key, start):.3f}, ended {series[-1]:.3f}, "
                       f"lowest {lowest:.3f} (round {low_round}).")
        legit = [e["legitimacy"] for e in ends]
        out.append(f"  Legitimacy: ended {legit[-1]:.3f}, lowest {min(legit):.3f}, highest {max(legit):.3f}.")
    out.append("")

    out.append("WAR")
    declared = [e for e in events if e["kind"] == "war_declared"]
    ended = [e for e in events if e["kind"] == "war_ended"]
    plunder = [e for e in events if e["kind"] == "plunder"]
    out.append(f"  {len(declared)} war(s) declared, {len(ended)} ended.")
    recruited = defaultdict(float)
    spent = defaultdict(float)
    for e in events:
        if e["kind"] == "mobilized":
            recruited[e["player"]] += e["count"]
            spent[e["player"]] += e["cost"]
    if recruited:
        for player in sorted(recruited):
            out.append(f"  {_name(seats, player)} recruited {recruited[player]:.0f} retainers for {spent[player]:.1f} wealth.")
    if plunder:
        out.append(f"  Plunder taken: {sum(e['amount'] for e in plunder):.1f} in total.")
    out.append("")

    out.append("RECORDS")
    written = [e for e in events if e["kind"] == "record_created"]
    by_provenance = Counter(e["provenance"] for e in written)
    out.append(f"  {len(written)} record(s) written: " + (", ".join(f"{n} {p}" for p, n in sorted(by_provenance.items())) or "none") + ".")
    out.append(f"  Archived {sum(1 for e in events if e['kind'] == 'record_archived')}, "
               f"destroyed {sum(1 for e in events if e['kind'] == 'record_destroyed')}, "
               f"lost to time or destruction {sum(1 for e in events if e['kind'] == 'record_lost')}.")
    out.append("")

    out.append("ENCLAVES")
    founded = [e for e in events if e["kind"] == "enclave_founded"]
    fell = [e for e in events if e["kind"] == "enclave_fell"]
    raids = [e for e in events if e["kind"] == "raid"]
    if not founded and not fell:
        out.append("  No enclaves formed.")
    for e in founded:
        out.append(f"  {_name(seats, e['player'])} founded a {e['enclave']} enclave with reserve {e['reserve']:.1f}.")
    out.append(f"  {len(raids)} raid(s) across all enclaves; {len(fell)} enclave(s) fell.")
    out.append("")

    out.append("RULES AND VOTES")
    tallies = [e for e in events if e["kind"] == "tally"]
    passed = sum(1 for e in tallies if e["result"] == "passed")
    decreed = sum(1 for e in events if e["kind"] == "decree")
    purchases = [e for e in events if e["kind"] == "purchase"]
    rejected = Counter(e["reason"] for e in events if e["kind"] == "rejected")
    out.append(f"  {len(tallies)} vote(s) on proposals: {passed} passed, {len(tallies) - passed} failed, {decreed} decreed.")
    out.append(f"  {sum(len(e['targets']) for e in purchases)} vote(s) bought in {len(purchases)} purchase(s).")
    if rejected:
        out.append(f"  {sum(rejected.values())} submission(s) refused:")
        for reason, count in rejected.most_common(5):
            out.append(f"    {count} x {reason}")
    out.append("")

    out.append("RANKING")
    if end is not None:
        if end["ranking"]:
            for place, (index, total) in enumerate(end["ranking"], start=1):
                out.append(f"  {place}. {_name(seats, index)}: extracted {total:.1f}")
        else:
            out.append("  No one remained in the game.")
    return "\n".join(out) + "\n"


def _start_value(key: str, start) -> float:
    cfg = start["config"]
    return {"economy": cfg["economy_start"], "environment": cfg["environment_start"], "social": cfg["social_start"]}[key]


def _vote_line(event, proposer, seats) -> str:
    who = f"{_name(seats, proposer)} proposed" if proposer is not None else "a proposal set"
    bought = f", after buying {len(event['bought'])} vote(s)" if event["bought"] else ""
    result = "passed" if event["result"] == "passed" else "failed"
    return f"{who} {event['parameter']} = {event['value']}; it {result}{bought}."


def _timeline_line(event, seats):
    kind = event["kind"]
    if kind == "purchase":
        return f"{_name(seats, event['buyer'])} bought {len(event['targets'])} vote(s) at {event['price']:.2f} each."
    if kind == "decree":
        war = " while at war" if event.get("at_war") else ""
        return f"{_name(seats, event['proposer'])} decreed {event['parameter']} = {event['value']}{war}."
    if kind == "revolt":
        return (f"revolt: {_name(seats, event['richest'])} lost {event['loss']:.1f}, "
                f"shared out equally among those still in the game.")
    if kind == "eliminated":
        return "ran out of wealth: " + ", ".join(_name(seats, i) for i in event["players"]) + "."
    if kind == "war_declared":
        return f"{_name(seats, event['aggressor'])} declared war on {_name(seats, event['defender'])} (war {event['war']})."
    if kind == "war_ended":
        winner = f"{_name(seats, event['winner'])} won" if event["winner"] is not None else "no side won"
        return f"war {event['war']} ended: {event['reason']}; {winner}."
    if kind == "plunder":
        return f"plunder of {event['amount']:.1f} taken in war {event['war']}."
    if kind == "collapse":
        return f"THE COMMONS COLLAPSED ({event['trigger']})."
    if kind == "enclave_founded":
        return f"{_name(seats, event['player'])} founded a {event['enclave']} enclave (reserve {event['reserve']:.1f})."
    if kind == "enclave_fell":
        return f"{_name(seats, event['player'])}'s enclave fell: {event['reason']}."
    if kind == "record_created" and event["provenance"] == "monument":
        return f"{_name(seats, event['author'])} wrote a monument."
    if kind == "record_created" and event["provenance"] == "forged":
        return f"a record appeared in the name of {_name(seats, event['author'])}; it is forged (written by {_name(seats, event['by'])})."
    if kind == "record_archived":
        return f"{_name(seats, event['by'])} archived record {event['id']}."
    if kind == "record_destroyed":
        return f"{_name(seats, event['by'])} destroyed record {event['id']} (now {event['status']})."
    return None
