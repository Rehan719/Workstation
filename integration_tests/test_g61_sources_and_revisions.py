"""Merged round G61 - sources and revisions read at their publishers (what this round's session could build).

FU-2111 (P5.10): the sources check reads regulations and orders by name and year, and S.I. and S.S.I. numbers; a
  module that names one with no row in docs/SOURCES.json fails the check, as a planted name of each kind shows.
FU-2113 (P5.10): a row named and not read says why (`not_read`) or records the attempt that failed (`read_by`).
P14.14 (MCP-F01, W2915; FU-2329, FU-2769): the 2026-12-15 MCP revision was not published by 21 Dec, so the record
  says "not published" and the platform stays on 2026-07-28 (the Owner's ruling OD-R2); the registry entry is prepared
  and no code path sends it.

Everything else the round names is a read at a publisher's page that this session's network cannot make: those rows
stay unread, each with its follow-up, and the reads are the Owner's laptop list (the plan's G61.laptop_reads.md).
Nothing here reaches outside the machine: the check reads files only.
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _sc():
    spec = importlib.util.spec_from_file_location("_g61_sources_check", ROOT / "scripts/sources_check.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _plant(tmp_path, text):
    (tmp_path / "agentic_core").mkdir()
    (tmp_path / "agentic_core" / "planted.py").write_text(text, encoding="utf-8")
    (tmp_path / "apps/workstation-superapp/src").mkdir(parents=True)


#  FU-2111 - a regulation, an order, an S.I. and an S.S.I. number are names of kinds the check reads
PLANTED = ("# the Made Up Widgets (Safety) Regulations 2031 and the Invented Things (England and Wales) Order 2030\n"
           "# under S.I. 2031/1234 and S.S.I. 2031/77\n")
PLANTED_NAMES = {"Made Up Widgets (Safety) Regulations 2031", "Invented Things (England and Wales) Order 2030",
                 "S.I. 2031/1234", "S.S.I. 2031/77"}


def test_fu2111_regulations_orders_and_instrument_numbers_need_a_row(tmp_path):
    sc = _sc()
    d = sc.load()
    _plant(tmp_path, PLANTED)
    res = sc.check(d, root=tmp_path)
    assert res["files_examined"] == 1
    assert {n for _, _, n in res["names_with_no_row"]} == PLANTED_NAMES, res["names_with_no_row"]
    #  a row naming each answers it (the scan's capitalised-word fallback included)
    d2 = json.loads(json.dumps(d))
    d2["rows"].append({"id": "planted", "names": sorted(PLANTED_NAMES), "kind": "statutory instrument",
                       "nation": ["any"], "status": "named_not_read", "not_read": "planted by the guard"})
    assert sc.check(d2, root=tmp_path)["names_with_no_row"] == []
    #  a lower-case mention, a year outside the pattern and a number with no year are not names of the kind
    (tmp_path / "agentic_core" / "planted.py").write_text(
        "# the regulations 2031; the Order 1850; S.I. 2031; an order 2030\n", encoding="utf-8")
    assert sc.check(d, root=tmp_path)["names_found"] == 0


def test_fu2111_the_tree_names_each_instrument_with_its_row():
    sc = _sc()
    d = sc.load()
    res = sc.check(d)
    assert res["names_with_no_row"] == [] and res["row_problems"] == [], (res["names_with_no_row"], res["row_problems"])
    found = {n for _, _, n in sc.scan(d)[0]}
    #  the instruments the legal and sole-trader modules name are found, each by the new patterns
    for n in ("S.I. 1994/1623", "S.I. 1994/1624", "S.I. 2026/759", "S.S.I. 2026/327", "S.I. 2026/954",
              "Employment Tribunals Extension of Jurisdiction (England and Wales) Order 1994",
              "The Electronic Commerce (EC Directive) Regulations 2002"):
        assert n in found, n
    by_id = {r["id"]: r for r in d["rows"]}
    assert "S.I. 1994/1623" in by_id["et-extension-of-jurisdiction-england-wales-1994"]["names"]
    assert "S.I. 1994/1624" in by_id["et-extension-of-jurisdiction-scotland-1994"]["names"]
    #  the regulations the regulator's fee page names: G76 CHANGED ON PURPOSE - read by the Owner's laptop session
    #  (reported 2026-12-22), with the fee figures as reported
    dp = by_id["dp-charges-regulations-2018"]
    assert dp["status"] == "current" and dp["page"].startswith("https://") and dp["read_on"] == "2026-12-22"
    assert "3,763" in dp["says"] and dp["not_read"]
    ecr = by_id["ecr-2002-reg6"]
    assert ecr["status"] == "current" and ecr["read_on"] == "2026-11-28" and "not read again" in ecr["read_by"]
    assert ecr["page"].startswith("https://")


def test_fu2113_a_row_named_and_not_read_says_why():
    sc = _sc()
    d = sc.load()
    for r in d["rows"]:
        if r["status"] == "named_not_read":
            assert str(r.get("not_read") or "").strip() or str(r.get("read_by") or "").strip(), r["id"]
    by_id = {r["id"]: r for r in d["rows"]}
    #  G76 CHANGED ON PURPOSE: the Care Act and the Citizens Advice terms were read (2026-12-22); one is still not
    #  CHANGED ON PURPOSE (G92, W3424): the commentary terms were read at the Owner's laptop sitting F (2026-12-23); the
    #  row is current, permits nothing, and says what it did not find
    for i in ("quran-foundation-tafsir-terms",):
        assert by_id[i]["status"] == "current" and by_id[i]["read_on"] == "2026-12-23" and by_id[i]["permits"] == [], i
        assert "NONE FOUND" in by_id[i]["not_read"], i
    for i in ("care-act-2014", "citizens-advice-terms"):
        assert by_id[i]["status"] == "current" and by_id[i]["read_on"] == "2026-12-22", i
    d2 = json.loads(json.dumps(d))
    d2["rows"].append({"id": "planted-silent", "names": ["Planted Silent Source"], "kind": "x", "nation": ["any"],
                       "status": "named_not_read"})
    assert any(p.startswith("planted-silent: is named and not read") for p in sc.row_problems(d2))
    d2["rows"][-1]["not_read"] = "   "
    assert any(p.startswith("planted-silent:") for p in sc.row_problems(d2))
    d2["rows"][-1]["not_read"] = "its page was refused on a date; the Owner's read is listed"
    assert not any(p.startswith("planted-silent:") for p in sc.row_problems(d2))


def test_p14_14_the_record_says_not_published_and_the_platform_stays_on_2026_07_28():
    from agentic_core.interop import versions as V
    from agentic_core.mcp import dispatch
    reg = json.loads((ROOT / "docs/PROTOCOL_REGISTER.json").read_text(encoding="utf-8"))
    mcp = next(r for r in reg["rows"] if r["namespace"] == "MCP")
    w = mcp["revision_watch"]
    assert w["revision"] == "2026-12-15" and w["state"] == "not published"
    assert w["checked_on"] == "2026-12-20" and w["next_expected"] == "2027-03-30"
    assert datetime.date.fromisoformat(w["next_expected"]) > datetime.date.fromisoformat(w["checked_on"])
    #  CHANGED ON PURPOSE (G148, 2026-12-26): FU-2946 closed on this record ("or the record says not published and
    #  nothing changes"); the re-check at a release is FU-2982's own ACCEPT, which still rides it
    assert "OD-R2" in w["ruling"] and w["rides_the_next_release"] == ["FU-2982"]
    #  not published: the pin stays, and the unpublished revision is neither accepted nor served
    assert mcp["pinned_version"] == dispatch.MODERN == "2026-07-28"
    assert w["revision"] not in mcp["accepted"] and w["revision"] != dispatch.MODERN
    assert V.negotiate("MCP", w["revision"]) == {"ok": False, "refusal": V.REFUSE_UNKNOWN}
    assert V.negotiate("MCP", "2026-07-28")["ok"] is True
    lock = (ROOT / "locks/worker/mcp_types.txt").read_text(encoding="utf-8")
    assert re.search(r"^# status: pending$", lock, re.M) and "not published by 21 Dec" in lock
    fus = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    #  CHANGED ON PURPOSE (G164, the Owner's ruling of 2026-12-26): built after launch, so it rides P14.10
    assert fus["FU-2982"]["status"] == "open" and fus["FU-2982"]["slot"] == "P14.10"
    assert fus["FU-2946"]["status"] == "done" and "FU-2946" in fus["FU-2982"]["why"]


def test_p14_14_the_registry_entry_is_prepared_and_no_code_path_sends_it():
    entry = json.loads((ROOT / "docs/MCP_REGISTRY_ENTRY.json").read_text(encoding="utf-8"))
    assert entry["sent"] is False and entry["state"] == "prepared; never sent"
    assert entry["protocol_revision"] == "2026-07-28"
    assert not re.search(r"https?://", json.dumps(entry)), "the entry names no host"
    hits = []
    for base, exts in (("agentic_core", (".py",)), ("scripts", (".py",)),
                       ("apps/workstation-superapp/src", (".ts", ".tsx"))):
        for f in (ROOT / base).rglob("*"):
            if f.suffix in exts and not any(p in ("node_modules", "dist", "__pycache__") for p in f.parts):
                if "MCP_REGISTRY_ENTRY" in f.read_text(encoding="utf-8", errors="replace"):
                    hits.append(f.relative_to(ROOT).as_posix())
    assert hits == [], hits
