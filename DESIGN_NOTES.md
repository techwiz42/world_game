# Design notes: where the spec was ambiguous, and what I chose

Each entry gives the spec section, what it says, what the engine does, and why. No rule in the spec was changed.
Where the spec and another part of the spec disagree, both are noted.

## Scope of pass 1 (pass 2 is at the end of this file)

Built: state, config, phases (sections 3 to 6, 8), rule change (5), vote purchase and decree (5), legitimacy and revolt
(6), collapse and outcomes (4, 11), scripted bots (5), event log with recorded draws (13), replay.

Not built, and deliberately so: war (7), hidden intent, records and the historian (9), enclaves (10), the API and any
front end. The `Action` schema carries `war`, `message` and `alliance` fields, all of which validation refuses, so a
later pass fills them in without changing the stage structure. The technology supplement (`docs/empire_technology_supplement.md`)
is saved but not implemented in pass 1; its tier would enter `Config` and the public view when built.

## 1. Economy: where extraction comes from

Spec section 4 says extraction is "capped at the economy's size" and that the economy recovers by
`economy += 0.1 × env × (500 − economy)`. It does not say whether extraction reduces the economy.

Chosen: extraction takes wealth out of the economy. Total take is subtracted from `economy`, floored at 0. Conservation
test: wealth plus economy is unchanged by extraction.

Why: without this, the economy would only ever recover and the cap would never bind. The commons would have no cost
except environment.

## 2. The social stock is in units of wealth

Spec: gifts and taxes "add to the social stock". The social stock is an index near 1.0, and money is not on the same scale.

Chosen: money given to the social stock (gifts, and half of tax) is held in a `social_reserve` ledger, and the index
rises by `amount / social_wealth_unit`, with `social_wealth_unit = 500`.

Why: it keeps money conserved (tax, gifts and revolt move wealth without creating or destroying it, and the reserve
counts as holding it). The unit of 500 matches the economy base; it is a decision and is in `Config`.

## 3. Legitimacy starts at 0.5

Spec: legitimacy "drifts toward 0.5"; nothing says where it starts.

Chosen: 0.5 (`legitimacy_start`).

## 4. Legitimacy drift rate

Spec: "drifts slowly toward 0.5 every round". No rate.

Chosen: 0.02 of the gap per round (`legitimacy_drift`).

Order within a round: drift, then the revolt check. A revolt that resets legitimacy to 0.4 happens after drift.

## 5. Tax bounds

Spec gives no upper bound for the tax rule. Chosen: 0 to 1 (`tax_min`, `tax_max`). The cap is bounded to 0 to 1 by
`cap_min` and `cap_max`, which the spec implies (it is a maximum extraction rate).

## 6. Floors and clamps

