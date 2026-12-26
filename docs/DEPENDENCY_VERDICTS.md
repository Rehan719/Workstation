# Dependency verdicts — FU-283 (W628)

FU-283 measured 25 of the 43 direct dependencies in `pyproject.toml` as imported by no `.py` under
`agentic_core`, `integration_tests` or `scripts`. It required a verdict for each before anything is removed:
**reached without an import** (name the mechanism), **held for a named plan item**, or **removable**.

How each was checked (2026-10-07, HEAD after W627):

- Every file outside `node_modules`, `.git`, `data/` and `docs/` that names the distribution was listed.
- Substring false positives were discarded (`shap` in "shape", `ray` in "array").
- `_archive/` holds retired code that nothing imports. A dependency named only there and in the lock files is
  used by nothing live.

Owner ruling 2026-10-07b: the REMOVABLE ones may be removed, in a separate commit after these verdicts.

| Distribution | Verdict | Basis |
|---|---|---|
| sqlalchemy | REMOVABLE, ruled 2026-10-12 (P4.4 deferred) and removed (W1147) | Was held for P4.4's migration dry-run; `config/database.py`, which built on sqlmodel over it, was imported by nothing and moved to `_archive/config/` (W897). Only sqlmodel required it |
| sqlmodel | REMOVABLE, ruled 2026-10-12 (P4.4 deferred) and removed (W1147) | Was imported only by `config/database.py`, which nothing imported and W897 moved to `_archive/config/`; the store layer for P4.4, which the Owner deferred |
| psycopg2-binary | REMOVABLE, ruled 2026-10-12 (P4.4 deferred) and removed (W1147) | A driver loaded by database URL, never imported; nothing live reads a database URL |
| streamlit | REMOVABLE, ruled 2026-11-19 (FU-1174) and removed (W1141) | Was REACHED through `src/dashboard/app.py`, which W896 moved aside with the devcontainer's launch. Nothing live imports it, and nothing in the lock requires it |
| pandas | REMOVABLE as a DIRECT dependency, ruled 2026-11-19 (FU-1174) and removed as one (W1141) | Was REACHED through the same dashboard. Nothing live imports it. camel-tools and mesa require it, so it stays installed |
| plotly | REMOVABLE, ruled 2026-11-19 (FU-1174) and removed (W1141) | Was REACHED through the same dashboard. Nothing live imports it, and nothing in the lock requires it |
| redis | REMOVABLE | Only `_archive/` and an unrelated comment in `agentic_core/api/method.py`; no `redis://` URL anywhere live |
| langchain | REMOVABLE | Named only in `_archive/` notes and the lock files |
| langchain-community | REMOVABLE | Named only in the dependency files |
| prefect | REMOVABLE | `_archive/` notes only |
| transformers | REMOVABLE | `_archive/` only |
| shap | REMOVABLE | Live hits are the word "shape"; real use only in `_archive/` |
| PyJWT | REMOVABLE as a DIRECT dependency | Auth uses `python-jose`; pyjwt may remain as another package's transitive dependency |
| seaborn | REMOVABLE | `_archive/` notes only |
| scikit-learn | REMOVABLE | `_archive/` only |
| pyro-ppl | REMOVABLE | Named only in the dependency files |
| ray | REMOVABLE | Live hits are the word "array"; real use only in `_archive/` |
| celery | REMOVABLE | `_archive/` only |
| web3 | REMOVABLE | `_archive/` only |
| z3-solver | REMOVABLE | `_archive/` notes only |
| sympy | REMOVABLE as a DIRECT dependency | `_archive/` only (it may remain as a transitive dependency) |
| qiskit | REMOVABLE | `_archive/` only |
| pennylane | REMOVABLE | `_archive/` only |
| oqs | REMOVABLE | `_archive/` only |
| firebase-admin | REMOVABLE | `_archive/` only |

**Still undecidable, and not counted:**

- POT is not installed in the measuring environment.
- autogen's `top_level.txt` is empty, so the instrument cannot read its module names.

Both need a check on a machine where they are installed.

