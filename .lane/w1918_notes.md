# W1918 builder's notes: immersive learning 1 (scene module, articulation, memory palace)

## What was built

- **The scene module** (`apps/workstation-superapp/src/components/immersive/Scene.tsx`, `SceneTextEquivalent.tsx`).
  It takes a scene description (objects, labels, camera stops) and always draws two views: a flat SVG view and a text
  equivalent. The text equivalent is an ordered list of buttons. Tab reaches every item, the arrows and Home/End move
  between them, Enter or Space chooses one, and the choice is announced in a polite live region. A WebGL 3D view
  (three, loaded on demand) is offered only where WebGL exists, and is drawn only when the learner asks for it. Its
  canvas is aria-hidden. When the learner prefers reduced motion, the camera jumps straight to the stop and nothing
  animates. No microphone, device camera or motion sensor is used anywhere in `components/immersive/`. Colours come
  only from palette classes: three's colours are read from the computed style of those classes.
- **Articulation** (`agentic_core/religious_domain/immersive/articulation.py`, `components/immersive/Articulation.tsx`,
  `docs/ARTICULATION_LETTERS.json`).
  - The catalogue holds the 28 letters by fixed id, each with its code point (no glyph is typed), its point, the
    point's group (throat, tongue, lips, nasal passage) and a draft English teaching text at a version.
  - `GET /api/v1/qep/immersive/articulation[/{letter_id}]` shows a letter's form (the point's name, the group, the text
    and the figure coordinates) only in the exact bytes a rostered scholar approved. The gate is
    `scholar_review.published_body`, key `articulation:<id>:v<n>`.
  - A review account (H09 open) sees each unapproved form marked "draft, not approved by a scholar". An edit withholds
    the form again.
  - The Owner queues the forms by command: `python -m agentic_core.religious_domain.immersive.articulation submit`. A
    form that carries Arabic is refused at that door. No route submits or approves anything.
  - The figure is an authored placeholder (a head outline and simple shapes). It carries the label "placeholder
    figure: a licensed or authored model is the Owner's to supply" while no current `articulation-3d-model` row
    exists. The placeholder's own row is `articulation-placeholder-figure` in `docs/SOURCES.json`.
  - Nothing reads or returns a recording, score or result.
- **Memory palace** (`agentic_core/religious_domain/immersive/palace.py`, `components/immersive/MemoryPalace.tsx`).
  - The palace has 12 fixed loci in 3 rooms. Each learner has one palace, stored in `immersive/palaces.json` and kept
    only after the W1729 opt-in, with sign-in on. A review account's palace carries the review mark.
  - Routes: `GET`/`POST /palace`, `GET /palace/{palace_id}`, `PUT`/`DELETE /palace/{palace_id}/loci/{locus_id}`.
  - A placement is ids only: the body is read raw and bounded at 2 KB. Arabic, `\u` escapes, any other field,
    non-integers and bools are all refused whole with "Nothing was kept". The body is never echoed back.
  - Verses come only from W1956's pinned dataset (`quran_arabic_gate.dataset()`), shown as its exact bytes with a
    sha256. No dataset is pinned in the tree, so each verse says so instead.
  - Another person's palace id gets exactly the same answer as an id that names nothing (404, same body).
  - The palace is in the learner's export, removed by their delete, and removed by `retention.erase`.
  - Every palace answer says "a memory aid, not a hifz certification".
- **Hold H16** is now built. Its site is `articulation.py`, and `palace.py` also asks `is_open("H16", ...)`. It is never
  open for a child's account (403, "Immersive learning is not part of child mode."). The mounts are one line in
  `religious_domain/api.py` plus one line each in the export and the delete, one JSX line in `QEPStudio.tsx`, and one
  in `LessonPlayer.tsx` (a compact disclosure that asks the server nothing until it is opened).
- **Registers and docs:** H16, and H09's `what`/`built_part`; `RETENTION_REGISTER` (`immersive/palaces.json`) and
  `retention.ERASERS`; `route_inventory` KINDS (`letter_id` and `locus_id` as CATALOGUE, `palace_id` as DRIVEN, with a
  recipe in test_w1719_); `roles.py` content roles; `AUDIT_SLICES` (religion slice); `COVERAGE_REGISTER` (two journey
  rows); `SOURCES.json` (the placeholder row). Re-rendered by their scripts: `CAPABILITY_CENSUS`, `PAGE_GUARD_CENSUS`,
  `APPEARANCE_CENSUS`, `PRIVACY_FACTS` and the README figures.
