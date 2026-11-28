# Privacy exposure runbook

This repository is **public**. Three exposures were found in it on 2026-10-14:
- credentials pasted into archived text (round W729)
- 1,276 files of the Owner's own legal and career papers (round W731)
- 31 files of the Owner's child's school material (round W740)

This page explains how the platform keeps that from happening again. It also says what to do if it does.

## What keeps it out

| Where | What runs | What it does |
|---|---|---|
| Every commit on the Owner's machine | the commit hook, `.githooks/pre-commit` (see "The two hooks" below to turn it on) | refuses the commit when a staged file holds a finding |
| Every push from the Owner's machine | the push hook, `.githooks/pre-push`, which runs `scripts/privacy_check.py --push` (W1680) | refuses the push when what it sends that the remote lacks holds a finding, or when the check cannot run |
| Every pull request (CI) and every local suite run | `test_w732_the_public_tree_holds_no_privacy_exposure` | fails on a finding anywhere in the tracked tree |
| Every push to the host | the host's secret scanning with push protection, on while the repository is public: on the Free plan it covers public repositories only, so it ends when the repository goes private | blocks a provider key at the push |
| Inside the platform | `GET /api/v1/compliance/privacy-exposure` | the same scan, read by the platform itself: findings by path and kind, and what was **not** checked |

The two hooks, the suite and the route use one screen, `agentic_core/privacy_exposure.py`. The push hook and
`integration_tests/test_no_committed_credentials.py` import its key shapes; neither holds a copy that could drift.
It looks for five kinds:

| Kind | Meaning |
|---|---|
| `credential` | a key-shaped value |
| `case_number` | a tribunal case number shape |
| `personal_document` | a document file whose name says it is a personal paper (CV, grievance, settlement, payslip, passport...), or a child's school or care paper (SATs, school report, EHCP, birth certificate...) |
| `private_folder` | anything under a folder kept private |
| `private_marker` | a name or word from the Owner's private marker list |

The marker list lives **outside** the repository:
- `WORKSTATION_PRIVATE_MARKERS`, or by default `~/.workstation/private_markers.txt`
- one marker per line; `#` starts a comment

That way the screen never publishes what it protects. If the list is missing, the screen says that kind was
**not checked**. It never says the tree is clear of names it had no way to look for.

The screen reports the path, the line and the kind. It never reports the matched text.

## The two hooks (W1680)

Git runs the committed hooks in `.githooks/` once a clone points at them. On the Owner's machine, run this once per
clone, in PowerShell, in the clone's folder, after pulling the branch that adds `.githooks/`:

```powershell
git config core.hooksPath .githooks
```

`python scripts/install_privacy_hook.py` sets the same, and keeps an earlier commit hook of the clone running first.
Check it with `git config --get core.hooksPath`: it prints `.githooks`. The setting lives in the clone's own settings
(`.git/config`), so it covers every worktree of that clone, and a fresh clone needs it again. Undo it with
`git config --unset core.hooksPath`. Git for Windows runs the hooks with its own shell.

- `.githooks/pre-commit` is the commit check: `scripts/privacy_check.py --staged`.
- `.githooks/pre-push` runs `scripts/privacy_check.py --push`. It reads what the push sends that the remote lacks:
  the pushed commits not already on the remote's branch, and for a new remote branch every commit on none of the
  remote's branches this clone knows. Every file version in them is screened for all five kinds, so a value added
  and taken out again inside the push is still found, and every path they add is looked at by its name, even where
  the remote already holds the file's content (a file moved or copied under a private folder). It prints the kind,
  path:line and pushed commit, never the value, and refuses the push on a finding (exit 1) or when it cannot run
  (exit 2). A push that only deletes a branch passes.
- On a finding, take the value out of every commit not yet pushed (amend it, or rebase and edit the commit that
  added it): a value removed in a later commit is still sent in the earlier one. Then follow the steps below.
- To see it refuse, in a full clone (not a shallow one): `git init --bare <a temporary folder>\hooktest.git`, then
  `git push <a temporary folder>\hooktest.git HEAD:refs/heads/hooktest`. An address that is not one of the clone's
  remotes is taken to lack everything, so the whole history is read, and the push should be refused on what history
  still holds (the credential block of 2025 and the papers moved out in W731). Delete that folder afterwards, then
  push to the host as usual.

What the push hook does not catch:
- token types and key files outside the ten shapes (the host's own scanning knows many more providers' tokens), or
  whether a key is still live;
- commits made on the host's website or through its API: web edits, and any app or tool that writes files there;
- a push from a clone or a session where `core.hooksPath` is not set, or from a checkout or worktree of a branch
  without `.githooks/` (a branch older than W1680): git then finds no hook there and runs none, without a word;
- `git push --no-verify`, which skips it and leaves no record (a push-protection bypass is recorded);
- text inside compressed or binary files (.zip, .docx...), since the screen reads text, and anything past the first
  32 MB of one file;
- commit and tag messages;
- the Owner's private markers, on a machine without the marker list (the output says NOT CHECKED);
- history already on the host, such as the 2025 block: that is `--history`'s job.

## If a finding appears

1. **Stop.** Do not push. If the finding is already on the public host, treat it as already copied by others.
2. **See it.** Run `python scripts/privacy_check.py` (the whole tree) or open the platform route.
3. **A credential:**
   - Revoke or rotate it at its provider first. Only the Owner can, or someone acting on their yes for that one key.
   - Then replace the value with a marker.
   - Redacting the file alone does not make a published key safe.
4. **Private papers:**
   - Run `python scripts/move_to_private_store.py --dest <a private folder outside the repo> <paths>`. It does a dry run first.
   - Add `--apply` once the count is right. Every file is copied and proven byte-identical by hash before it leaves the repo, and a manifest is written beside the copies.
   - In the same commit, add the folders to `.gitignore` and to `PRIVATE_FOLDERS`.
5. **A false positive:**
   - Allow it by exact path and kind, with a reason, in `config/privacy_allow.json`.
   - Never widen a pattern to make a finding go away.
6. **History:**
   - The steps above remove the material from the tree. Git history still holds it.
   - Rewriting history, or making the repository private, is the **Owner's decision**, and it is never taken automatically.
   - Rewriting history changes every commit id and needs every clone re-made. Making the repository private changes the cost of CI.
   - `python scripts/privacy_check.py --history` reads every blob in history for credentials and changes nothing (no commit, ref or file); on a shallow clone it names the boundary commits it stopped at and is never a pass, and it covers only the refs the clone holds, so the full run is made on a mirror clone (`git clone --mirror`, which also fetches the host's pull request heads) on the Owner's machine; a commit orphaned on the host is the host's own secret scanning's. A finding FU-1837 already covers is recorded under that row, and a known non-credential is allowed by commit, path, kind and line, with a reason, in `config/privacy_history_allow.json`.
7. **Record it.** Open a register row with `scripts/followups.py` naming the kind and the paths, never the matched text.
