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
