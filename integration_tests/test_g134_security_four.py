"""G134 (merged round; its round id is given at landing): four security updates to the Python lock, on the Owner's word
of 25 Dec 2026, "i want to go with your recommendations" (FU-3138; FU-3102's four-package part, from G126's review).

The recommendation it accepts: update only the four packages whose advisories reach live code paths (starlette:
request.url from an unchecked Host header and path; python-multipart: upload denial of service; pypdf: crafted-PDF
loops; cryptography: its bundled OpenSSL), in one small round with a full test run; nothing else in the lock changes.

Held here (tracked files; the S4 leg also reads the running interpreter, which CI installs from requirements.txt):
  S1  THE FOUR: starlette, python-multipart, pypdf and cryptography are locked and pinned at their fixed releases, each
      outside every advisory pip-audit named for it on 25 Dec 2026 (its highest fixed-in version); the last three are
      declared at them, and starlette stays undeclared (FastAPI's requirement, held by the lock: a new declaration is
      a library promotion, P15.23); cryptography is past 49.0.0's PKCS#7 advisory too;
  S2  THE ONE KNOCK-ON AND NOTHING ELSE: FastAPI 0.129.2 -> 0.133.1 is the only other package that moved (every FastAPI
      before 0.133.0 requires starlette below 1.0), its own requirements need nothing new, and every other lock entry
      and requirements pin is byte-equal to what W3423 / G105 left;
  S3  THE FREEZE AGAIN: the lock files are re-pinned on purpose, each note naming the Owner's word and what it was
      frozen at, and the hashed CI floor is remade from the new lock;
  S4  WHAT RUNS: an interpreter that has the four installed has the lock's versions (a stale install is red).
"""
from __future__ import annotations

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
SAID = "i want to go with your recommendations"

#  pip-audit 2.10.1, `-s pypi --no-deps`, on the image's floor (requirements.txt through the Dockerfile's filter, its
#  markers read for the image), 25 Dec 2026: package -> (the version the lock held, the version locked now, the
#  advisories named for the old version with each one's fixed-in version)
FOUR = {
    "starlette": ("0.52.1", "1.3.1", {"PYSEC-2026-161": "1.0.1", "PYSEC-2026-2280": "1.1.0",
                                      "PYSEC-2026-2281": "1.1.0", "PYSEC-2026-248": "1.3.0",
                                      "PYSEC-2026-249": "1.3.1"}),
    "python-multipart": ("0.0.22", "0.0.31", {"PYSEC-2026-3036": "0.0.30", "PYSEC-2026-3037": "0.0.30",
                                              "PYSEC-2026-3038": "0.0.26", "PYSEC-2026-3039": "0.0.27",
                                              "PYSEC-2026-3040": "0.0.31"}),
    "pypdf": ("6.19.0", "7.2.0", {"CVE-2026-113786": "6.21.1", "CVE-2026-113789": "6.21.0",
                                  "CVE-2026-113790": "6.21.0", "CVE-2026-113791": "6.21.0",
                                  "CVE-2026-113792": "6.20.1", "CVE-2026-113793": "6.20.1",
                                  "CVE-2026-113794": "6.20.0", "CVE-2026-113795": "6.20.0",
                                  "CVE-2026-115572": "6.21.2", "CVE-2026-115580": "6.21.2",
                                  "CVE-2026-115585": "6.21.2", "CVE-2026-119203": "6.21.4",
                                  "CVE-2026-119204": "6.21.4", "CVE-2026-119205": "6.21.4",
                                  "CVE-2026-119206": "6.21.3", "CVE-2026-119207": "6.21.3",
                                  "CVE-2026-119208": "6.21.3", "CVE-2026-119209": "6.21.3",
                                  "CVE-2026-150312": "7.2.0"}),
    #  49.0.0 (the release first named) is in PYSEC-2026-3552's range (PKCS#7 decryption; introduced in 44.0.0, fixed
    #  in 50.0.0), so the round takes 50.0.0
    "cryptography": ("42.0.8", "50.0.0", {"GHSA-537c-gmf6-5ccf": "48.0.1", "GHSA-h4gh-qq45-vh27": "43.0.1",
                                          "PYSEC-2026-1284": "44.0.1", "PYSEC-2026-2141": "46.0.5",
                                          "PYSEC-2026-35": "46.0.6", "PYSEC-2026-3553": "49.0.0",
                                          "PYSEC-2026-3554": "49.0.0", "PYSEC-2026-3552": "50.0.0"}),
}
KNOCK_ON = {"fastapi": ("0.129.2", "0.133.1")}
#  what pyproject.toml declares for each of the four (starlette is FastAPI's, never declared: test_g64b_p1523_)
DECLARED = {"starlette": None, "python-multipart": "0.0.31", "pypdf": "7.2.0", "cryptography": "50.0.0"}
MOVED = set(FOUR) | set(KNOCK_ON)
#  every other entry, as W3423 (G91) wrote poetry.lock and requirements.txt (G105 changed neither): 119 locked packages
#  and 106 pins before and after this round; the digests are of the entries the five names do not hold
#  CHANGED ON PURPOSE (G137a, 25 Dec 2026): on the Owner's word of 25 Dec 2026, "follow recommendations", the rest of the
#  lock moved once more (the release-image packages with a fixed version, test_g137a_security_rest.py); importlib-metadata
#  and zipp left it and httpx2-jsfetch (Emscripten only) entered it. The five above are untouched. They were e8479d9821aa
#  and 662201f5f2e1, 119 locked and 106 pinned, as G134 left them.
LOCK_REST_SHA = "4c1a1dca7f68b3b62c4f2a893e53fba26945f0e12c432b88eed89056ef7e8015"
PINS_REST_SHA = "243fb4ebce63f167b2ef949aa00da349ea00b2e4beac43c0997b03c3ea03ccca"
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


