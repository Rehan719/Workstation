# fu2994 lane notes

Base: 21f50540 (origin/int-base). Rows: FU-2994 (BUILT, open, closes at the landing, leaves G127), FU-4700 (new, open, P4.5).
No hold. No plan item marked.

## What was already there
G83 (W3434) had built a digest-keyed copy with one lock per digest, and left only the capped run undone. Read against this
round's brief it had these faults, each fixed here with a guard:
- docs/PRIORITY.json is read by the computation and was not in the key: a changed weight was served stale for up to 600 s.
- The digest was taken before the computation only: a file changed under it left the new answer under the old digest.
- A named file leaving the tree was not seen for up to 600 s.
- A failing or unavailable computation was run again by each waiter in turn.
- GET /api/v1/plan computed on the event loop: nothing else, /health included, was answered meanwhile.
- Each waiter held a worker thread; each kept answer was encoded again (5.6 MB) for every caller.

## The bound
One body per route, two routes, at most 32 MiB each (READ_KEPT_MAX_BYTES), shared and not copied per caller. Today: 5.6 MB and
under 4 KB. A larger answer is served and not kept. Running computations are listed only while they run. G83's age limit
(600 s) stays: `git ls-files` (tracked or not) is the one input still seen only at that age; it matters in a checkout only.

## The measurement (docs/release_caps_2026-12-24.json; this machine, not the release machine)
| | before (21f50540) | after |
| --- | --- | --- |
| register's read, kept, median of 5 | 0.5995 s | 0.095 s |
| 16 callers at once, slowest | 9.7725 s | 0.9034 s |
| 4 callers at once in the ramp, slowest | 2.2286 s | 0.2025 s |
| FIRST register's read, 4 at once, slowest | 37.2985 s | 38.4327 s |
| FIRST plan read, 4 at once, slowest | 6.7359 s | 7.6204 s |
| /health during the first plan read, slowest | 6.7347 s (1 answer) | 0.19 s (13 answers) |
| GET /api/v1/plan, kept, median of 5 | 0.0133 s | 0.089 s |
| process peak memory (VmHWM, whole run with boot) | 539 MiB | 424 MiB |
CPU share seen over the run: 0.255 and 0.259 of one CPU. One run of each; no spread between runs is known. The kept plan read's
0.013 against 0.089 s: a read now goes through a worker thread, and either value is within one 100 ms stop-and-continue
period, so the difference is not resolved by this method. "Before" is the base, which has G83's cache; the 22 Dec record
is from before G83.

## Departures
1. Byte for byte: cached and uncached responses are the same outside `read` (served_from, computed_at, digest, basis), which
   G83 put in so an answer says which it is, and which its guard asserts. Dropping it would loosen that guard. Both routes'
   responses and the OpenAPI text were compared with the base's, first and second read (computed_at and digest masked): same.
2. The cap: the control groups are mounted read-only in this run, so none could be made. The server was run 25 ms of every
   100 ms by stop and continue signals after its boot. No memory cap was held, and the record claims none.
3. The instrument (scripts/) is read-only in this run and unchanged. It was driven by .lane/fu2994_drive.py, which imports its
   functions; that asks the first read with four callers before the instrument's own routes, because its ramp
   only reaches the read once it is kept. .lane/fu2994_held.py starts and holds the server.
4. The before record is inside the one new dated file, under before_the_build. The 22 Dec file is untouched.
5. Pytest: some runs of independent parts were made side by side (each -n 1, its own data folder), not one at a time, to
   shorten the run. The measurement ran alone.
6. FU-4700 took its placeholder by editing the id the command gave (FU-3421) and rendering again.

## Open for the coordinator
- FU-2994's ACCEPT asks for a stated bound, measured by the capped run. The kept read has one. The first read has none (about 38 s
  here) and is FU-4700. Whether FU-2994 closes on that, or waits for a true capped run on a machine that can make the
  groups, is for the landing.