- **Rows by title** (through `scripts/followups.py`; ids read back):
  - medium "…no articulation visualisations…": closed, built, by W1918.
  - low, tier 3 "…no private memory palace…": closed, built, by W1918.
  - owner-gated, tier 3, slot OWNER "No licensed or authored 3D articulation model is supplied; a placeholder figure
    stands": open, and named in the Owner's lists (`FABLE_DELIVERY_PROMPT.md`'s STILL WITH THE OWNER and
    `RESUME_ON_MY_MACHINE.md`), as test_w1696 requires.
- **Guard:** `test_w1918_immersive_scenes_teach_with_a_text_equivalent_and_never_listen_or_assess` (L1-L5).
  `fix_rule_check` reports it as WHOLE.
- **Rendered tests:** `immersive/Scene.test.tsx`, `Articulation.test.tsx` and `MemoryPalace.test.tsx`.

## Decisions for the reviewers

1. **More than "one mount line" in `api.py`.** The brief asks for one line, but the palace must also be in the
   learner's export and removed by their delete. So there is one line in `learner_export` and one in `learner_delete`,
   as W1908 did (the guard pins `_m1918.` at exactly 3).
2. **The studio mount.** `QEPStudio.tsx` gets two import lines and one JSX line holding
   `<Articulation compact /><MemoryPalace signedIn={signedIn} />`. `MemoryPalace` asks nothing when the learner is
   not signed in. `LessonPlayer.tsx` gets one import and one line, drawn only beside a played lesson or draft. W1906's
   rendered test `LessonPlayer.test.tsx` pins the player's keyboard order; it is moved on purpose, with a dated
   comment, to include `articulation-open`.
3. **The draft teaching texts were written by this round, in plain English (no Arabic).** They are conventional
   descriptions of the points, written for a scholar to approve, change or reject. They are never shown to a learner
   until approved. Religious-content review: please read in particular the alif/hamza wording, which says the long
   vowel is not this point, and the nasal passage as an "also" point of mim and nun only.
4. **What a scholar approves.** The whole form, as one sorted-key JSON string: the text, the point's name, its group
   and the figure's coordinates. An edit to either the text or the figure therefore reopens review. The review surface
   is `articulation`, so each letter is its own queue (`articulation:<id>`). Otherwise `QUEUE_CAP` (20 per queue)
   would refuse letters 21 to 28.
5. **Learner view and review view.** H16 opens the module (for review accounts, or for everyone once the Owner's
   dated release is in the row). H09 decides whether drafts are shown, which is H09's form. The guard plays "a
   learner" as an account H16 opens for but H09 does not, which is the state after a release.
6. **Which dataset.** "The dataset" is W1956's pinned licensed dataset (`quran_arabic_gate.dataset()`), not the
   alquran.cloud cache. No dataset is pinned, so the palace shows no Arabic and says why; it fails closed. The guard
   plants a chr()-built made-up dataset by monkeypatch.
7. **The placeholder's SOURCES row has no publisher's page.** `scripts/sources_check.py` refused any current row
   without an https page. I added one rule: a row with `"authored_here": true` names a file in the tree as its page
   (no absolute path, no `..`). The supplied-model row id is `articulation-3d-model`; it is absent, so the label shows.
8. **The "camera" census** bans device camera, microphone and sensor APIs (getUserMedia, mediaDevices,
   DeviceMotion/Orientation, MediaRecorder, SpeechRecognition, AudioContext and similar). three's `PerspectiveCamera`
   is the scene's virtual camera, the brief's "camera stops", and is not a device camera.
9. **The 3D view is opt-in** (a button) wherever WebGL exists; the flat view and the text equivalent are always
   drawn. In jsdom, WebGL is undefined, so the rendered tests cover the no-WebGL path, and a stubbed-WebGL path
   checks that the 3D view appears only on request.