def four_faults(root: pathlib.Path = ROOT) -> list:
    declared = {_norm(k): v for k, v in
                tomllib.loads(_read("pyproject.toml", root))["tool"]["poetry"]["dependencies"].items()}
    locked = {_norm(p["name"]): p["version"] for p in _lock(root)}
    pins = _pins(root)
    out = []
    for name, (old, new, advisories) in FOUR.items():
        if (declared.get(name), locked.get(name), pins.get(name)) != (DECLARED[name], new, new):
            out.append(f"{name} is not declared as {DECLARED[name]}, locked and pinned at {new}: "
                       f"{declared.get(name)}, {locked.get(name)}, {pins.get(name)}")
            continue
        worst = max(advisories.values(), key=Version)
        if Version(new) < Version(worst) or Version(new) <= Version(old):
            out.append(f"{name} {new} is below an advisory's fixed version ({worst})")
    return out


def test_g134_s1_the_four_are_declared_locked_and_pinned_at_their_fixed_releases():
    assert four_faults() == [], four_faults()
    #  each fixed version is past every advisory the dated scan named for the old one
    for name, (old, new, advisories) in FOUR.items():
        assert advisories and all(Version(new) >= Version(v) > Version(old) for v in advisories.values()), name
    assert "PYSEC-2026-3552" in FOUR["cryptography"][2] and Version(FOUR["cryptography"][1]) >= Version("50.0.0")


def test_g134_s1_a_lock_with_one_of_the_four_back_at_its_old_release_is_red(tmp_path):
    for f in ("pyproject.toml", "poetry.lock", "requirements.txt"):
        (tmp_path / f).write_bytes((ROOT / f).read_bytes())
    assert four_faults(tmp_path) == []
    req = (tmp_path / "requirements.txt").read_bytes()
    (tmp_path / "requirements.txt").write_bytes(req.replace(b"pypdf==7.2.0 ", b"pypdf==6.19.0 "))
    assert [f for f in four_faults(tmp_path) if f.startswith("pypdf ")], four_faults(tmp_path)


def test_g134_s2_fastapi_is_the_one_knock_on_and_nothing_else_in_the_lock_moved():
    lock = {_norm(p["name"]): p for p in _lock()}
    pins = _pins()
    for name, (old, new) in KNOCK_ON.items():
        assert lock[name]["version"] == new and pins[name] == new, (name, lock[name]["version"], pins.get(name))
    fa = lock["fastapi"]
    #  the reason for the knock-on: FastAPI's starlette range now takes 1.x; and it brings nothing the lock lacked
    assert "<1.0" not in fa["dependencies"]["starlette"], fa["dependencies"]["starlette"]
    assert set(map(_norm, fa["dependencies"])) <= set(lock), "FastAPI brought a package the lock did not hold"
    declared = tomllib.loads(_read("pyproject.toml"))["tool"]["poetry"]["dependencies"]
    assert declared["fastapi"] == "^0.133.0", declared["fastapi"]
    #  starlette has no other dependant, so its move is FastAPI's and the product's alone
    users = sorted(n for n, p in lock.items() if "starlette" in {_norm(d) for d in (p.get("dependencies") or {})})
    assert users == ["fastapi"], users
    #  every other entry is byte-equal (as data) to the lock before this round
    assert len(lock) == LOCKED_COUNT and len(pins) == PINNED_COUNT, (len(lock), len(pins))
    assert lock_rest_sha() == LOCK_REST_SHA, "a lock entry other than the five this change moved has changed"
    assert pins_rest_sha() == PINS_REST_SHA, "a requirements pin other than the five this change moved has changed"
    #  the requirements file is still the lock's main-group export, CRLF kept
    assert all(lock[n]["version"] == v for n, v in pins.items())
    assert (ROOT / "requirements.txt").read_bytes().count(b"\r\n") == len(pins)