- At the landing: FU-4700 is numbered in the register, both rendered plans, docs/DEPLOYMENT.md, the commit message and here.
- The attack census, holds register, protected paths and privacy facts needed no change.
- No guard was found red on the base among those run. The full spine was not run (the lane runs it).

## Review
Base: 543434ff (the round's notes on 8a648a85). Fix commit: "fu2994 review: a copy is kept only for what its read began from ...".
"Fixed" means: confirmed by a guard red on 8a648a85's code, then fixed, the guard green.

| Probe | Finding | Result |
| --- | --- | --- |
| 1 | each of the four key files changed after a read, and as a read ends (both routes): the next read is computed afresh | held; the second is now guarded |
| 1 | a file an open row names left the tree while the read ran: its state was noted AFTER the read, so "in the tree" was kept and served for up to 600 s | CONFIRMED, fixed |
| 1 | the same file away and back while the read ran: the answer saying it is gone could be kept | CONFIRMED (blind R2), fixed |
| 1 | a plan file changed between the digest and the start of the read: the new bytes' answer kept under the old digest, and served when the old bytes came back | CONFIRMED, fixed |
| 1 | whoever asked after a named file left, or after bytes changed and came back, joined the read begun before it | CONFIRMED, fixed: they share one new read |
| 2 | 16 callers, the one computation raising, none / the first / two of them cancelled: one run, each other caller the failure once, none hangs, the next is answered afresh | held; guarded with 16 |
| 2 | the computation raising StopIteration: asyncio refuses to hand it on, and every waiter hung | CONFIRMED, fixed (a RuntimeError saying the read was stopped). Reach is small: the two reads catch Exception almost everywhere |
| 3 | a planted body of 33,554,810 bytes (over 32 MiB) on both routes: served, not kept; one of 32,506,235 is kept; a name that is not one of the two is never kept | held |
| 4 | both routes, first and kept read, the base's module and this one over the same tree: same bytes and headers (computed_at and digest masked: the time, and a digest that now covers a fourth file); the OpenAPI text the same | held, with that exception |
| 5 | a server on loopback, 16 first reads at once, whole CPU: /health slowest 0.272 s of 90 during the register's read (8.35 s), 0.238 s of 16 during the plan's (1.65 s) | held |
| 6 | both halves of docs/release_caps_2026-12-24.json and docs/DEPLOYMENT.md say a round's machine, not the release machine, no kernel's cap; the 22 December file has no difference from 21f50540 | held |
| 7 | FU-4700: schedule runs 15 times in one read (counted); _resolve is 12.6 of 23.0 profiled seconds; 6,035 tracked files now, 6,029 said; about 8 s at a whole CPU | held |

Said, not changed:
- `read.basis` still says "a changed byte in any of the three is read afresh": there are four (docs/PRIORITY.json). It understates.
  Changing it would change the response's bytes, which probe 4 holds to the base's. For the coordinator.
- The build's notes say `git ls-files` is the ONE input seen only after 600 s. Two more are: a route's file prefix becoming a
  directory, and a top-level folder an image does not hold appearing. All matter in a checkout only.
- Editing a named file while a read runs means that read's answer is served and not kept (its stat is compared): one more read.
- The measurement was not made again on the fixed code: the fix adds one parse of the register and two rounds of stat to a
  computation. Kept reads on loopback at a whole CPU: 0.019 s and 0.013 s, one each.

Tests on the fixed code, each command -n 1: the round's file 32 passed; plan and follow-up spine tests by -k 106 passed (53 and
53); register guards of the spine by -k (w1746, w1716, w2000, w2005, w2102, w1950, w1251, w2702_built) 8 passed; g83 and g63b 11
passed; g04, g29 and g43 32 passed; g86, g21, g17, g13 and g52 by -k (plan, register, census ...) 9 passed. The spine's 106 and
g83/g63b ran before the last amend, which changed the round's test file only. followups check, capability census --check-supply,
assurance graph --check and the privacy check: ok (the last had no private marker list to read). The full spine was not run.
Departure: independent test commands ran side by side (up to four), not one at a time, to shorten the run.
