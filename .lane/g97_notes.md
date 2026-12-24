# G97 notes

Base: d48ff75deb88 (detached at the round's base). Rows FU-2789, FU-2909, FU-2911, FU-2794; new rows FU-4040, FU-4041,
FU-4042. No new hold (H96 to H98 unused).

## Built
See the commit message and the BUILT blocks of P17.21 and P17.27 in docs/FABLE_DELIVERY_PROMPT.md.

## Departures and things to decide
1. THE A2UI 1.0 SCHEMA IS NOT VENDORED (the register declares eleven files and names none; FU-2868, the Owner's). Nothing
   was fetched. The leg is built, driven on a made-up stand-in release, and FU-2909 STAYS OPEN. Absent: every OUTSIDE surface
   is refused (code schema); the platform's own surfaces stand on the catalogue rules, said unchecked (refusing them would
   have broken G22's composed views and its guards).
2. When the release is vendored, the published schema may refuse this platform's own catalogue (its component and prop
   names are ours). Every composed view would then fall back to its static page. Run the leg over the templates first.
   The message shapes and the media types were written from the published description, not read from the files.
3. The acting action is not in rules.json: G22's guard holds every ordinary id there to a page. act.py's ACTS is its
   own table, named only by an A2A arrival. The delegation (protocol.delegate, a person's exact approval of this act) is
   its clearance; admit.CLEARANCE stays empty, as G73's guard holds it.
4. admit.admit() does not read a peer's trust for ingress internal; admit.run()'s revalidation does. So press() reads it
   before anything is filed, and the order reads it again as the step runs. admit.py is unchanged.
5. An MCP arrival (remote.from_mcp) has no product caller, and no page mounts OutsideView.tsx (FU-4042).
6. The processor fixtures are hand-written stand-ins, not recordings (FU-4041). modes.usable still refuses the mode.
7. vitest and tsc were NOT run: no JavaScript packages are in this worktree. OutsideView.tsx and OutsideView.test.tsx are
   therefore unrun. The empty sandbox attribute was tried once in the installed browser on a loopback page: a hostile
   document in it ran nothing and read nothing; the same document with no sandbox attribute read the page's stored secret.
8. Test commands: the brief says one at a time with -n 1. Independent commands were run side by side (each -n 1 or -n 0),
   as the session's system instructions asked, with memory read first.
9. PYTHONDONTWRITEBYTECODE is set here, so conftest's warm-up of the spine's bytecode never kept it and every -n 1 run paid
   minutes for it. It was unset for the spine's runs only (git ignores __pycache__).
10. The temporary folder is SHARED with other runs. A scratch file of this run, blinds.py, had the same name as run G95's.
   G95's file was there when this run next edited and started it: the edit's two replacements matched nothing in it (the
   content should be unchanged), and the arguments matched none of its blinds (nothing was mutated or run). If G95 lost an
   earlier copy of its blinds.py at about 01:55 UTC, this run's write is why. This run then moved to a folder of its own.
11. THE ADAPTER MOVED. It was first written under interop/commerce/ and turned two neighbours red: test_g35's
   test_w3325_a_float_is_refused_but_in_the_one_ledger_conversion (a path's "/" reads as a division there) and test_g13's
   test_w3302_static no-money-path guard (no payments import under interop/). It now lives in agentic_core/adapters/, already
   protected, where it may import W3200's classifier. Neither guard was changed.
12. The stand-in file carries the one kit's basis and not-verified words and its made-up-data screen (adapters/recorded.py),
   but not the kit's exchange format: that matches method, path and query, has no request body, and its marker says the
   fixture maker made the file, which is not so here.
13. FU-4040 and FU-4042 are batched into W3321 and FU-4041 into W3327 (the register's triage rule). If those rounds are
   marked landed when G97 lands, the triage will ask for another round: none of the three can be built before the Owner's
   vendoring, processor choice, or an outside host's page.
