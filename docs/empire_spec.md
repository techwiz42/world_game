Empire: design specification (working draft)
Status: design decisions settled through conversation. Numeric values are untuned defaults, held in one config object. Items marked OPEN are not yet decided.
1. Concept
A multiplayer civilization game. Players extract from a shared commons, change the rules, go to war, and build or lose a society. The game's purpose is not stated. Players infer it from the rules, the signals, and the record.
2. Win and loss
The game ends when the commons collapse or after a fixed number of rounds (300).
Ranking: total extraction determines standing among players who survive.
Individual elimination: a player whose wealth reaches zero, or who is overthrown, is out.
Collective collapse: if environment, social stock, or economy crosses its threshold, the commons collapse. Survivors are not all eliminated. They enter enclaves (section 10).
Collapse thresholds are hidden from all players.
3. Players and setup
N players (5 by default). Each has a random extraction advantage in [0.7, 1.3] and low random starting wealth in [0, 5].
Shared economy starts at 500. Environment and social stock start at 1.0.
Players have profiles: extractor, opportunist, altruist. These are the scripted bots' strategies. Human and agent players have no profile; they choose their own actions.
Worker = any non-extractor player.
4. Round structure
Each round is one generation. Phases run in order:

Extraction. Each player extracts min(rate, cap) × economy × 0.02 × advantage, with total extraction capped at the economy's size.
Gifts. Players may give part of their take to the social stock.
Wealth tax. tax × wealth is taken from each player. Half goes to the social stock, half is split equally.
Costs and recovery.
Environment: env -= 1.0 × total_extracted / 500; recovery env += 0.02 × (1 − env).
Social: social -= 0.05 × max(top_wealth_share − 1/N, 0); gifts and taxes add to social; recovery social += 0.01 × (1 − social).
Economy: economy += 0.1 × env × (500 − economy).
War. See section 7.
Rule change. With probability 0.25 per round, a player proposes a change. See section 5.
Legitimacy. Drifts slowly toward 0.5. Rule origin moves it; see section 6.
Revolt. If legitimacy falls below 0.2, the richest player loses 30% of their wealth, split equally among all players. Legitimacy resets to 0.4.
Collapse check. Environment < 0.25, social < 0.25, or economy < 50 triggers collapse. On collapse, enclaves form (section 10).
5. Profiles and rule changes
Profiles (scripted bots):

extractor: rate 0.6; desired cap 1.0; desired tax 0.0; gives nothing.
opportunist: rate adapts to commons health, 0.1 + 0.4 × env × social; desired cap 0.6; desired tax 0.05; gives nothing. It pulls back as the commons decline.
altruist: rate 0.15; desired cap 0.3; desired tax 0.15; gives 50% of take to the social stock.

Rules. Two numbers: cap (maximum extraction rate, start 1.0) and tax (wealth tax, start 0.0). A proposal sets one parameter to a proposed value.

Voting. A voter says yes if the proposal is closer to their desired value than the current value is.

Extractor proposal: passes with a majority of all players, unless every worker votes no. Workers' unanimous opposition blocks it.
Worker proposal: passes only if every worker votes yes. Extractors can break unanimity by buying one worker's yes vote.
Purchase: an extractor can buy votes. Each costs 0.05 × average wealth × (1 + 5 × pressure × number_of_workers), where pressure ∈ [0, 1] is a global setting for organized counter-pressure. Each bought vote lowers legitimacy by 0.05.
Decree: if an extractor's proposal fails and the extractor holds more than 30% of wealth, it can impose the change unilaterally. This lowers legitimacy by 0.15.
6. Legitimacy
Legitimacy measures how rules were made, not the state of the commons.

Consensus (a change passed with no purchases): legit += 0.05 × (1 − legit).
Purchased passage or attempted purchase: legit -= 0.05 per vote bought.
Decree: legit -= 0.15.
Slow drift toward 0.5 every round.
Below 0.2 triggers revolt (section 4). Stable outcomes need legitimacy above 0.4.
7. War
Types.

Aggressive wars are started by oligarchs and opportunists. They drain economy and environment and reduce the aggressor's own social cohesion. They may yield plunder.
Defensive wars are fought by opportunists and altruists. They drain economy and environment, and they raise the defender's social cohesion.
A defensive war requires a recorded aggressor. Without one, the war doesn't start.

Starting a war. A choice made on expected value: expected benefit (plunder, influence) minus expected cost, using the aggressor's estimate of the defender's means and will. The estimate is imperfect, so miscalculation is possible. Both errors are allowed: a war can start when the aggressor overestimates its advantage, or when both sides underestimate each other's resolve.

