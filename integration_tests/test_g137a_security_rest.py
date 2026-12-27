"""G137a (W3486; merged round): FU-3102's remainder, on the Owner's word of 25 Dec 2026,
"follow recommendations" (the recommendation: "approve a lock update for the release-image packages that have a fixed
version, done the same way as the four approved on 24 December, each tested by CI; packages with no fix get a row
each").

Held here (tracked files; the R6 leg also reads the running interpreter, which CI installs from the hashed floor):
  R1  THE ELEVEN: each release-image package a local pip-audit named with a fixed version is locked and pinned at the
      lowest release that fixes every advisory named for it (two major steps, filelock and pillow, where no minor
      fixes them); fpdf2 is the one declaration that moved;
  R2  THE KNOCK-ONS AND NOTHING ELSE: httpcore2 2.12.0 and idna 3.18 are httpx2 2.12.0's own requirements;
      importlib-metadata and zipp left the lock (opentelemetry-api 1.45.2 no longer requires them); httpx2-jsfetch is
      locked for Emscripten only and is in no image; torch and setuptools (held below 82 by torch) did not move; G134's
      five did not move; every other entry is as G134 left it;
  R3  ONE SOURCE (G136a's rule): docs/DEPENDENCY_AUDIT.json's python_local_scan (a local scan, not the Owner's record)
      is what the audit's local-scan table and the release list's item say, rendered by scripts/dependency_audit.py;
      a stale table, item or lock is red in --check and in the touch census;
  R4  A ROW EACH: the four packages left with advisories (three with no fixed release, setuptools held back by torch)
      each have an open Owner-gated row naming the advisory ids and why it stays; FU-3102 stays open;
  R5  THE FREEZE AGAIN: the lock files re-pinned on purpose naming the word, and the hashed CI floor remade;
  R6  WHAT RUNS: an interpreter that has the eleven installed has the lock's versions.
"""
from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import re
import sys
import tomllib
from importlib import metadata

import pytest
from packaging.version import Version

ROOT = pathlib.Path(__file__).resolve().parents[1]
SAID = "follow recommendations"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "integration_tests"))

#  pip-audit 2.10.1, `-s pypi --no-deps`, on the image's floor, 25 Dec 2026: package -> (the version the lock held, the
#  version locked now, the advisories named for the old version, the lowest release clear of all of them)
ELEVEN = {
    "anyio": ("4.13.0", "4.14.2", 2, "4.14.2"),
    "certifi": ("2026.2.25", "2026.10.18", 1, "2026.10.18"),
    "filelock": ("3.25.2", "4.3.0", 36, "4.3.0"),          # major: no 3.x release fixes them
    "fpdf2": ("2.8.7", "2.8.8", 2, "2.8.8"),
    "fsspec": ("2026.2.0", "2026.6.0", 1, "2026.6.0"),
    "httpcore2": ("2.3.0", "2.12.0", 1, "2.10.0"),          # 2.12.0: httpx2 2.12.0 requires it exactly
    "httpx2": ("2.3.0", "2.12.0", 3, "2.12.0"),
    "idna": ("3.11", "3.18", 1, "3.15"),                    # 3.18: httpx2 2.12.0 requires idna>=3.18
    "opentelemetry-api": ("1.40.0", "1.45.2", 2, "1.45.2"),
    "pillow": ("12.1.1", "13.0.0", 61, "13.0.0"),          # major: 12.3.0 still carries 59; one has no fix (FU-3426)
    "pyasn1": ("0.6.3", "0.6.5", 7, "0.6.5"),
}
LEFT = {"ecdsa": ("0.19.2", "FU-3424", ["PYSEC-2026-1325"]),
        "python-jose": ("3.5.0", "FU-3425", ["PYSEC-2026-4298"]),
        "pillow": ("13.0.0", "FU-3426", ["CVE-2026-137940"]),
        "setuptools": ("81.0.0", "FU-3427", ["GHSA-xmj3-9gf7-h52w", "PYSEC-2026-3447"])}
GONE, ADDED = ("importlib-metadata", "zipp"), "httpx2-jsfetch"
G134 = {"starlette": "1.3.1", "python-multipart": "0.0.31", "pypdf": "7.2.0", "cryptography": "50.0.0",
        "fastapi": "0.133.1"}
