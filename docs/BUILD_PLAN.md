# Empire: build plan

Status of each pass, in build order. The spec's build order (empire_spec.md, section 14) is the
baseline; the supplements add to it. Items marked *proposed* are placed here by the design notes,
not decided in the spec.

## Done

**Pass 1: core engine.** Economy, environment, social stock, legitimacy, rule change (voting, vote
purchase, decree), revolt, collapse, outcome classes, scripted bots, event log with recorded draws,
replay. Decisions 1 to 29 in DESIGN_NOTES.md. Tests: 72 at completion.

**Pass 2: war, hidden intent, record store, enclaves.** War with mobilization, declaration, cooldown,
fighting, exhaustion and plunder. Records with archive, destroy, monument, forgery and decay.
Enclaves after collapse. Intent private to the bots and recomputable from the seed after the game.
A plain-text run report from the log. Decisions 30 to 53. Tests: 110 at completion.

## Next

**Technology tiers** (docs/empire_technology_supplement.md). Tier in config and the public view;
multipliers for extraction, war means and environmental cost; knowledge thresholds for advance and
regress; the tier recorded in the event log. Not started. Depends on the institutions below for
knowledge to move, so it can be built as a first step with knowledge held by the commons and the
records, then extended.

**Record institutions and autonomy** (docs/empire_institutions.md). *Proposed placement: after pass 2
and tiers, before the historian.* Institutions as entities (archive, school, academy); governance
modes; autonomy and capture; purges and loyalty tests; their effect on survival and knowledge; staff.
This is the largest open design area. Its OPEN items (section 10 of that document) need decisions
before engine work starts: the governance channel, purge duration, staff price, and whether autonomy is
public.

## Later

**Pass 3: historian, API, round deadlines, human client, language-model agents.** The historian reads the
record store, weighs sources by provenance and institution autonomy, and cites record ids. It is the
first reader of the records pass 2 writes. The API and human client take the same action bundle as the
scripted bots, through the same validation. Round deadlines count missing submissions as empty actions.
Every language-model call is logged with prompt and response (spec section 13).

## Open decisions that cut across the plan

- Spec section 15 OPEN items: war parameters beyond those chosen in pass 2, the emergency-powers rule (decided
  in pass 2, decision 41), the holdings-to-enclave mapping (decided, decision 48), the historian's prompt and
  identity, and whether intent is revealed in the log (decided, decision 52: only by recomputation after the
  game).
- Whether collapse thresholds scale with tier (technology supplement, section 8).
- The investment action that changes holdings, which pass 2 leaves out (decision 35) and the institutions and
  tiers both need.