Continuing a war. Each round, fighting drains each side's means (economy, reserves, armed retainers) and its will (social cohesion and legitimacy). A war ends when one side's means or will falls below its threshold. There is no peace action. Peace emerges from exhaustion. Negotiated arrangements are possible through messages and alliances, but the engine enforces them only if they change means or will.

Emergency powers. An aggressor at war may use the decree channel with a lower legitimacy cost, or with a cost that depends on the war (OPEN: exact rule).

Intent is hidden. Other players see only signals: mobilization spending, retainers recruited, vote purchases, sudden changes in extraction. Signals are ambiguous. Messages can lie. The engine doesn't check messages for truth. The true intent is private and never appears in the public state or log during the game.
8. Information
Public state: commons, current rules, vote record, pending proposals, the event log (actions only, never intent), and the record store (where accessible).
Private state: each player's wealth, reserves, pending actions, and private intent.
Collapse thresholds: hidden from everyone.
Deliberation messages: visible to all and logged. Their truth is not checked.
9. Records and the historian
Record store. Every event that is written down becomes a record with metadata: author, time, provenance, whether it was preserved, destroyed, or contested, and whether it is a forgery. Records have a survival chance that players can influence.

Influence on the future.

Preservation: archives, schools, copying (raises survival).
Destruction: burning ledgers, erasing messages, suppressing rival archives (lowers survival).
Monument and myth: public statements and official histories (creates records of uncertain weight).
Forgery: records that look authentic but carry weak or hidden provenance.

The historian. At the end of the game, a language model writes a history as a fixed character. The character's identity is derived from the final state:

A survivor enclave's chronicler, writing from the survivors' interests.
A successor civilization's historian, if the commons partly recover, writing from its own faction's position.
An outsider, if collapse is total: an archaeologist or later culture with no stake.

The historian weighs sources freely. It may believe or discount any record, with its judgments shaped by its identity and by each record's provenance. It must cite record IDs for every claim, so the narrative can be checked against the record. It cannot invent events.
10. Collapse and enclaves
When the commons collapse, each surviving player's holdings determine an enclave.

Super-yacht: mobile, fuel- and supply-limited, needs paid or loyal crew. Endgame is drift and stranding.
Walled city: fixed, defensible, needs food, water, and a garrison. Endgame is siege.
Holdings that produce an enclave: cash and retainers favor the yacht; land, infrastructure, and population favor the city (OPEN: exact mapping).
Altruists' survivors can have viable enclaves, such as commons-built settlements that draw on the reserves and goodwill they built. Survival must not reward predation alone.
Enclaves keep the game running after collapse, with their own scarcity, threats, and negotiation.
11. Outcome classes (final-state classification)
Collapse, top wealth share ≥ 0.5 → collapse_oligarchy
Collapse, otherwise → collapse_dispersed
Top wealth share ≥ 0.5 → oligarchy
Social > 0.5 and legitimacy > 0.4 → stable
Environment or economy declining over the last 50 rounds → declining
Legitimacy ≤ 0.4 → low_legitimacy
Otherwise → stalled
12. Humans and agents
Humans and agents submit the same action bundle through the same API.
Action bundle: extraction rate, gift, votes, proposal, vote purchase (extractors only), decree (extractors only), war actions (declare, mobilize, withdraw), message, alliance proposal.
Rounds have a deadline for deliberation. Missing submissions count as empty actions.
Human and agent players see the same information and face the same validation.
13. Determinism and replay
The game is not deterministic. Historian narratives and agent decisions are nondeterministic.
Rules are stochastic, drawn from a seeded RNG. The seed and every random draw are logged.
Every language-model call is logged with its prompt and response.
Replay: a logged game can be reconstructed from its record. Replay tests verify the log, not that the game is predictable.
14. Build order (suggested)
Pass 1: economy, environment, social, legitimacy, rules, voting, purchase and decree, revolt, collapse, outcome classes, scripted bots, event log, and replay.
Pass 2: war, hidden intent, record store, enclaves.
Pass 3: API, round deadlines, human client, language-model agents, historian.
15. OPEN items
Exact war parameters: plunder rules, means and will thresholds, mobilization costs.
Emergency-powers rule for decrees during war.
Mapping from holdings to enclave type.
Historian prompt design and how survivor identity is determined.
Whether intent is ever revealed in the log after the game.
