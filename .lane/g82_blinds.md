# G82 - Organisation 3: blinds (not for landing)

Each defect below was put back into the built code, the round's guard was run, and the file was restored byte for byte.
Defects in different places were put back together, one batch at a time; each is judged only by its own guard's failure.
Batches 1 and 2 ran in the first run (commit f1a11826, the same code). Batches 3 to 6 were run again in the continuation,
on the code of the final round commit, in a private copy of the tree. `git status` was clean after them.

| batch | defect put back | file | guard | result | first line of the failure |
|---|---|---|---|---|---|
| 1 | the transcriber not asked for its state | hooks/useAvatarSession.ts | test_fu2915 | RED | AssertionError: ('V2', {'did': ['GET /api/v1/describe/engines', 'microphone', 'recorder',  |
| 1 | a torn bucket not repaired | org/comms.py | test_fu3009_a_torn_bucket[ids] | RED | agentic_core.config.StoreUnavailable: head.json could not be read whole (24.json could not |
| 1 | the repair needs no number typed back | org/comms.py | test_fu3025_the_owner_repairs | RED | Failed: DID NOT RAISE Refused |
| 1 | any other id not asked for an agreement first | api/comms.py | test_fu2987_two | RED | AssertionError: ('P2', {(403, '{"detail":"agreement: refused: no agreement in force betwee |
| 1 | the studio writes with no merge | api/synthesis_studio.py | test_fu2927 | RED | KeyError: 'b_b72c8f' |
| 1 | a grant not held to the cash before either book moves | economy/qep_movements.py | test_fu2983 | RED | AssertionError: ('F1', '{"detail":"The Workstation\'s host books could not be read whole,  |
| 1 | offered to an account that does not hold the name | auth/record_returns.py | test_fu2925 | RED | AssertionError: ('N2', 'clinical_roster', '{"id":"rr-1748042990ad","store":"clinical_roste |
| 1 | the pair words drawn as raw markup | org/BetweenChannel.tsx | test_fu2987_the_page | RED | AssertionError: assert ('{m.material.untrusted}</blockquote>' in '// G82 (FU-2987; P9.4 cl |
| 2 | posted to the outside route | hooks/useAvatarSession.ts | test_fu2915 | RED | AssertionError: V4 |
| 2 | a torn head's bytes left | org/comms.py | test_fu3009_a_torn_bucket[head] | RED | AssertionError: ('B1', [('head.json', 'acct-g82-b')]) |
| 2 | anyone in the channel repairs it | org/comms.py | test_fu3025_the_owner_repairs | RED | Failed: DID NOT RAISE NotYours |
| 2 | the hold said before the membership | api/comms.py | test_fu2987_two | RED | AssertionError: P1: the hold was said to no member |
| 2 | the write without the lock | api/vsb.py | test_fu2927 | RED | AssertionError: S2: written without the lock |
| 2 | the ledger lets a grant pass its cash | economy/ledger.py | test_fu2983 | RED | Failed: DID NOT RAISE PostingRefused |
| 2 | a name no sign-in checked is taken | auth/record_returns.py | test_fu2925 | RED | AssertionError: ('N3', 'changes', '{"id":"rr-75393a0f2143","store":"changes","record_id":" |
| 3 | a move onto a Quran page not asked after the wait | hooks/useAvatarSession.ts | test_fu2915 | RED | AssertionError: V3 |
| 3 | the erasure not walking a torn head | org/comms.py | test_fu3009_a_torn_bucket[head] | RED | agentic_core.config.StoreUnavailable: head.json could not be read whole (ch-7bef319f4e29's |
| 3 | and in the pair and imported channels | org/comms.py | test_fu3009_the_pair | RED | agentic_core.config.StoreUnavailable: head.json could not be read whole (ch-f3b74986101e's |
| 3 | the last day's keys not written again | org/comms.py | test_fu3025_the_owner_repairs | RED | AssertionError: C6 |
| 3 | the other side told whose words they are | org/comms.py | test_fu2987_two | RED | AssertionError: assert ('g42-a-373873-id' == 'a member of vsb-a4a4a4a4a4' |
| 3 | a field both changed taken whole from the later writer | api/vsb.py | test_fu2930 | RED | agentic_core.api.vsb.WriteConflict: 409: This entity was changed by another writer while t |
| 3 | the amount not typed back | economy/qep_movements.py | test_fu2983 | RED | AssertionError: ('F2', {'confirm_amount_wst': 29.0}) |
| 3 | the kept question's recall entry left unbound | api/kept.py | test_fu2925 | RED | AssertionError: N5 |
| 4 | two clicks open two microphones | hooks/useAvatarSession.ts | test_fu2915 | RED | AssertionError: V3 |
| 4 | a torn record of repairs refuses the erasure | org/comms.py | test_fu3009_a_torn_bucket[all] | RED | agentic_core.config.StoreUnavailable: head.json could not be read whole (repairs.json coul |
| 4 | a head invented by the erasure | org/comms.py | test_fu3009_a_torn_bucket[head] | RED | AssertionError: B1: another person's words were dropped |
| 4 | the export holds the other side's words | org/comms.py | test_fu2987_two | RED | AssertionError: P6 |
| 4 | a conflict written over | api/vsb.py | test_fu2930 | RED | Failed: DID NOT RAISE WriteConflict |
| 4 | a funding left with no record | economy/qep_movements.py | test_fu2983 | RED | AssertionError: F5 |
| 4 | one row alone: the change stamped under a key no reader reads | auth/record_returns.py | test_fu2925 | RED | AssertionError: ('N1', 'clinical_roster', '{"id":"rr-41a98d34e942","state":"confirmed","sa |
| 5 | Arabic heard is sent | hooks/useAvatarSession.ts | test_fu2915 | RED | AssertionError: ('V3', {'did': ['GET /api/v1/describe/engines', 'microphone', 'recorder',  |
| 5 | a torn key bucket left | org/comms.py | test_fu3009_a_torn_bucket[keys] | RED | agentic_core.config.StoreUnavailable: head.json could not be read whole (f3.json could not |
| 5 | the repair behind no hold | api/comms.py | test_fu3025_the_repair_route | RED | AssertionError: assert 200 == 423 |
| 5 | a row lost from a list both writers changed | api/vsb.py | test_fu2930 | RED | AssertionError: ('T2', [{'id': 'r1', 'n': 2}, {'id': 'r2', 'n': 3}]) |
| 5 | any source named is taken | economy/qep_movements.py | test_fu2983 | RED | KeyError: 'capital_fund' |
| 6 | the id buckets not written again | org/comms.py | test_fu3025_the_owner_repairs | RED | TypeError: 'NoneType' object is not subscriptable |

36 of 36 RED.

## What the blinds changed

- 'The id buckets not written again' was NOT red when first tried (in batch 4, first run): the owner's-repair test found
  the retried post by its key and never looked a message up by its id. One line was added to test_fu3025_the_owner_repairs
  (message_by_id after the repair); the defect was then put back alone and is red (batch 6).
- 'A head invented by the erasure' goes red at B1 (another person's words dropped), before the guard's own check for it
  (B2) is reached. B2 is therefore not shown red by itself.
- The first run's printed list said VACUOUS for 14 of these. For 13 (all but the id buckets) that was its log reader, which
  missed failures; read again from the same logs they are red.