def test_g134_s2_a_lock_where_another_package_moved_is_red(tmp_path):
    for f in ("poetry.lock", "requirements.txt"):
        (tmp_path / f).write_bytes((ROOT / f).read_bytes())
    assert lock_rest_sha(tmp_path) == LOCK_REST_SHA and pins_rest_sha(tmp_path) == PINS_REST_SHA
    lock = (tmp_path / "poetry.lock").read_text(encoding="utf-8")
    i = lock.index('name = "pillow"')
    j = lock.index("version = ", i)
    (tmp_path / "poetry.lock").write_text(lock[:j] + 'version = "99.0.0"' + lock[lock.index("\n", j):],
                                          encoding="utf-8", newline="")
    assert lock_rest_sha(tmp_path) != LOCK_REST_SHA
    req = (tmp_path / "requirements.txt").read_bytes()
    (tmp_path / "requirements.txt").write_bytes(req.replace(b"pillow==13.0.0 ", b"pillow==99.0.0 "))  # G137a: pillow is 13.0.0 now
    assert pins_rest_sha(tmp_path) != PINS_REST_SHA


def test_g134_s3_the_lock_is_frozen_again_and_each_pin_names_the_owners_word():
    sys.path.insert(0, str(ROOT / "integration_tests"))
    import test_g91_lock_round as g91
    from test_g60_heavy_tools import _lock_unchanged
    assert g91.frozen_faults() == [], g91.frozen_faults()
    assert _lock_unchanged() == [], _lock_unchanged()
    src = _read("integration_tests/test_g91_lock_round.py")
    note = src[src.index("#  CHANGED ON PURPOSE (G134, 25 Dec 2026)"):src.index("FROZEN = {")]
    assert SAID in note and "ONE lock change" in note and "84ad2ab41c61" in note and "ce707d537e17" in note, note
    g60 = _read("integration_tests/test_g60_heavy_tools.py")
    note = g60[g60.index("#  CHANGED ON PURPOSE (G134, 25 Dec 2026)"):g60.index("PYPROJECT_AS_LAST_SANCTIONED =")]
    assert SAID in note and "403fd2a4f3f2" in note, note
    #  package-lock.json was not part of this change
    assert g91.FROZEN["package-lock.json"] == "87c5db50e0fa051d7745aee9e45d3105b3808fc56bf7fc2962119c11450e50e4"
    #  the hashed CI floor is the new lock's
    from test_g102_heavy_ci import floor_requirements_text
    floor = _read(".github/heavy/floor.requirements.txt")
    assert floor == floor_requirements_text()
    for name, (old, new, _adv) in FOUR.items():
        assert f"\n{name}=={new} \\\n" in floor and f"\n{name}=={old} " not in floor, name
    #  the census reads the new lock (its SBOM digest and library rows)
    census = json.loads(_read("docs/CAPABILITY_CENSUS.json"))
    assert census["supply_chain"]["sbom"]["locks"]["poetry.lock"] == g91.FROZEN["poetry.lock"]
    rows = {e["id"]: e for e in census["capabilities"]}
    for name, (_old, new, _adv) in FOUR.items():
        assert rows[f"library:pypi:{name}"]["what"] == f"{name} (pypi), {new}", rows[f"library:pypi:{name}"]["what"]
    #  the register's row says what was done and what of FU-3102 remains
    reg = {r["id"]: r for r in json.loads(_read("docs/FOLLOWUPS.json"))["items"]}
    row = reg["FU-3138"]
    assert SAID in row["note"] and "FU-3102 itself stays open" in row["note"] and row["severity"] == "high", row


@pytest.mark.parametrize("dist", sorted(MOVED))
def test_g134_s4_the_installed_release_is_the_locked_one(dist):
    try:
        got = metadata.version(dist)
    except metadata.PackageNotFoundError:
        pytest.skip(f"{dist} is not installed in this interpreter")
    want = {_norm(p["name"]): p["version"] for p in _lock()}[dist]
    assert got == want, (f"{dist} {got} is installed but the lock holds {want}: the environment is stale; install "
                         "requirements.txt's floor again")
