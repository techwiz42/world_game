# Empire: record institutions and autonomy (supplement to empire_spec.md and empire_technology.md)

Status: design draft. Numbers are untuned defaults held in config. OPEN items are marked.

## 1. Purpose
Records and knowledge do not persist by themselves. They are kept by institutions:
archives, schools, academies, and universities. This section defines those institutions,
how their governance determines whether they stay independent of the rulers, and how
independence affects preservation, knowledge growth, and the historian's sources.

The design principle comes from the historical pattern: protections for inquiry depend on
who holds the power to appoint, promote, and remove the people who keep the records.
Good intentions are not enough.

## 2. Institutions
Each institution is an entity in the world state with:
- **Kind:** `archive`, `school`, or `academy`. Each kind affects the record store differently
  (section 5).
- **Governance:** the mode by which its leadership is chosen (section 3).
- **Autonomy:** a stock from 0 to 1, derived from governance and history (section 4).
- **Holdings:** records and knowledge the institution keeps (spec section 9).
- **Staff:** scholars and keepers who carry knowledge (section 6).
- **Founder:** the player or faction that created it, which is recorded in the log.

Institutions can be founded through an investment action. Founding costs economy and
knowledge, and the founding charter sets the initial governance mode.

## 3. Governance modes
The governance mode decides who can appoint, promote, and remove the institution's leaders
and staff. The modes are ordered from least to most autonomous:

| Mode | Who decides appointments | Who can remove leaders | Base autonomy |
|---|---|---|---|
| `ruler-appointed` | the ruling faction, by decree | the ruling faction | 0.1 |
| `purchasable` | whoever holds the seat's price | whoever holds the seat | 0.2 |
| `trustee` | a board named by the ruling faction | the board | 0.4 |
| `elected` | members of the institution, by vote | a membership vote | 0.7 |
| `self-governing` | the staff, from among themselves | a staff vote, under a charter | 0.9 |

A mode is a starting point. Autonomy changes over time through section 4.

**Staff tenure.** Governance can also include tenure: staff who cannot be removed except by
a membership vote. Tenure raises the autonomy ceiling by 0.1, up to a maximum of 1.0.

**Founding charter.** The charter can require a supermajority to change governance. That raises
the cost of capture (section 4) but also makes the institution slower to reform.

## 4. Autonomy and capture
**Autonomy moves each round:**
- Rises toward the base autonomy of the governance mode: `autonomy += 0.05 × (base − autonomy)`.
- Falls when the ruling faction uses the decree channel on the institution, by 0.2.
- Falls when a purchase captures one of its seats, by 0.1 per seat bought.
- Falls during war in which the institution's home faction is the aggressor, by 0.05 per round
  (spec section 7).
- Rises after a successful membership vote to change governance, by 0.1.

**Capture.** An institution is captured when a faction holds a majority of its seats or can
remove its leaders at will. Capture changes the governance mode to the captor's preferred
mode. Captured institutions still exist, but their records and staff now answer to the captor.

**Loyalty tests (oaths).** A faction can require staff to pledge loyalty as a condition of
employment. Each pledge costs the institution a share of its staff and raises the chance the
remaining staff behave cautiously. The loyalty test is the purchase channel applied to people:
it pays for compliance rather than winning it. It lowers the institution's autonomy by 0.1
for each round it is in force.

**Purges.** A faction can remove a class of staff for their views, affiliation, or association
(guilt by association). A purge lowers knowledge growth from the institution for the next
N rounds (default 20), since the staff who carried that knowledge are gone. This is the
dry-rot mechanism and the source of knowledge loss in the technology supplement.

## 5. How institutions affect records and knowledge
**Preservation.** Each institution kind sets the base survival chance for records it holds:
- `archive`: high survival, low active production. Records persist unless captured and destroyed.
- `school`: moderate survival. Records are copied through teaching, so the knowledge outlives
  any single document.
- `academy`: low survival for raw records, high production of knowledge. Its outputs enter
  the record store as contested or authoritative records, depending on its autonomy.

The effective survival rate multiplies the base by the institution's autonomy. A captured
institution destroys records at a rate set by the captor (spec section 9).

**Knowledge growth.** An institution adds to the knowledge stock (technology supplement,
section 4) each round, scaled by:
- its staff count,
- its autonomy (independent inquiry produces more knowledge),
- the tier of the civilization (higher tiers need more institutional support).

**Legitimacy.** A ruler who captures an institution lowers legitimacy by 0.05 per capture,
since the change came through power, not consensus (spec section 6). An institution that
moves to a more autonomous governance mode through a membership vote raises legitimacy
by 0.05, since that change came through consensus.

## 6. Staff
- Staff carry knowledge. Each scholar or keeper adds a fixed amount to the institution's
  knowledge growth.
- Staff can leave, be purged, or be bought. A purchase costs the buyer the staff member's
  price, which is set by reputation and the institution's autonomy.
- Staff can emigrate to another institution, or to a successor polity, as the civilization
  collapses. This is how knowledge survives collapse without any record surviving.

## 7. Institutions and the historian
- The historian's sources include institutional holdings, subject to survival (spec section 9).
- Each record carries the autonomy of the institution that produced it. The historian can
  weigh records from captured institutions differently from records from autonomous ones.
  The historian's freedom to weigh (spec section 9) still applies.
- A historian whose source institution was self-governing may have records a later
  institution-less historian would not. The final historian identity (spec section 9)
  therefore depends in part on which institutions survived.

## 8. Interaction with the other sections
- **Rule changes:** governance changes are a new kind of rule change. They use the same
  voting and purchase channels, but they are measured against the institution's charter,
  not the commons parameters. OPEN: whether governance changes belong in the existing
  `cap` and `tax` parameter set or in a separate channel.
- **War:** aggressive wars lower institutional autonomy in the aggressor's home institutions.
  Defensive wars raise it in the defender's institutions, which is the cohesion effect
  from the war section, applied to knowledge.
- **Tiers:** a tier cannot advance without institutions to carry the knowledge (technology
  supplement, section 4). Regression is more likely where institutions have been captured
  or purged.
- **Collapse:** institutions can be lost with the commons. Staff who emigrate preserve
  knowledge, not records. A civilization can lose its archives and keep its knowledge, or
  keep its archives and lose the knowledge.

## 9. Engine requirements
- Institutions are entities in the world state, with the fields in section 2.
- Governance changes, captures, purges, and loyalty tests are logged events. The log records
  who acted and what changed, but not the private intent behind the action (spec section 7).
- Autonomy is a derived value. Its inputs are logged, so any change can be explained from
  the log.
- Institution-level values are part of the public state. Each player can see which
  institutions exist, their governance mode, and their approximate autonomy. Exact values
  for captured institutions may be hidden until a player has inspected them. OPEN.

## 10. Open items
- Whether governance changes use the existing rule parameters or a separate channel.
- Exact purge duration and the knowledge loss per purged staff member.
- Price of staff and the formula for purchase.
- Whether approximate autonomy is public or hidden from non-owners.
- Whether institutions can be founded during collapse, and how emigrant staff re-form.
- Staff counts and knowledge contributions by institution kind, to be tuned against
  the technology thresholds.