Environment and social stock are floored at 0; legitimacy is clamped to [0, 1]; wealth cannot go negative (tax takes a
fraction of wealth, gifts are at most the take, and revolt takes at most the richest player's wealth). Economy is floored at 0.

A player whose wealth is at most 1e-9 is out (section 2). "Overthrown" is not defined in the spec and is not implemented.

## 7. Gifts are a fraction of this round's take

Spec: "give part of their take". Chosen: `gift = gift_fraction × take`, and the take is credited before the gift is
removed, so the gift is never more than the take.

## 8. Tax applies to every active player

Spec: "tax × wealth is taken from each player". Chosen: every active player. Half of the total goes to the social
reserve; the other half is shared equally among active players.

## 9. The social cost uses active players for the fair share

Spec: `max(top_wealth_share − 1/N, 0)`. N is read as the number of active players, so a player out of the game does not
lower everyone's fair share. The top share is taken after tax in the round.

## 10. Order of phases in a round

The spec gives the order for most phases but not for the rule-change internals. Chosen:

1. Propose: players submit extraction rate, gift, and an optional proposal. All submissions are made before any effect.
2. Extraction, gifts, tax, environment and social costs, economy.
3. Rule change, if a window opens (see 11).
4. Legitimacy drift, revolt, elimination, collapse check, round end.

## 11. Who proposes: the proposer is chosen among players who want to propose

Known issue from the build notes: the old code chose proposers at random regardless of whether they wanted the change.

Chosen: each round draws `window = U < 0.25`. If the window opens and at least one player submitted a proposal this
round, a second draw picks one of those players. Players who did not submit a proposal cannot be picked. If no one
proposed, the window does nothing.

Each round draws the window value whether or not anyone proposed, so the RNG stream does not depend on the strategies.

## 12. Votes are cast before purchases, and both before the tally

Spec: "a voter says yes if the proposal is closer to their desired value". It does not say whether votes are public
before purchases.

Chosen: votes are cast in their own stage and become public before the purchase stage, so extractors can see which
workers said no and buy those votes. Purchases are then applied, buyer by buyer in player order, each checked against the
state as it stands. Then the tally runs.

A missing vote counts as no. Every active player's vote is recorded (missing is recorded as no).

## 13. The tally

Spec, section 5:
- Extractor proposal: "passes with a majority of all players, unless every worker votes no."
  - Majority: strictly more than half of active players vote yes.
  - Block: applies only if there is at least one active worker and every active worker votes no. With no workers the
    block does not apply.
- Worker proposal: "passes only if every worker votes yes." With no workers this is vacuously true; a worker proposal
  always has at least one worker (the proposer), so this does not arise.

A bought vote turns a worker's no into a yes, so one purchase is enough to lift the all-workers-no block. It can also be
enough for the majority, which is why the bot buys only as many as make the proposal pass.

## 14. Purchase price and payment

Spec: `0.05 × average wealth × (1 + 5 × pressure × number_of_workers)`.

Chosen:
- Average wealth is over active players. Number of workers is active workers.
- The price is fixed when votes are cast, so every purchase in the round is at the same price.
- The buyer pays the price to the worker whose vote is bought. The spec does not say where the money goes; transfer keeps
  wealth conserved. (A burn would also be consistent with the spec; it is a decision.)
- A purchase is paid even if the proposal then fails. This follows "purchased passage or attempted purchase", which
  says attempts cost legitimacy.

Public information: the price, which is published in the public view, reveals the average wealth. This is a visible
result of the rule, so I treated it as public. Players can still not see each other's wealth.

## 15. Legitimacy effects of a rule change

- Each bought vote: legitimacy −0.05 (applied at purchase time, so a failed attempt costs it too).
- Consensus: a change that passes with no purchases gains `0.05 × (1 − legitimacy)`.
- Decree: legitimacy −0.15.

A passed change with purchases gets no consensus gain.

## 16. Decree

Spec: "if an extractor's proposal fails and the extractor holds more than 30% of wealth, it can impose the change".

Chosen: the decree stage runs only if the proposal failed and the proposer is an extractor. The proposer may decree if
its wealth is more than 30% of total active wealth, and the change is imposed with the −0.15 legitimacy cost. Only the
proposer may decree; the decree is for that proposal only.

The spec does not say whether a decree can follow a purchase. It can: the purchase stage runs first, and if the tally
then fails, decree is still available. The purchases are not refunded.

Bots attempt decrees without knowing total wealth; the engine checks the 30% rule and rejects the attempt if it fails.

## 17. Revolt

Spec: "the richest player loses 30% of their wealth, split equally among all players". Chosen:
- Richest = highest wealth among active players; ties go to the lower index.
- The loss is split equally among all active players, including the richest, who gets back their own share.
- Legitimacy resets to 0.4.

## 18. Collapse ends the game in pass 1 (superseded in pass 2 by decision 36)

Spec section 2: "the game ends when the commons collapse". Spec section 4: collapse "enclaves form", and section 10 says
enclaves keep the game running.

Chosen: pass 1 ends the game on collapse, marked `collapsed`, with the outcome class. Enclaves (section 10) are a later
pass; the engine continues playing after collapse once they exist. Both statements in the spec are kept: this pass
implements the first, and the second is the extension point.

## 19. Round limit and end

Spec: 300 rounds. Rounds are numbered from 0; the game ends after the round that makes `round == 300` (300 rounds are
played). The game also ends when no active players remain. The outcome for that case is classified normally; the spec
does not cover it.

## 20. Outcome classes

Spec section 11, in order, with these readings:
- "Declining over the last 50 rounds": environment or economy at the end is lower than 50 rounds earlier. A game with
  50 or fewer completed rounds cannot be classed as declining.
- "Top wealth share": among active players.

## 21. Ranking

Spec section 2: "total extraction determines standing among players who survive". The ranking is survivors by total
extraction, highest first; ties go to the lower index. It is reported in the `game_ended` event, not as an outcome class.

## 22. What players can see (public view)

Public: round, rounds, commons (economy, environment, social), rules, legitimacy, each player's role and whether they are
active, each player's total extraction, the pending proposal and its votes, purchases and price, and the rule-change
records.

Private: each player's wealth, advantage, and profile. Profiles are the scripted strategies and are hidden from other
players. Intent does not exist in pass 1.

Two readings:
- Roles are public. The spec's purchase mechanic needs others to see who is a worker.
- Total extraction is public. The spec's ranking is a public standing, and the extraction amounts are public events.

## 23. Roles are assigned at setup, not derived from profiles

Spec: "Worker = any non-extractor player", and "human and agent players have no profile". A human cannot be an extractor
if the role follows the profile.

Chosen: each seat has a role and an optional profile. A scripted extractor has the extractor role; `ScriptedPolicy`
rejects any seat where the role and profile disagree.

## 24. Scripted bots

The spec gives the profile parameters. Choices within them:
- Proposals: a bot proposes its desired value for the first parameter (cap, then tax) that differs from the current rule.
- Votes: yes iff the proposal is strictly closer to the bot's desired value than the current rule is.
- Purchases: only the lowest-numbered extractor buys, so two extractors do not both pay for the same yes. It buys only a
  change it wants, and only as many votes as make it pass, and only if it can afford them. It uses the public view and
  its own wealth; it asks for no one else's wealth.
- Decrees: as in 16.
- Opportunist rate: `0.1 + 0.4 × environment × social`, clamped to [0, 1].

## 25. Every random draw is recorded; phases do not draw

Spec section 13: the seed and every draw are logged, and replay reproduces the game.

Chosen: the engine draws setup values (advantage and wealth for each seat) and the rule-change draws, through a
`RecordingSource` that logs the label, arguments and value. Phases are functions of state and inputs only. Replay uses
`ReplaySource`, which returns the logged values and checks that each request has the same label and arguments.

Replay also re-plays the logged submissions, so the bots are not needed to replay. The replay's event list must equal the
original's exactly, which is the test.

The log is the operator's record and includes wealth (through the draws and the revolt event). It is not the public
event log. A public view of it would filter private values; that is not built in pass 1.

## 26. Submissions are logged before validation

Every submission a stage receives is logged as returned by the policy. Rejections are logged separately with the reason. Replay
therefore re-validates and re-rejects identically.

## 27. Missing submissions

A player who submits nothing in a stage is treated as submitting an empty action (spec section 12). An empty proposal
stage is zero extraction and no gift. An empty vote is no.

## 28. The vote-purchase constraints in validation

- Only an extractor may buy, and only votes of active workers who voted no, each once.
- The buyer must have the wealth for all the votes in the purchase; otherwise the whole purchase is refused (no partial
  purchase).

## 29. Things the spec says but pass 1 does not do

- War, intent, records, enclaves, the historian, the API, the front end, and the technology tiers. See Scope.
- The tiers and the multipliers in the technology supplement.


# Pass 2: war, intent, records, enclaves

Built on pass 1. Pass 1's decisions still hold except where a pass-2 decision below says otherwise. The historian and the
API are still not built; the run report is a plain-text account from the log, not an historian.

## 30. Cohesion and will

Spec: a side's will is "social cohesion and legitimacy". Cohesion is per player, starting at `cohesion_start` (0.5).
Will is 0.5 x cohesion + 0.5 x the commons' legitimacy. Legitimacy is shared, so will differs between players only by
cohesion.

## 31. Who may attack and defend

Spec: aggressive wars are started by oligarchs and opportunists; defensive wars are fought by opportunists and altruists.
"Oligarch" is not a profile in section 5, so I mapped it to the extractor role (the wealthy players who extract).
Permissions are set at setup and are public:
- may attack: extractor role, or opportunist profile;
- may defend: any player who is not an extractor (so opportunists, altruists and human workers).
A human seat with the extractor role may attack; a human worker may defend only.

## 32. Means

Spec: means are "economy, reserves, armed retainers". I count retainers plus reserves: means = retainers +
wealth / `war_wealth_means_unit` (50). The economy is not a player's means; it is drained by every war (decision 33).
Without the reserve term, a player with no retainers is exhausted at once, and every war ends in its first round.

## 33. Wars drain the economy and the environment

Spec: wars "drain economy and environment". Each open war each round takes `war_economy_drain` (2.0) from the economy and
`war_environment_drain` (0.01) from the environment.

Tuned: the first values (2.0 and 0.01) collapsed every game in the first 50 to 130 rounds, and with the wars removed, most
games reach round 300. The spec gives no numbers for the drains, so the values are a decision. They are now 0.2 and
0.001. Across eight seeds the outcomes became mixed (about three in eight stable at round 300), and nothing else changed.

## 34. One round of fighting

For each open war, in order:
- Retainers: each side loses `war_fight_rate` (0.1) of the other side's retainers (a simple attrition, not an
  exchange on each side's strength alone).
- Upkeep: each side pays `war_upkeep` (0.5) of wealth per retainer. Paid money goes to spending, not to anyone. Upkeep
  is limited to the wealth held.
- Cohesion: each side loses `war_will_decay` (0.02). Spec: fighting drains "will".

The sides are updated in place in order, so if one player is in two wars the second sees the first's losses.

## 35. Holdings at setup

Spec section 10 names land, infrastructure and population but does not say how they arise. Setup draws each one from
U[0, 1] for each seat (labelled `setup.land.i`, `setup.population.i`, `setup.infrastructure.i`) and logs the draws. There
is no investment action in pass 2, so holdings do not change during play. Investment is an open item for a later pass.

## 36. Collapse no longer ends the game

Supersedes decision 18. Spec section 2 ends the game on collapse; section 10 says enclaves keep it running. Pass 2 builds
enclaves, so the game continues after collapse until the round limit or until no one remains (enclaves included).
After collapse: no extraction, no economy, no wars, no rule change, no revolt, no elimination by wealth. Records and
legitimacy still move.

## 37. Exhaustion and plunder

Spec: "a war ends when one side's means or will falls below its threshold". A side has fallen if its means are below
`war_min_means` (0.5) or its will is below `war_min_will` (0.2).
- Both fall in the same round: exhaustion; no winner.
- Only the aggressor falls: the defender wins.
- Only the defender falls: the aggressor wins and takes `war_plunder_rate` (0.3) of the defender's wealth. Plunder moves
  wealth; it is not created.
The spec says aggressive wars "may yield plunder" and gives no rule. This is the rule chosen.

## 38. Defence is automatic; a defensive war needs a recorded aggressor

Spec: "a defensive war requires a recorded aggressor". There is no defend action. When a player is attacked, and may
defend (decision 31), it gains `war_defender_cohesion_gain` (0.1) cohesion and may recruit. The war record is the recorded
aggressor. A defence without a declaration cannot start, so a defensive war never starts on its own.

## 39. Withdrawal

A side in an open war may withdraw. The other side wins, with no plunder (a withdrawal is not an exhaustion). The spec lists
withdrawal as a war action; there is no peace action, as the spec says.

## 40. Recruitment is a public signal

Spec: "mobilization spending, retainers recruited" are visible signals. Each player's cumulative recruitment (`recruited`)
is in the public view. Current retainers are not: a player does not see how many retainers another has, only how many it
recruited. Recruitment costs `war_mobilize_cost` (10) of wealth per retainer, and at most `war_max_mobilize` (5) a round.

## 41. Emergency decree during war

Spec section 7, OPEN: the rule for an aggressor decreeing during war. Chosen: an aggressor with an open war that decrees
pays `decree_legitimacy_cost x war_decree_factor` (0.5 x 0.15) instead of the full cost. The decree rule itself (a failed
extractor proposal, over 30% of wealth) is unchanged.

## 42. Collapse closes open wars

On collapse, open wars end with no winner and the reason "the commons collapsed". Nothing is plundered.

## 43. Records are written by events

Spec section 9: every event that is written down becomes a record. Written as records, with an author, a round, a
provenance and a status:
- a rule that passes or is decreed (author: the proposer; provenance `official` or `decree`);
- a war declaration (author: the aggressor; `declaration`) and a war's end (author: the winner, or none; `war`);
- the collapse (no author; `public`);
- an enclave founded or fallen (author: the player; `public`).
A record's status starts `open`. Only a forgery starts `contested`.

## 44. Monuments and forgery share a subject per player

Spec: a forgery is a record that looks authentic. A forgery of a player's name is on the subject `speech:<player>`, the
same subject as that player's monuments, so it contests them: each open or preserved record with the same subject becomes
`contested`. A monument is on the subject `speech:<author>`.

## 45. Survival is a score, not a per-round draw

Spec: records "have a survival chance". A chance drawn for every record every round would fill the log with draws, so
survival is a score in [0, 1] for a record, starting from its provenance (`record_survival_*`, 0.8 for official down to
0.3 for forged), decaying by `record_decay` (0.005) a round, and changed by actions: archiving adds `record_archive_gain`
(0.2) and destroying takes `record_destroy_loss` (0.3). Archived records decay at half the rate. The historian (a later
pass) can read the score as a chance of survival.

## 46. Lost and destroyed

A record at or below `record_lost_below` (0.05) is lost. A destroyed record that is still above that line has status
`destroyed`. Lost records stay in the store for the operator's log but are not in the public record store.

## 47. The engine knows forgery; the public does not

A forged record carries `forged = true` in the engine state, and its provenance is shown as `forged` only in the operator's
log and report. The public view shows its provenance as written and its status, but not that it is forged. The report
names forgeries because it is the operator's account; a player-facing report would have to omit them.

## 48. Enclave type follows holdings

Spec section 10, OPEN: the mapping from holdings to an enclave type. Chosen:
- yacht score = wealth + retainers x `retainer_value` (10);
- city score = land + infrastructure + population x `population_value` (150). With 20, the city's score was at most about
  22 against yacht scores in the hundreds, and no city ever won; 150 is a tuned value so that cities form for some players.
- goodwill = contributed x `goodwill_weight` (3), where contributed is money a player has given to the social stock through
  gifts and tax;
- type = yacht if its score is at least the city score, else city; reserve = the larger score + goodwill.

## 49. Viability and survivors who are not predators

An enclave is founded only if its reserve is at least `enclave_min` (20). Below that, the player falls at once. Goodwill
counts toward the reserve, so a player who gave to the social stock can found an enclave with no wealth (spec section 10: "survival
must not reward predation alone"). This is the rule chosen to meet that constraint.

## 50. Enclave upkeep, raids and scarcity

Each round after collapse, each enclave spends `yacht_upkeep` (3) or `city_upkeep` (2) of its reserve. Each round it may
be raided: each enclave draws U[0, 1) (labelled `enclave.raid.i`, logged), and with a draw under `raid_chance` (0.1) it
loses `raid_fraction` (0.3) of its reserve. An enclave whose reserve reaches zero falls; its player is out. Spec section 10:
"own scarcity, threats, and negotiation". Scarcity and threat are built; negotiation between enclaves is not.

## 51. The scripted bots' estimate of an opponent

Spec section 7: a war starts on an "estimate of the defender's means and will", which is imperfect. The bot estimates a
target's means as its public recruitment times (1 + e), with e uniform in [-0.5, 0.5] (`war_estimate_noise`). The bot draws
e from its own seeded stream, not the engine's, and the bot logs its action as usual, so replay does not need the stream.
The bot declares only if its own retainers are at least the estimate. Both kinds of error the spec allows can happen.

## 52. Intent is private and not in the log during play (answers spec OPEN: whether intent is ever revealed)

Spec sections 7 and 8: intent is private and "never appears in the public state or log during the game". Chosen:
- A bot's war appetite is in [0, 1], derived from the seed and the seat (`random.Random("<seed>:intent:<seat>")`). It is not
  drawn through the engine's source, so it is not a logged draw.
- It is held by the scripted policy only. It is not in the game state, the public view, or any event.
- A bot with appetite above `war_appetite` (0.6) seeks war.
- Spec section 13 says the seed is logged. So after the game, anyone with the log can recompute appetites with
  `python3 -m world_game intents <log>`. This answers the spec's OPEN item: intent is revealed in the log only after the game,
  and only by recomputation, never as an event. The command refuses before the game has ended.

## 53. Cooldown after a war

Without a cooldown, the same aggressor declared war every round against the same target (seed 7 in the first pass-2
run: war ids reached 65 by round 16, about 30 declarations). Chosen: an aggressor may not declare again until `war_cooldown` (10) rounds after its last war
ended. Spec section 7 does not give a rule; this is a decision. The bots see their own last war ended (public) and do not
attempt a declaration inside the cooldown.

## Pass 2: what is not built

- The historian, the API, and the human client (pass 3).
- Messages and alliances: the `message` and `alliance` fields are refused. Spec section 12 lists them, but the pass-2 list
  (section 14) does not include them.
- Investment in infrastructure, schools and research (no action changes holdings).
- Negotiation between enclaves, and enclave threats beyond raids.
- Records are not used by any decision yet; the historian will be the first reader.
- The rule for an emergency decree while at war is decision 41; other OPEN items in spec section 15 are unchanged.