UNMOVED_OUTSIDE = {"torch": "2.11.0", "setuptools": "81.0.0"}
MARKER_ONLY = {"truststore": "0.10.5"}      # its version kept; httpx2 2.12.0 requires it off Emscripten only
MOVED = set(ELEVEN) | set(GONE) | {ADDED} | set(G134) | set(MARKER_ONLY)
#  every other lock entry and pin, byte-equal (as data) to what G134 left: the digests of the entries MOVED does not name
LOCK_REST_SHA = "424247e6e7b1b46636436a40468c2b50cb90d87aa3f7ed6aa59d35a749fa957a"
PINS_REST_SHA = "f71234a99dc2f9fa799ff9fca3e009381c8bcc39fb45ffbfb46f920f69d664d3"
LOCKED_COUNT, PINNED_COUNT = 118, 105


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _read(rel: str, root: pathlib.Path = ROOT) -> str:
    return (root / rel).read_text(encoding="utf-8")


def _lock(root: pathlib.Path = ROOT) -> list:
    return tomllib.loads(_read("poetry.lock", root))["package"]


def _pins(root: pathlib.Path = ROOT) -> dict:
    out = {}
    for ln in _read("requirements.txt", root).splitlines():
        if "==" in ln:
            n, v = ln.split("==", 1)
            out[_norm(n)] = v.split(";", 1)[0].strip()
    return out


