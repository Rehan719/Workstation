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

# Review 1 (security and the round's rules), on 078f56dc

Probes were throwaway files under the run's temp folder; real requests went to a loopback server only (a stand-in
resolver and a socket stand-in that sends the checked address to it). No name was looked up and nothing connected outward.

## Confirmed and fixed (a guard each, test_g99_review1_*, blinds in .lane/g99_blinds.md)

| row | the defect | the fix |
|---|---|---|
| FU-3043 | the old IPv6 site-local block counted as public, so it opened without own_network; with own_network a cloud's metadata inside the protocol assignments, two more clouds' IPv6 metadata blocks, 0/8, benchmark and documentation blocks opened; one cloud's host agent on a public address opened always | pull.NEVER_OPENED (by numbers); own_network opens the three private IPv4 blocks and fc00::/7 only |
| FU-3055 | os.walk passes over a folder it cannot list, so an added file in one (still opened by name) went unseen and the bundle started | an unread folder refuses the start |
| FU-3056 | an ends record emptied to nothing read as "no record": beside an older ledger every end came back | an emptied record is damage: nothing granted |
| FU-3056 | a stop made while the record is damaged wrote only its own row: a peer's or entity's running jobs were not cancelled, and after the repair and the Owner's lift its delegations were live and the peer approved | the stop ends them in the file in the same write (stop._end_in) and cancels by the file's own chains |
| FU-3008, FU-3065 | an approved snapshot restore could put back an older jobs/jobs.jsonl or spend/ledger.jsonl: units and budget given again | ops/snapshots.NEVER_RESTORED_COUNTS, refused 409. Kept apart from NEVER_RESTORED, which a customer bundle's restore into a fresh root also reads |
| FU-3037 | an ask split over two fields (figure in the context, "Forecast it." in the goal), or written with zero-width, soft-hyphen or full-width characters, was not refused | the text is folded; the first field is read with each other one |

## Confirmed, a row (too large or not this round's to settle)

- FU-4100 (P16.27, tier 2): own_network is the mandate representative's word, and any signed-in person who makes a mandate
  is its representative. On a server many customers share, that opens the PLATFORM's private network. It is what FU-3043's
  ACCEPT asks for, so it was not changed; nothing is reachable while the pull switch is off. Needed before that switch.
- FU-4101 (P17.39, tier 2): the "both files put back together" gap, judged NOT small. Tried at every byte length of the
  record: beside the current ledger no cut brings anything back; beside an older ledger only a cut at a line's end does
  (the emptied file is now refused). Another file on the same disk would not close it; it needs a witness off the disk.

## Refuted (probed, held)

- FU-3043: a rebinding answer (public, then private) opened only the address checked, one lookup a hop; redirects to a
  listed name that resolves privately, to loopback in IPv4, IPv6 and mapped form, with userinfo and to file: refused; short
  and whole-number spellings of loopback are resolved and refused; NAT64's and SIIT's well-known prefixes, 6to4 and Teredo
  refused; a proxy variable is not read. own_network must be exactly true and is set only by the representative.
- FU-3056: only stop.lift lifts; every writer goes through the record; a missing record beside the current ledger keeps
  every end.
- FU-3065: read, not driven: the mark is copied to tasks and asyncio.to_thread threads; no gateway path starts a bare
  thread that calls the ledger; it only ever lowers what may be spent; peers' model steps stay on the platform. No real money.
- FU-3008: a roll neither loses nor doubles units (the build's guard; read again).
- FU-3069: 410 with the switch on, off and unset, a key or none, no sign-in, a form or raw bytes; no call, no socket.
- FU-3055: changed, added, removed, linked file and archive refused (the build's guard). The archive beside the folder is
  not bound into the box.
- FU-3040, 3041, 3044: read only: the current representative's alone, filing decides nothing, kind and args from the record.

## Not changed, said plainly

- interop/revocations.py (G94) still reads an EMPTY record as none; the same small fix would fit it. Not this round's file.
- interop's admissions store can still be restored from a snapshot: an older copy forgets that a request was admitted, so a
  multi-use delegation could be asked again, within its units.
- A job's units are counted once however often it is retried (one retry), as FU-3000 left it.
- FU-3037: routes that compose a document or a simulation (the fabric's digital twin stage among them) do not read the rule,
  as the build notes say. Wordings without forecast, predict, projection or prognosis ("what will our sales be?") are not
  caught by the rule's own word list (G84).

## Rules

No switch flipped outside monkeypatch; no name, email, address, model id or home path added (addresses are numbers);
line endings kept (the living plan CRLF, the rest LF); rows still open with their BUILT words.

## Tests

- The round's file: 22 passed (15 of the build, 7 of review 1).
- Neighbours, green: G08, G13, G15, G16, G19, G21, G23, G24, G26, G32, G33, G34, G35, G36, G37, G38, G39, G41, G42, G43
  (its w2814 in the worktree: a one-commit copy has no HEAD~1), G58, G59, G64, G64b, G71, G73, G81, G83,
  G84, G86, G87, G88 (two), G93, G94, G95, G96. G64 and G58 (29 tests) all finished, the run's time limit then ending
  pytest's own shutdown before its summary line.
- Red with AND without these fixes (run on an unfixed copy): G10 hostile_servers (AI_DISABLE_LOCAL is not set when the file
  runs without the spine); G27 four and G72 three (the nested box and its SDK cannot start here).
- Red here, not run on the unfixed copy: G55 two (named above as red on the base) and G85 fu3021 (the nested box: its
  text says so); G97 review2_the_rounds_local_notes (.lane/ is tracked on this branch).
- Spine, by name: W2003, W1744, W1974, W2808, W2114 (two), W1201, W504c, W597, the law filing guard, W847, W1137, W462, W469: 14
  passed. The spine's quarters: not run, as the brief says.
- followups render and check, capability census --check and --check-supply, page guard census, threat model, privacy
  check, assurance graph (written again): ok.
- DEPARTURE from "one test command at a time": the harness asked for slow suites to be split and run at once, so up to four
  pytest runs (each -n 1) ran together, each in its own copy of the tree with its own data folder.
- One command was refused by the lane runner for an environment listing in it; it was run again without that part.