**How the removal is done.** The REMOVABLE rows are removed from `pyproject.toml`. `poetry lock` regenerates the
lock, and `requirements.txt` is re-exported from it with the repository's tooling, never by hand. That happens in
its own commit, with the full suite and CI run against it. If the lock cannot be regenerated, nothing is removed
and the reason is recorded here.

## W628b reverted — the removal failed CI's fresh install (2026-10-07)

CI on 978a0af, a fresh install from the new `requirements.txt`, went red on two tests. That is the case this
separate commit existed to catch, so it was reverted alone. The verdict table above stands, with one
correction: **firebase-admin is NOT archive-only**.

1. `test_w575_p24_the_scatter_closes_on_each_row_it_reproduced` raised `ModuleNotFoundError: firebase_admin`.
   Live code reaches it by a path the import scan did not see: a dynamic import, or archived code that the
   test loads.
2. `test_w506_p27_the_platform_boots_with_torch_absent` failed inside scipy. The test sets
   `sys.modules['torch'] = None`, and scipy's array-API helper then reads `.Tensor` off `None`. With the old set
   installed, the boot never reached that scipy path. One of the removed packages was altering the import route,
   and which one is not yet established.

**Next attempt, for the local session.** Remove in two halves, and run the full suite on a FRESH venv built only
from the new `requirements.txt` before pushing. Hold firebase-admin back until whatever reaches it is found. Then
bisect the torch-absent boot failure across the remaining removals.

## W783 (FU-890) — firebase-admin has no live importer again (2026-11-10)

The live path W628b found to firebase-admin was the capital-fund package: four of its modules opened
`firebase_admin.firestore` at import. That package was archived in W673 (`_archive/products/capital_fund`), and a
whole-tree search outside `_archive/` now finds firebase-admin only in the dependency files, the docs and this
register's own test. The REMOVABLE verdict therefore holds without the W628b correction. **It was not removed
here**: removal rides FU-283's retry plan above (in halves, on a fresh venv built only from the new
`requirements.txt`, in its own commit), because the torch-absent boot failure W628b met is not yet bisected.

## W906 (FU-607) — the three dependency files come from one source (2026-11-13)

Measured line by line before this round, the three files had not come from one source since at least W555, the
last time the lock and `requirements.txt` were written:

- `poetry.lock`'s content hash did not match `pyproject.toml`. `anthropic` was declared and not locked, and `POT`
  was locked although W637 had removed it from the declarations.
- `requirements.txt` held three lines no export writes: `anthropic>=0.109.0`, `python-jose[cryptography]>=3.3.0`
  and `passlib[bcrypt]>=1.7.4`. Being unpinned, they installed whatever was newest. This machine's venv had
  anthropic 2.6.0, and an install made today resolves 2.8.0.
- Six pins were in no lock: fpdf2, openpyxl, pypdf, python-docx, python-pptx and torchsde.

No pin that was in both files disagreed.

What changed: the nine packages live code needs are declared in `pyproject.toml`, with python-multipart, which
W628b found was installed only because another package required it. fpdf2 and pypdf are held at the versions CI
installed (2.8.7 and 6.19.0); their newer releases are a change of their own. The lock was made by `poetry lock`,
which keeps every package already locked at its version, and `requirements.txt` was exported from it. Every
version CI installed before this round is the version it installs after it. anthropic, python-jose and passlib,
and the packages they and the document libraries bring, are now pinned at what an unpinned install resolved
today. The note that Stripe is deliberately left out moved into `pyproject.toml`, because an export carries no
comment.

**How to change a dependency from now on.** Edit `pyproject.toml`, then run:

```
poetry lock
poetry export -f requirements.txt --without-hashes -o requirements.txt
```

`poetry export` is a plugin (`poetry self add poetry-plugin-export`). `test_w906` fails when `pyproject.toml` is
changed without re-locking, when `requirements.txt` holds a line the export does not write, or when a pin differs
from the lock. FU-604's removal retry uses the same two commands, then a fresh venv built only from the new
`requirements.txt`.