def lock_rest_sha(root: pathlib.Path = ROOT) -> str:
    rest = [p for p in _lock(root) if _norm(p["name"]) not in MOVED]
    return hashlib.sha256(json.dumps(rest, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def pins_rest_sha(root: pathlib.Path = ROOT) -> str:
    text = (root / "requirements.txt").read_bytes().decode("utf-8").replace("\r\n", "\n")
    rest = [ln for ln in text.splitlines() if _norm(ln.split("==", 1)[0]) not in MOVED]
    return hashlib.sha256("\n".join(rest).encode("utf-8")).hexdigest()


def eleven_faults(root: pathlib.Path = ROOT) -> list:
    locked = {_norm(p["name"]): p["version"] for p in _lock(root)}
    pins = _pins(root)
    out = []
    for name, (old, new, _n, lowest) in ELEVEN.items():
        if (locked.get(name), pins.get(name)) != (new, new):
            out.append(f"{name} is not locked and pinned at {new}: {locked.get(name)}, {pins.get(name)}")
        elif Version(new) < Version(lowest) or Version(new) <= Version(old):
            out.append(f"{name} {new} is below the lowest release clear of its advisories ({lowest})")
    return out


# ── R1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g137a_r1_the_eleven_are_locked_and_pinned_at_the_lowest_fixed_release():
    assert eleven_faults() == [], eleven_faults()
    declared = {_norm(k): v for k, v in
                tomllib.loads(_read("pyproject.toml"))["tool"]["poetry"]["dependencies"].items()}
    assert declared["fpdf2"] == "2.8.8"
    #  the rest stay undeclared: each is a dependant's requirement, held by the lock (a declaration is P15.23's)
    assert not (set(ELEVEN) - {"fpdf2"}) & set(declared), sorted((set(ELEVEN) - {"fpdf2"}) & set(declared))
    #  the smallest step: a major step only where the dated scan found no release of the old major clear of them
    majors = sorted(n for n, (o, v, _c, _l) in ELEVEN.items() if Version(v).major != Version(o).major)
    assert majors == ["filelock", "pillow"], majors


def test_g137a_r1_a_lock_with_one_of_the_eleven_back_at_its_old_release_is_red(tmp_path):
    for f in ("poetry.lock", "requirements.txt"):
        (tmp_path / f).write_bytes((ROOT / f).read_bytes())
    assert eleven_faults(tmp_path) == []
    req = (tmp_path / "requirements.txt").read_bytes()
    (tmp_path / "requirements.txt").write_bytes(req.replace(b"pillow==13.0.0 ", b"pillow==12.1.1 "))
    assert [f for f in eleven_faults(tmp_path) if f.startswith("pillow ")], eleven_faults(tmp_path)


# ── R2 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g137a_r2_the_knock_ons_are_the_new_releases_own_and_nothing_else_moved():
    lock = {_norm(p["name"]): p for p in _lock()}
    pins = _pins()
    hx = lock["httpx2"]["dependencies"]
    assert "2.12.0" in str(hx["httpcore2"]) and ">=3.18" in str(hx["idna"]), hx
    for n in GONE:
        assert n not in lock and n not in pins, f"{n} is locked again"
    #  httpx2-jsfetch is locked for Emscripten only: no image, no CI floor installs it
    assert "emscripten" in lock[ADDED]["markers"], lock[ADDED]["markers"]
    from test_g102_heavy_ci import floor_requirements_text
    assert f"\n{ADDED}==" not in floor_requirements_text()
    #  outside the image nothing moved (torch holds setuptools below 82), and G134's five are as G134 left them
    for n, v in {**UNMOVED_OUTSIDE, **G134, **MARKER_ONLY}.items():
        assert lock[n]["version"] == v == pins[n], (n, lock[n]["version"], pins.get(n))
    assert lock["torch"]["dependencies"]["setuptools"] == "<82"
    assert "emscripten" in lock["truststore"]["markers"], lock["truststore"]
    assert len(lock) == LOCKED_COUNT and len(pins) == PINNED_COUNT, (len(lock), len(pins))
    assert lock_rest_sha() == LOCK_REST_SHA, "a lock entry other than the ones this change moved has changed"
    assert pins_rest_sha() == PINS_REST_SHA, "a requirements pin other than the ones this change moved has changed"
    assert all(lock[n]["version"] == v for n, v in pins.items())
    assert (ROOT / "requirements.txt").read_bytes().count(b"\r\n") == len(pins)


# ── R3 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _record() -> dict:
    return json.loads(_read("docs/DEPENDENCY_AUDIT.json"))


def test_g137a_r3_the_table_and_the_release_item_read_the_one_local_scan():
    import dependency_audit as da
    import touch_census as tc
    rec = _record()
    scan = rec[da.LOCAL_SCAN]
    #  CHANGED ON PURPOSE (W3486, landing): the Owner wrote the Python record on 25 Dec 2026, on the lock before this
    #  round, so it stands untouched beside the scan and --check says it is not this lock's until the Owner runs it again
    stale = da.python_problems(rec, da.py_lock(ROOT / "poetry.lock"))
    if rec["python"]["audited_on"] == "2026-12-25":
        assert stale and "poetry.lock is not the one the record audited" in stale[0], stale[:1]
    assert scan["scanned_on"] == "2026-12-25" and SAID in scan["owner_word"] and "NOT THE OWNER'S RECORD" in scan["about"]
    assert scan["counts"] == {"before": {"advisories": 121, "packages": 14}, "after": {"advisories": 5, "packages": 4}}
    by = {e["package"]: e for e in scan["packages"]}
    for n, (old, new, count, _l) in ELEVEN.items():
        assert (by[n]["before"], by[n]["after"], by[n]["advisories_before"]) == (old, new, count), n
    for n, (ver, row, ids) in LEFT.items():
        assert (by[n]["after"], by[n]["row"], sorted(by[n]["advisories_after"])) == (ver, row, sorted(ids)), n
    md = _read(da.MD)
    bpr = json.loads(_read(da.RELEASE_LIST))
    assert da.local_scan_problems(rec, md, bpr, da.py_lock(ROOT / "poetry.lock")) == []
    assert da.main(["--check"]) == (1 if stale else 0)
    item = next(i for i in bpr["items"] if i["what"] == da.SCAN_ITEM)
    assert item["status"] == "open" and item["hold_ids"] == [] and item["kind"] == "supply_chain"
    assert sorted(item["advisories"]) == sorted(i for _v, _r, ids in LEFT.values() for i in ids)
    assert tc.findings(bpr) == []


def test_g137a_r3_a_stale_table_item_or_lock_is_red(tmp_path):
    import dependency_audit as da
    import touch_census as tc
    rec = _record()
    md = _read(da.MD)
    bpr = json.loads(_read(da.RELEASE_LIST))
    pk = da.py_lock(ROOT / "poetry.lock")
    stale = copy.deepcopy(bpr)
    next(i for i in stale["items"] if i["what"] == da.SCAN_ITEM)["fix"] = "nothing left"
    assert [p for p in da.local_scan_problems(rec, md, stale, pk) if "words" in p]
    assert [f for f in tc.findings(stale) if f["what"] == da.SCAN_ITEM]
    assert [p for p in da.local_scan_problems(rec, md.replace("| pyasn1 | 0.6.3 | 0.6.5 |", "| pyasn1 | 0.6.3 | 0.6.4 |"),
                                              bpr, pk) if "table" in p]
    moved = [dict(p, version="12.1.1") if p["name"] == "pillow" else p for p in pk]
    assert [p for p in da.local_scan_problems(rec, md, bpr, moved) if p.startswith("pillow:")]
    gone = copy.deepcopy(bpr)
    gone["items"] = [i for i in gone["items"] if i["what"] != da.SCAN_ITEM]
    p = tmp_path / "bpr.json"
    p.write_text(json.dumps(gone), encoding="utf-8")
    assert da.main(["--check", "--bpr", str(p)]) == 1


# ── R4 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g137a_r4_each_package_left_open_has_its_row_and_fu3102_stays_open():
    reg = {r["id"]: r for r in json.loads(_read("docs/FOLLOWUPS.json"))["items"]}
    for n, (ver, row, ids) in LEFT.items():
        r = reg[row]
        assert r["status"] == "open" and r["owner_gated"] is True and r["slot"] == "OWNER", row
        assert f"{n} {ver}" in r["title"] and all(i in r["why"] for i in ids) and "Why it stays" in r["why"], row
        assert "measured" in r["why"] and SAID in r["why"], row
    assert "no fixed release" in reg["FU-3424"]["title"] and "torch" in reg["FU-3427"]["title"]
    fu = reg["FU-3102"]
    assert fu["status"] == "open" and "G137a" in fu["note"] and "121 advisories in 14 packages before, 5 in 4 after" \
        in fu["note"], fu["note"][-400:]


# ── R5 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g137a_r5_the_lock_is_frozen_again_naming_the_word_and_the_floor_is_the_new_locks():
    import test_g91_lock_round as g91
    from test_g60_heavy_tools import _lock_unchanged
    from test_g102_heavy_ci import floor_requirements_text
    assert g91.frozen_faults() == [] and _lock_unchanged() == []
    for rel in ("integration_tests/test_g91_lock_round.py", "integration_tests/test_g60_heavy_tools.py",
                "integration_tests/test_g134_security_four.py"):
        src = _read(rel)
        note = src[src.index("#  CHANGED ON PURPOSE (G137a, 25 Dec 2026)"):]
        assert SAID in note[:900], rel
    floor = _read(".github/heavy/floor.requirements.txt")
    assert floor == floor_requirements_text()
    for name, (old, new, _c, _l) in ELEVEN.items():
        assert f"\n{name}=={new} \\\n" in floor and f"\n{name}=={old} " not in floor, name
    census = json.loads(_read("docs/CAPABILITY_CENSUS.json"))
    assert census["supply_chain"]["sbom"]["locks"]["poetry.lock"] == g91.FROZEN["poetry.lock"]
    rows = {e["id"]: e for e in census["capabilities"]}
    for name, (_o, new, _c, _l) in ELEVEN.items():
        assert rows[f"library:pypi:{name}"]["what"] == f"{name} (pypi), {new}", rows[f"library:pypi:{name}"]["what"]


# ── R6 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("dist", sorted(ELEVEN))
def test_g137a_r6_the_installed_release_is_the_locked_one(dist):
    try:
        got = metadata.version(dist)
    except metadata.PackageNotFoundError:
        pytest.skip(f"{dist} is not installed in this interpreter")
    want = {_norm(p["name"]): p["version"] for p in _lock()}[dist]
    assert got == want, (f"{dist} {got} is installed but the lock holds {want}: the environment is stale; install "
                         "requirements.txt's floor again")


# ── W3486 (landing) ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_w3486_a_moved_packages_licence_is_read_here_marked_so_and_never_lent_from_the_old_version(tmp_path):
    """The Owner's record read a licence for each old version; the eleven's new versions are read from the installed
    package's own metadata, apart from the Owner's record and saying so; the Owner's next run replaces them."""
    import capability_census as cc
    import dependency_audit as da
    rec, pk = _record(), da.py_lock(ROOT / "poetry.lock")
    here = (rec.get(da.LICENCES_HERE) or {}).get("licences") or {}
    owner = rec["python"]["licences"]
    rows = {r["id"]: r for r in cc.library_rows(ROOT)[0]}
    for name, (_o, new, _c, _l) in ELEVEN.items():
        key, row = f"{name}@{new}", rows[f"library:pypi:{name}"]
        assert (key in owner) != (key in here), key                       # one source each, the Owner's word first
        assert row["licence_declared"] == (owner.get(key) or here[key]["licence"]), row
        assert ("not by the Owner" in row["licence_basis"]) == (key in here), row["licence_basis"]
        #  an advisory of the old version is not carried to the new one: only what the scan leaves open
        if key in here:
            assert row["advisories"] == sorted(LEFT.get(name, (0, 0, []))[2]), (name, row["advisories"])
        try:
            d = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        if key in here and d.version == new:
            assert d.metadata[here[key]["field"]].strip() == here[key]["licence"], key
    if here:
        assert "NOT BY THE OWNER" in rec[da.LICENCES_HERE]["about"] and da.licences_here_problems(rec, pk) == []
    #  RED: a licence read here for a version the lock does not hold, or a section that hides whose reading it is
    planted = {"python": {"licences": {"pillow@12.1.1": "MIT-CMU"}},
               da.LICENCES_HERE: {"about": "x", "licences": {"pillow@12.1.1": {"licence": "MIT-CMU", "field": "License"}}}}
    assert len(da.licences_here_problems(planted, pk)) == 2
    #  an environment that is not the lock's is refused, never read
    with pytest.raises(da.Refused):
        da.read_licences(planted, pk, tmp_path, "2026-12-26")