10. **Palace rules.**
    - One palace per learner (a second POST returns the same one), at most 20 ayaat per locus.
    - The religious-data opt-in is required (as W1908's plan import), as is sign-in (409 without it).
    - A child's account is refused.
    - DELETE clears one locus. The palace as a whole is removed only by the learner's delete and the account erasure.
      No entity is deleted.
    - The body is parsed by hand rather than by a pydantic model, so a 422 never echoes the input (Arabic included).
    - The export carries the record and its walk by id only, with no verse text.
11. **The id census.** `locus_id` is only ever the second path parameter, so no route is classed by it. Its CATALOGUE
    entry is registered for completeness, as the brief names it. `palace_id` drives three routes, all driven by the
    new test_w1719_ recipe, which opens H16 for A and B only. The 1719 recipe is moved on purpose, with a dated
    comment.
12. **test_w1723's census** of doors that queue for a scholar is moved on purpose, with a dated comment, to count
    `articulation.py`. Its door refuses a form carrying Arabic.
13. **Not touched:** `QEPReligionHub.tsx`'s heading "Immersive Lab — planned (Phase 4)". It is not in the brief's
    files, and W1919 will add the historical scenes. `QEPFlagshipFeatures.tsx` is untouched too.
14. **Figures.** The brief cites no figure or line number to re-derive. The README figures were re-rendered by
    `readme_figures.py --fix` (api operations 819 → 827, paths 756 → 762).
15. **Two neighbour tests fail on this tree, and on an untouched copy of the base at the same head.** test_w1242_
    ("this guard sets the Owner's switch") and test_w1744_every_free_text_route… ("an ordinary request was not
    composed") are environmental (no in-house model here), not this round's.

## Checks

Every pytest run used a fresh data dir: `DATA_DIR=$R WORKSTATION_DATA_DIR=$R WORKSTATION_UEG_PATH=$R/ueg.json
PROJECTS_DIR=$R/projects AI_DISABLE_LOCAL=1`, one process at a time.

| Command | Result |
|---|---|
| pytest -k test_w1918_ | 1 passed |
| `python .lane/blinds_w1918.py` (6 blinds, -k test_w1918) | all 6 red, each for its own assertion (L1 text equivalent, L2 mediaDevices, L3 unapproved text, L4 Arabic accepted, L4 export KeyError, L5 'score' key) |
| `python .lane/blinds_w1918_vitest.py` (4 frontend blinds) | all 4 red |
| pytest -k "test_w1918_ or test_w1719_ or test_w1716_ or test_w1717_ or test_w1950_ or test_w1956_ or test_w1908_ or test_w1906_ or test_w1905_ or test_w1723_ or test_w1958_ or test_w1951_" | 13 passed |
| pytest -k "test_w1730_ or test_w469_ or test_w749_ or test_w1746_ or test_w1738_ or test_w1696_ or test_w959_ or test_w1143_no_document or test_w499_ or test_w909_ or test_w2000_ or test_w2400_ or test_w2401_ or test_w970_p522 or test_w977_p522 or test_w967 or test_w1772 or test_w868_ or test_w692_ or test_w1819 or test_w1014 or test_w1826 or test_w1971" | 28 passed (test_w1738_ after `page_guard_census.py --write`) |
| pytest: every spine test that reads a file this round touched (266 tests, 4 slices) | 263 passed, 3 failed: test_w1723_ (since fixed and passing, row above), test_w1242_ and test_w1744_every_free_text… (both fail identically on an untouched copy of the base) |
| pytest -k test_w1012_ (known base red) | passes, here and on the base copy |
| `python scripts/followups.py check` | ok (1693 rows, 242 plan items) |
| `python scripts/fix_rule_check.py --guard …::test_w1918_…` | WHOLE |
| `python scripts/literal_outcomes.py` | ok (827 handlers, 90 typed outcomes, all allow-listed) |
| `python scripts/readme_figures.py --check` | ok (after `--fix`) |
| `python -m agentic_core.privacy_facts --check` (no `scripts/privacy_facts.py` in this tree) | ok |
| `python scripts/capability_census.py --check` | ok (1137 capabilities) |
| `python scripts/appearance_census.py --write` | written; outside the tokens: none; no raw hex added |
| `python scripts/page_guard_census.py --write` | written |
| `python scripts/quran_content_scan.py` | ok, no new unclassified Arabic run |
| `python scripts/sources_check.py` | no row problems |
| `npx vitest run src/components/immersive/{Scene,Articulation,MemoryPalace}.test.tsx` (each alone, --no-cache) | 3 + 3 + 3 passed |
| `npx vitest run` on QEPStudio×5, LessonPlayer, TrackPage, OfflinePack (each alone) | all passed (LessonPlayer after its pin was moved on purpose) |
| `npx vitest run --no-cache --no-file-parallelism --maxWorkers=1` (full suite, once) | 265 files, 1371 tests passed |
| `npx tsc --noEmit` | 0 errors |
| `npx vite build` (out of tree) | built |
