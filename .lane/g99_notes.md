# G99 lane notes (W3446): the last wave-3 clean-up

Base: 6e57155a1a9d1f486ebcb7ef616532bd0c4c97a7 (origin/int-base).

## The candidate rows (open, added by the wave-3 rounds)

BUILD, each with "BUILT ... to close at G99's landing under its round id, W3446":

| row | what was built | guard |
|---|---|---|
| FU-3069 | the avatar's outside transcribing door retired: 410 before the switch, a key or the form | test_fu3069_ |
| FU-3054 | the line-height check as a step of the browser job | test_fu3054_ |
| FU-3053 | names and keyboard reach on the economy, anatomy and journey pages | test_fu3053_ |
| FU-3065 | an outside call inside a protocol job held within its delegation's budget | test_fu3065_ |
| FU-3008 | a roll of the job store keeps each delegation's units | test_fu3008_ |
| FU-3037 | every conversational door refuses a forecast figure by the one rule | test_fu3037_ |
| FU-3040 | the representative files the approval request of their step or held upload | test_fu3040_ (two) |
| FU-3041 | a person states a guessed charset; the held records are read again | test_fu3041_ |
| FU-3044 | paused sources listed and resumed on the Command Centre | test_fu3044_ |
| FU-3043 | a pull resolves once, checks each address, opens the one checked | test_fu3043_ |
| FU-3055 | a folder release starts only when every file is the release's | test_fu3055_ |
| FU-3056 | every end, stop and held state in the ledger kept in an append-only record | test_fu3056_ (two) |
| FU-3047 | no code: P5.14 clause 2's four guards each seen red on a planted defect | .lane/g99_blinds.md |

LEFT:

| row | why |
|---|---|
| FU-3035, 3036, 3038, 3042, 3048, 3049, 3061, 3071 | the Owner's (owner_gated); FU-3071 also named in the brief |
| FU-3045, 3072 | wait on a dispatched CI run being read |
| FU-3046 | too large: the guard needs each of the 278 stores in the retention register classed (waits on a person, or not and why), and reading showed no quick rule; four spine tests also hold NOT_READ_YET empty. Not attempted |
| FU-3050 | a new dependency while the lockfile is frozen |
| FU-3051 | the published revision is not in the tree, and there is no network here |
| FU-3057 | the Owner's decision on a private address; the health exchange is large |
| FU-3058 | an unpublished page: the extension's release and media type (FU-2909) |
| FU-3059 | the Owner's choice of processor |
| FU-3060, 3062, 3064, 3067 | too large for this round (3064: about a hundred guards read the present form) |
| FU-3066 | needs the Owner's ruling on the class |
| FU-3068 | needs a rule the Owner agrees (who may repair which channel) |
| FU-3070 | needs a scholar's or the Owner's list |

Rows that name one of these rounds only in a note (FU-399, 1997, 2749, 2815 and others) were not added by them.
LEFT as the brief says: FU-3034, 2867, 2869, 2977, 2763, 2978, 2979, 3071 (each still open on the base).

## Already fixed in batch 3: present on this base

- docs/AUDIT_SLICES.json holds agentic_core.api.review_checklist (G81).
- agentic_core/org/comms.py rebuilds a torn key bucket from the last day's rows (G82, FU-3009).
- FU-3862 is no row; FU-3063 is, and is done. FU-3052 is done too.
- G82's H67 double count: left; no user-visible effect was looked for beyond the review's own finding.

## Departures and what the coordinator should know

1. NOT RUN HERE: anything needing node_modules or a browser. The three new rendered tests in CentreActs.test.tsx, the
   type check of the five changed pages, the axe step on FU-3053's pages and FU-3054's new step are first run by CI.
2. locks/worker/agents.json is NOT changed: its gemini pin still says "nothing checks an unpacked folder", which is now
   understated. test_g93_sitting_g.py holds those words while FU-3055 is open, and the file is the Owner's pin record:
   correct it at the landing that closes the row.
3. FU-3055 asks for the downloaded archive to be kept beside the unpacked folder (never inside it).
4. Changed on purpose: test_g105_axe_parse5.py follows FU-3053's status (open: its seven keys excused; done: none).
   In test_mvp_spine.py: round8_honesty, W1508, W2003 review 1 and W3100 lower AVATAR_TRANSCRIBE_RETIRED by monkeypatch
   to keep testing the code behind the door, and the browser job's step list has FU-3054's step.
5. FU-3056 adds one file, mcp/grants.ends.jsonl, beside the ledger. All 17 of the ledger's write sites go through it. A
   record that is not whole grants nothing until the Owner repairs it (as G94's does); a stop can still be made then.
   A lift rolled back by an older ledger leaves the stop standing: the Owner lifts it again. Not held: both files put
   back together; a delegation's one use (used_at).
6. FU-3037: the routes that write a document asked for by name are not conversational doors and do not read the rule.
7. FU-3043: a new source field, "own_network": true, is the representative's word that a system is on their own network;
   no page sets it yet. A NAT64 mapping to a private address is not seen. The guard's addresses are made from numbers,
   and pull.py names one block (a cloud machine's IPv6 metadata) by its number: no address literal is tracked.
8. No new row, no new hold: FU-4100 and H120 upward are unused.
9. The blinds were planted a set at a time, not one by one (.lane/g99_blinds.md says how each was attributed).
10. The lane runner refused one command because a comment being edited held a network tool's name; nothing was fetched
    or tried another way, and that wording was left as it was.

## Red on the base before this round (run on a clean copy of 6e57155a, same names)

Each starts a child in the nested namespace box, which this run's sandbox cannot make:
- test_g27_agents.py: test_w3010_an_agent_runs_only_in_the_box_..., test_w3010_the_made_up_agent_never_tries_...,
  test_w3010_the_made_up_agents_escape_scenario_..., test_w3322_the_snoop_and_every_escape_...
- test_g55_engines.py: test_w1923_the_chief_hears_a_voice_..., test_w1924_a_video_file_is_rendered_...
- test_g77_cleanup.py: test_fu3023_a_planted_outbound_call_...

## Test results (python -m pytest -n 1)

- The round's tests, integration_tests/test_g99_cleanup.py: 15 passed.
- Neighbours: the 37 other test files that name the ledger, peers, delegations or remote access, with the round's own:
  424 passed, 2 skipped, 7 failed (the seven named above). G79, G82, G71, G89, G93, G96 and G105 were run apart: green.
- Register guards (222 selected by name from the spine, G93, G96, G99 and G105): 222 passed, 1 skipped.
- The spine's ledger, snapshot, delegation, spend, avatar and jobs tests: 60 passed, 2 skipped, 2 failed
  (test_w507_fu300_, test_w2114_). An earlier selection (retired doors, W1508, W2002, W2003, W2909, W3100): 152 passed
  and 3 failed, the three then mended (one guard's sample words; docs/PAGE_GUARD_CENSUS.json written again).
- capability census --check and --check-supply, followups check, page guard census, threat model check, privacy check: ok.
- The spine's quarters: not run here, as the brief says.

test_w507_fu300_ and test_w2114_ were red only from what earlier runs left in data/_test_store__gw0 (git-ignored, kept
between runs by design: an override left by a run of W507 stopped by a time limit, and another W2114 test's entry in the
erasure journal). With the folder removed both pass (3 passed). It was made by this run's own tests; it is removed again
at the end, so the quarters start clean. Running them twice over one store may show W2114's again.