## W907 (FU-604) — the nineteen REMOVABLE dependencies are removed (2026-11-13)

The Owner's ruling of 2026-10-07b allowed the REMOVABLE rows above to be removed. W628b did it once and was
reverted (above). This round carries out the retry plan:

- **firebase-admin.** What reached it was the capital-fund package, archived in W673. W783 found no live importer
  since, and this round's scan of `agentic_core`, `scripts` and `integration_tests` (outside `_archive/`) finds no
  import or availability probe of any of the nineteen.
- **A fresh venv.** It is built only from the new `requirements.txt`, plus pytest and pytest-xdist, which CI
  installs beside it. Each pinned distribution is hard-linked from an installed venv at its pinned version, so
  nothing else is present and nothing is downloaded (`pin_venv.py`, kept with the session's round tools). Both
  tests W628b failed pass in it: the firebase-admin import and the torch-absent boot. Then the full suite ran in
  it before this round's own suite.
- **Halves.** The plan said to remove the nineteen in two halves so that a failure would point at a half. A
  fresh-venv run of the whole suite now reproduces CI's install locally, so they were removed in one commit.

`pyproject.toml` no longer declares them. The lock was made again and `requirements.txt` exported from it: 306 pins
became 188. Three of the nineteen stay pinned because packages kept here require them: sympy (torch, onnxruntime),
scikit-learn and transformers. They are no longer declared, and nothing live imports them. `test_w907` fails if any
of the nineteen is declared again or imported by live code, or if one of them stays pinned with nothing that
requires it.

Not decided here, and not part of the ruling: the rows marked REACHED without a scanned import named
`src/dashboard/app.py`. W896 moved `src/` aside, so those three (streamlit, pandas, plotly) need a fresh verdict.

## W908 — a fresh verdict for streamlit, pandas and plotly (2026-11-13)

All three were REACHED without a scanned import: `src/dashboard/app.py` imported them, and the devcontainer launched
it with `streamlit run`. W896 moved `src/` aside and removed that launch. Measured again: nothing live imports or
probes any of the three. In the lock, nothing requires streamlit or plotly, and camel-tools and mesa require pandas.
Their rows above now say REMOVABLE, not ruled.

The ruling of 2026-10-07b covered the rows that were REMOVABLE then. These three were REACHED then, so their removal
is the Owner's call, asked by an OWNER DECISION row that W908 added. **Recommended: remove them.** That means
streamlit and plotly, pandas as a direct declaration (camel-tools and mesa keep it installed), and the devcontainer's
`pip3 install --user streamlit`. Remove them with the two commands above, after a full suite in a fresh venv, as
W907 did. A trial lock shows 13 pins leaving `requirements.txt` (188 become 175): streamlit, plotly, and eleven
packages that only streamlit brings (altair, blinker, gitdb, gitpython, narwhals, pyarrow, pydeck, smmap, toml,
tornado, watchdog). Nothing live imports any of them. `test_w908` holds the verdict until the Owner rules: none
of the fourteen is imported by live code, the devcontainer launches no dashboard, and the three stay declared.

## W1141 (FU-1277) — streamlit, plotly and pandas's direct declaration are removed (2026-11-20)

The Owner ruled on 2026-11-19 (FU-1174) that the three go, as W908 recommended. `pyproject.toml` no longer
declares them, and the devcontainer no longer runs `pip3 install --user streamlit`. The lock was made again with
`poetry lock`, and `requirements.txt` exported from it: 188 pins became 175. streamlit and plotly left, and with
them the eleven packages only streamlit brought (altair, blinker, gitdb, gitpython, narwhals, pyarrow, pydeck,
smmap, toml, tornado, watchdog). Every other pin is unchanged, at the same version. pandas stays pinned, as
camel-tools and mesa require it, and is no longer declared. The full suite ran in a fresh venv built only from
the new `requirements.txt`, plus pytest and pytest-xdist, which CI installs beside it, as W907's did, before the
round's own suite. `test_w1141` fails if any of the three is declared again, if one of the thirteen is pinned
again, or if pandas stays pinned with nothing that requires it.

## W1147 (FU-284) — the three database packages held for P4.4 are removed (2026-11-20)

FU-283 held sqlalchemy, sqlmodel and psycopg2-binary for P4.4, managed Postgres, because `config/database.py`
imported sqlmodel. The Owner deferred P4.4 on 2026-10-12 and recorded it as a boundary until a measured need
exists, ruling that the database dependencies nothing imports are removed. W897 found `config/database.py`
imported by nothing and moved it to `_archive/config/`. Measured again on 2026-11-20: no live module imports or
probes any of the three, or greenlet, which only sqlalchemy brings, and nothing live reads a database URL.
`pyproject.toml` no longer declares them. The lock was made again with `poetry lock`, and `requirements.txt`
exported from it: 175 pins became 171 (the three, and greenlet). Every other pin is unchanged, at the same
version. The full suite ran in a fresh venv built only from the new `requirements.txt`, plus pytest and
pytest-xdist, before the round's own suite. `test_w1147` fails if any of the four is declared or pinned again,
if live code imports one, or if live code reads a database URL while P4.4 stays deferred. No row of this
table is held for a plan item any longer.


## W3423 (FU-2500, FU-2501, FU-2406) — autogen and camel-tools are removed (2026-12-23)

OD-O7 (the Owner's ruling of 2026-12-11, decision G3) removes the declared packages nothing uses; chromadb left in
W3404. The lockfile has been frozen since 12 Dec, and the Owner's word of 23 Dec 2026 ("yes, unfreeze the lockfile")
opened it for merged round G91 only. Measured on 2026-12-23: no live module imports or probes autogen, ag2 or
camel-tools (git grep over agentic_core, scripts, products, the tests, the Dockerfile and CI; only `_archive/` and a
listed name in `tools/discovery_engine.py`). `pyproject.toml` no longer declares them. `poetry lock` (Poetry 2.4.3)
dropped 28 packages that only they brought: ag2, autogen, cachetools, camel-kenlm, camel-tools, dill, diskcache,
docker, docopt, editdistance, emoji, future, hf-xet, huggingface-hub, joblib, muddler, pyrsistent, pywin32,
requests, safetensors, scikit-learn, tabulate, termcolor, threadpoolctl, tiktoken, tokenizers, transformers and
urllib3. Three more that only they brought are used, so they are declared at the versions the lock already held:
python-dotenv 1.2.2 (`agentic_core/app_mvp.py` loads the .env; the preview and `scripts/demo_backend.py` read it),
regex 2026.2.28 (`agentic_core/science/hazard.py`'s timed matcher) and charset-normalizer 3.4.6
(`agentic_core/migration/sources/files.py`). No kept package moved and none was added: 147 locked packages became
119, and `requirements.txt`, exported with `poetry export -f requirements.txt --without-hashes` (CRLF kept), went
from 134 pins to 106. pandas stays pinned (mesa requires it); sympy stays (torch requires it). The suite ran in a
fresh venv built only from the new `requirements.txt`'s floor (the Dockerfile's filter, `--no-deps`), plus pytest
and pytest-xdist, as CI installs it. `test_g91_lock_round` fails if any of the 28 is locked or pinned again, if live
code imports one, or if any lock file changes again without the Owner's new word: the freeze is in force again.

## G134 (FU-3138; FU-3102's four packages) — four security updates (2026-12-25)

G126's review of FU-3102 traced which of the Python advisories reach the running product's call paths. The Owner's
word of 25 Dec 2026 ("i want to go with your recommendations") allowed one lock change: the four packages whose
advisories reach live code paths move to fixed releases, and nothing else in the lock changes. `pyproject.toml`
declares python-multipart 0.0.31, pypdf 7.2.0 and cryptography 50.0.0, and the lock holds starlette 1.3.1 (FastAPI's
requirement, not declared: a new declaration is a library promotion, P15.23); `poetry lock` (Poetry 2.4.3, every other locked version kept) wrote the lock and `requirements.txt` was
exported with `poetry export -f requirements.txt --without-hashes` (CRLF kept). cryptography goes to 50.0.0, not the
49.0.0 first named: 49.0.0 is in the range of PYSEC-2026-3552 (PKCS#7 decryption, introduced in 44.0.0, fixed in
50.0.0). FastAPI 0.129.2 to 0.133.1 is the one knock-on: every FastAPI before 0.133.0 requires starlette below 1.0, and
0.133.x adds no dependency. Nothing else moved: 119 locked packages and 106 pins before and after, the rest
byte-equal. pip-audit 2.10.1 (`-s pypi`, the image's floor of 85 packages) on 2026-12-25: 157 advisories in 18
packages before, 36 of them in the four; none in the four or in FastAPI after, and 121 remain in 14 other packages
(FU-3102, the Owner's). The suite ran in a fresh venv built only from the new floor (the Dockerfile's filter,
`--no-deps`), plus pytest and pytest-xdist, as CI installs it. `test_g134_security_four` holds the four at their fixed
releases and the rest of the lock unmoved, and the freeze is in force again (`test_g91_lock_round` L4).

## G137a (FU-3102's remainder) — the release-image packages with a fixed version (2026-12-25)

The Owner's word of 25 Dec 2026 ("follow recommendations") allowed one more lock change: each release-image package
that a local scan names with a fixed version moves to the lowest release that fixes every advisory named for it, and a
package with none gets a row. pip-audit 2.10.1 (`-s pypi --no-deps`, the image's floor: `requirements.txt` through the
Dockerfile's filter, markers read for CPython 3.12 on Linux x86_64) on 2026-12-25: 121 advisories in 14 packages
before, 5 in 4 after. Moved: anyio 4.13.0 to 4.14.2, certifi 2026.2.25 to 2026.10.18, filelock 3.25.2 to 4.3.0,
fpdf2 2.8.7 to 2.8.8 (the one declaration that changed), fsspec 2026.2.0 to 2026.6.0, httpx2 2.3.0 to 2.12.0 with
httpcore2 2.3.0 to 2.12.0 and idna 3.11 to 3.18 (httpx2 2.12.0's own requirements), opentelemetry-api 1.40.0 to 1.45.2,
pillow 12.1.1 to 13.0.0 and pyasn1 0.6.3 to 0.6.5. Two are major steps because no release of the old major fixes them:
filelock (4.0.0 changes only SoftReadWriteLock's on-disk protocol; nothing in the product imports filelock) and pillow
(12.3.0 still carries 59; 13.0.0 drops Python 3.10 and removes I-mode PNG clipping, Image.fromarray's type-changing
mode, Image.get_child_images, Image._show, ImageCms product_name/info and ExifTags.IFD.Makernote, none of which the
product uses: it draws with Image, ImageDraw and ImageFont). importlib-metadata and zipp leave the lock (opentelemetry-api
1.45.2 no longer requires them); httpx2-jsfetch enters it under an Emscripten-only marker and is installed nowhere;
truststore keeps 0.10.5 with httpx2's marker. Each lock-only move was written by `poetry lock` (Poetry 2.4.3) with the
release named for one run, then the names taken out and `poetry lock` run again (every locked version kept), so nothing
new is declared (P15.23); `requirements.txt` exported with `poetry export -f requirements.txt --without-hashes` (CRLF
kept). Not moved: setuptools 81.0.0 (84.1.0 fixes its two, but torch 2.11.0, outside the image, requires it below 82),
and ecdsa 0.19.2, python-jose 3.5.0 and one of pillow 13.0.0's, which have no fixed release: FU-3424..FU-3427, each
measured not reached. The scan is `docs/DEPENDENCY_AUDIT.json`'s `python_local_scan` (a local scan, not the Owner's
record), the one source of the audit's local-scan table and the release list's item. The suite ran in a fresh venv built
only from the new hashed floor (`pip --require-hashes --no-deps --only-binary :all:`), plus pytest and pytest-xdist.
`test_g137a_security_rest` holds the eleven and the rest of the lock unmoved, and the freeze is in force again.
