"""G89 (wave 3): Migration 3. A Latin-1 upload, E3's kept run, the pre-G37 re-seal, one refusal list, digit look-alikes
and the key holder's stated limit (FU-2970, FU-2972, FU-2379, FU-2744, FU-2746, FU-2847, FU-2850; P16.24, P16.25).

Every record here is made up in the test (the simulation lab's made-up businesses, invented ids and words); no
customer's record is read, nothing leaves the machine, no switch is set and no refusal prints a record's value."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REP = {"username": "made-up rep", "user_id": "made-up-rep", "role": "user"}


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g89_customer_entities.json")


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """What a test here made under data/migrations/ is taken out when it ends."""
    from agentic_core.migration import mandate as _m
    root = pathlib.Path(_m.root())
    before = {p for p in root.rglob("*")} if root.exists() else set()
    existed = root.exists()
    yield
    if not root.exists():
        return
    if not existed:
        shutil.rmtree(root, ignore_errors=True)
        return
    for p in sorted((p for p in root.rglob("*") if p not in before), key=lambda p: len(p.parts), reverse=True):
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)


# ── FU-2970: a guessed single-byte charset is held for a person ──────────────────────────────────────────────────

def test_g89_a_guessed_charset_is_held_for_a_person_never_counted_operational_unseen(tmp_path):
    """FU-2970 ACCEPT: a single-byte file whose charset is a guess has its records carry the guess and held as an
    exception for a person, never counted operational unseen; the lab's mixed_encodings arm passes (its ground truth
    names them unresolved). A stated charset (a BOM, or bytes that are UTF-8) is no guess. The exception names the
    guess, never a value."""
    from agentic_core.migration import lab_scenarios as L, staging as ST
    from agentic_core.migration.sources import files as F
    latin = tmp_path / "made_up_latin1.csv"
    latin.write_bytes("id,note\n1,Café crème made-up\n2,Ångström made-up\n".encode("latin-1"))
    utf8 = tmp_path / "made_up_utf8.csv"
    utf8.write_bytes("id,note\n1,Café made-up\n".encode("utf-8"))
    bom = tmp_path / "made_up_bom.csv"
    bom.write_bytes(b"\xef\xbb\xbf" + "id,note\n1,Café made-up\n".encode("utf-8"))
    enc, guess = F._charset_of(latin)
    assert guess is not None and guess == enc, "a Latin-1 file's charset was taken as stated"
    assert F._charset_of(utf8) == ("utf-8", None) and F._charset_of(bom) == ("utf-8-sig", None)
    rows = list(F._delimited(latin, "made_up_latin1.csv", "item:0"))
    assert len(rows) == 2 and all(r.get("charset_guess") == guess for r in rows)
    assert all("charset_guess" not in r for r in F._delimited(utf8, "made_up_utf8.csv", "item:0"))
    vcf = tmp_path / "made_up.vcf"
    vcf.write_bytes("BEGIN:VCARD\nFN:Zoë Made-up\nEND:VCARD\n".encode("latin-1"))
    cards = list(F._calendar(vcf, "made_up.vcf", "item:0"))
    assert len(cards) == 1 and cards[0].get("charset_guess"), "a contacts file read under a guess carried no mark"
    #  through the mandate's own pipeline: the lab's mixed-encoding injection
    made = L.inject(L.make("micro"), "mixed_encodings")
    assert made["truth"]["latin1_notes.csv"] == [{"disposition": "unresolved"}, {"disposition": "unresolved"}]
    out = L.run(made, REP)
    assert out["differences"] == [], out["differences"]
    assert [r["disposition"] for r in out["observed"]["latin1_notes.csv"]] == ["unresolved", "unresolved"]
    got = {d: x["count"] for d, x in out["ledger"]["dispositions"].items()}
    assert got == L.counts(made["truth"]) and got["unresolved"] == 2
    item = out["items"]["latin1_notes.csv"]
    assert not [r for r in ST.zone_records(out["mandate_id"], "validated") if r["source_ref"].startswith(item + ":")]
    held = [e for e in ST._read(out["mandate_id"])["exceptions"] if e["source_ref"].startswith(item + ":")]
    assert len(held) == 2 and all(e["for"] == "a person" and "guessed charset" in e["why"] for e in held), held
    assert not re.search(r"Caf|crème|ngstr|made-up", json.dumps(held, ensure_ascii=False)), "a refusal printed a value"
    #  every other file of the business is untouched: still operational, values read back as written
    assert all(r["disposition"] == "operational" for n, rs in out["observed"].items() if n != "latin1_notes.csv"
               for r in rs)


# ── FU-2972: E3's kept run ───────────────────────────────────────────────────────────────────────────────────────

def test_g89_e3_has_a_kept_run_with_its_arms_and_trials_and_no_weighted_total():
    """FU-2972 ACCEPT: a run of E3 through the lab runner on a development worker (a Linux worker with bwrap) is kept
    under docs/lab_runs/ with its arms and trials; the mixed_encodings arm is recorded as it is (passing, FU-2970
    being fixed in the same round); no weighted total. The record is held to E3's definition as it stands and to the
    runner's own counting."""
    from agentic_core.lab import record
    from agentic_core.migration import lab_scenarios as L
    kept = json.loads((ROOT / "docs/lab_runs/E3.json").read_text(encoding="utf-8"))
    e3 = record.experiment("E3")
    reg = record.load_register()
    assert kept["experiment"] == "E3" and kept["kind"] == "experiment" and kept["data"] == "synthetic"
    assert kept["definition_digest"] == record.digest_of(e3), "the kept run is not of E3 as it stands"
    assert any(kept["register_digest"] == record.digest_of(reg["experiments"][:n])
               for n in range(1, len(reg["experiments"]) + 1))
    assert kept["data_root_unchanged"] is True and kept["stopped"] is False
    assert record.scored_keys(kept) == [], "a weighted total, score or rank in the kept run"
    settings = ["scenario=baseline"] + [f"scenario={k}" for k, v in L.INJECTIONS.items() if v["here"]]
    assert sorted(a["setting"] for a in kept["arms"].values()) == sorted(settings)
    assert len(kept["trials"]) == len(settings) * len(e3["seeds"]) * int(e3["trials"])
    for name, arm in kept["arms"].items():
        mine = [t for t in kept["trials"] if t["arm"] == name]
        for o in ("pass", "fail", "error", "timeout", "stopped", "not run"):
            assert arm["counts"][o] == sum(1 for t in mine if t["outcome"] == o), (name, o)
        assert all(t["verifier"] == "e3_ground_truth_holds" and t["drive"] == "e3_migration_scenarios"
                   and t["verifier_digest"] == e3["verifier"]["digest"] for t in mine), name
    mixed = next(a for a in kept["arms"].values() if a["setting"] == "scenario=mixed_encodings")
    assert mixed["counts"]["pass"] == mixed["trials"] and mixed["counts"]["fail"] == 0, mixed
    assert {t["outcome"] for t in kept["trials"]} == {"pass"}, "an arm of E3 did not pass in the kept run"


# ── FU-2379: P16.24's record ─────────────────────────────────────────────────────────────────────────────────────

def test_g89_p16_24_every_injection_is_caught_or_owned_after_launch():
    """FU-2379: P16.24's open work was the mixed-encoding finding (now caught) and the REST redirect injection, which
    is recorded as BM-15's (W3116, P16.18), after launch, as G29 did for P15; the item's text says so."""
    from agentic_core.migration import lab_scenarios as L
    not_here = {k: v for k, v in L.INJECTIONS.items() if v["guard"] is None}
    #  CHANGED ON PURPOSE (G96 landing, W3431): G96 built the REST source (off) and its guard drives the redirect
    #  injection, so no injection is left without a guard (G89 had recorded it as BM-15's, after launch)
    assert list(not_here) == []
    assert L.INJECTIONS["redirect_off_list"]["guard"] == "test_g96_w3116_the_rest_source_pages_on_the_loopback"
    assert "FU-2970" in L.INJECTIONS["mixed_encodings"]["caught_as"]
    prompt = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    #  CHANGED ON PURPOSE (G89's landing, W3430): an item marked done carries "✅ DONE W###" after its number
    prompt = re.sub(r"(\n P\d+\.\d+) ✅ DONE W\d+", r"\1", prompt)
    item = prompt[prompt.index(" P16.24 SIMULATION LAB SCENARIOS."):prompt.index(" P16.25 THE REFERENCE MIGRATION")]
    assert "BUILT (G89" in item and "docs/lab_runs/E3.json" in item and "after launch" in item


# ── FU-2744: a person's one-off re-seal of a pre-G37 crosswalk ────────────────────────────────────────────────────

def _pre_g37_crosswalk(mid):
    """A crosswalk as one made before G37 was: entries chained, digested whole, no seal (made-up ids)."""
    from agentic_core.config import atomic_write_json
    from agentic_core.migration import crosswalk as XW
    doc = {"entries": [], "exceptions": []}
    for i in (1, 2, 3):
        XW._append(doc, {"entry_id": f"xe-madeup{i:08d}", "source": "files", "object_type": "organisation",
                         "source_id": f"MADE-UP-{i}", "ws_id": "ws-" + str(i) * 20, "rule": "exact_external_id",
                         "evidence_state": "derived", "key": None, "at": "2026-12-01T00:00:00Z",
                         "by": {"rule": "made-up"}, "supersedes": None})          # no mandate id: no seal (pre-G37)
    p = XW._path(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)
    return doc


def test_g89_a_pre_g37_crosswalk_is_resealed_once_by_a_person_under_approval(monkeypatch):
    """FU-2744 ACCEPT: a person's one-off re-seal of a pre-G37 crosswalk, each entry re-chained with a recorded reason
    under a person's approval (HIGH migration.remediate_sensitive, Board-ratified, bound to the chain's head); a rule,
    no reason, no approval or an unratified one is refused; after it the subject's erasure tombstones in place, a
    second re-seal is refused (nothing made before G37 remains), and a personal field changed after it is caught."""
    from agentic_core.migration import crosswalk as XW, execute as X, fidelity as FD, lab_scenarios as L
    from agentic_core.ops import approvals as A
    mid = L.mandate_for(L.make("sole_trader"), REP)
    FD.keyed(mid, "made-up first use")                    # the mandate's key, made on first use
    old = _pre_g37_crosswalk(mid)
    ids = [e["entry_id"] for e in old["entries"]]
    assert XW.unsealed(mid) == ids
    #  before the re-seal a subject's erasure can only supersede: the source id stays in place
    doc = XW._read(mid)
    XW.tombstone_doc(mid, doc, ["MADE-UP-1"], {"journal_id": "j-made-up"}, "made-up erasure")
    assert doc["entries"][0]["source_id"] == "MADE-UP-1" and "tombstone" not in doc["entries"][0]
    seen = []

    def authorise(ex, ratifier=True):
        seen.append(ex)
        return {"approver": {"user_id": "made-up-approver"},
                "ratifier": {"user_id": "made-up-board"} if ratifier else None}
    monkeypatch.setattr(X, "_standing", lambda rec, a, r, kind=None: None)
    monkeypatch.setattr(A, "claim_exact", lambda ex: None)       # G180 review 1: a re-seal takes its approval's single use too
    monkeypatch.setattr(A, "refuse_used", lambda ex: None)       # (a made-up approval, on no record)
    with pytest.raises(XW.Refused) as r:
        XW.reseal(mid, by={"rule": "a rule"}, reason="made-up", approval_id="cc-made-up")
    assert r.value.status == 403
    with pytest.raises(XW.Refused):
        XW.reseal(mid, by=REP, reason="  ", approval_id="cc-made-up")
    with pytest.raises(XW.Refused) as r:
        XW.reseal(mid, by=REP, reason="made-up one-off re-seal", approval_id=None)
    assert r.value.status == 403

    def refuse(ex):
        raise A.Refused("not_found", "no such approval")
    monkeypatch.setattr(A, "authorise", refuse)
    with pytest.raises(XW.Refused) as r:
        XW.reseal(mid, by=REP, reason="made-up one-off re-seal", approval_id="cc-made-up")
    assert r.value.status == 403
    monkeypatch.setattr(A, "authorise", lambda ex: authorise(ex, ratifier=False))
    with pytest.raises(XW.Refused, match="ratification"):
        XW.reseal(mid, by=REP, reason="made-up one-off re-seal", approval_id="cc-made-up")
    assert XW.unsealed(mid) == ids and json.loads(XW._path(mid).read_text(encoding="utf-8")) == old, \
        "a refused re-seal changed the crosswalk"
    head = XW.reseal_args(mid)
    assert head == {"reseal": mid, "chain_head": old["entries"][-1]["digest"], "entries": ids}
    monkeypatch.setattr(A, "authorise", authorise)
    seen.clear()
    rec = XW.reseal(mid, by=REP, reason="made-up one-off re-seal", approval_id="cc-made-up")
    assert seen[-1]["action_id"] == "migration.remediate_sensitive" and seen[-1]["args"] == head
    assert seen[-1]["targets"] == [mid] and seen[-1]["approval_id"] == "cc-made-up"
    after = XW._read(mid)                                  # the chain and every seal read whole
    assert XW.unsealed(mid) == []
    assert rec["entries"] == ids and rec["why"] == "made-up one-off re-seal" and rec["approval_id"] == "cc-made-up"
    assert rec["chain_before"] == head["chain_head"] and rec["chain_after"] == after["entries"][-1]["digest"]
    assert after["reseals"] == [rec]
    for a, b in zip(old["entries"], after["entries"]):
        assert {k: v for k, v in a.items() if k not in ("prev", "digest")} == \
            {k: v for k, v in b.items() if k not in ("prev", "digest", "seal")}, "a re-seal changed a field"
    with pytest.raises(XW.Refused) as r:
        XW.reseal(mid, by=REP, reason="made-up again", approval_id="cc-made-up")
    assert r.value.status == 409
    #  sealed now: a subject's erasure tombstones the source id in place, the row kept, the chain whole
    n = XW.erase_hook(mid, ["MADE-UP-2"], {"journal_id": "j-made-up"}, "made-up erasure")
    assert n >= 1
    e2 = next(e for e in XW._read(mid)["entries"] if e["entry_id"] == ids[1])
    assert e2["source_id"] == XW.ERASED and e2["tombstone"]["journal_id"] == "j-made-up"
    raw = json.loads(XW._path(mid).read_text(encoding="utf-8"))
    raw["entries"][2]["source_id"] = "MADE-UP-9"
    XW._path(mid).write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(XW.Rewritten):
        XW._read(mid)


# ── FU-2746: the key holder's stated limit ───────────────────────────────────────────────────────────────────────

def _calls_anonymous(text):
    """Each sentence that calls something anonymous (or anonymisation) without saying never or not."""
    out = []
    for s in re.split(r"(?<=[.;:])\s+|\n\s*\n", text):
        if re.search(r"anonym", s, re.I) and not re.search(r"\b(never|not|no)\b", s, re.I):
            out.append(s.strip()[:160])
    return out


def test_g89_the_key_holders_limit_is_said_where_the_key_is_and_no_surface_calls_the_digests_anonymous():
    """FU-2746 ACCEPT: the limit (whoever holds the server's key can match a short id's digest or seal; they already
    hold the records) is said where the key is described (the retention register's migrations rows for the mandate
    key and the fidelity ledger, the migration's completion notes in P16.25, the package's notes, fidelity.keyed),
    and no migration surface calls the digests anonymous."""
    reg = json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))
    st = next(s for s in reg["stores"] if s["store"] == "migrations")
    for z in ("mandate key", "fidelity ledger"):
        row = next(x for x in st["zones"] if x["zone"] == z)
        assert "FU-2746" in row["holds"] and "whoever holds the server's key" in row["holds"], z
    prompt = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    #  CHANGED ON PURPOSE (G89's landing, W3430): an item marked done carries "✅ DONE W###" after its number
    prompt = re.sub(r"(\n P\d+\.\d+) ✅ DONE W\d+", r"\1", prompt)
    p1625 = prompt[prompt.index(" P16.25 THE REFERENCE MIGRATION"):prompt.index(" P16.26 IMPORTING A REAL")]
    assert "COMPLETION NOTES (G89, FU-2746)" in p1625 and "never" in p1625
    assert "FU-2746" in (ROOT / "agentic_core/migration/__init__.py").read_text(encoding="utf-8")
    from agentic_core.migration import fidelity as FD
    assert "FU-2746" in (FD.keyed.__doc__ or "")
    surfaces = sorted((ROOT / "agentic_core/migration").rglob("*.py")) + [
        ROOT / "agentic_core/api/migrations.py", ROOT / "agentic_core/auth/erase_person.py"]
    surfaces += [p for p in (ROOT / "apps/workstation-superapp/src").rglob("*") if p.is_file()
                 and re.search(r"migration|Migration", p.name)]
    texts = {str(p.relative_to(ROOT)): p.read_text(encoding="utf-8", errors="replace") for p in surfaces}
    texts["RETENTION_REGISTER migrations"] = json.dumps(st)
    texts["P16 items"] = prompt[prompt.index(" P16.1 "):prompt.index(" P16.26 IMPORTING A REAL")] \
        if " P16.1 " in prompt else p1625
    bad = {k: v for k, v in ((k, _calls_anonymous(t)) for k, t in texts.items()) if v}
    assert bad == {}, bad
    assert _calls_anonymous("The member digests are anonymous.") and not _calls_anonymous(
        "These digests are never anonymous.")


# ── FU-2847 and FU-2850: one pay and performance list; digits drawn like letters ─────────────────────────────────

def _literal_lists_naming(path, words):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
            vals = {e.value for e in n.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
            if len(vals & words) >= 2:                  # a refusal list, not a hint naming one word (spec.py)
                out.append(n.lineno)
    return out


def test_g89_one_pay_and_performance_list_serves_the_products_and_the_people_writer():
    """FU-2847 ACCEPT: one list (one module, migration/field_words.py) serves both the named products' field refusal
    and BM-11's people writer, each importing it; no other module under migration/ or the people writers holds a
    pay or performance word list of its own; the two refusals agree on every shared name."""
    from agentic_core.migration import field_words as FW, products as PR
    from agentic_core.org import imported_people as IP
    assert PR.PAY_WORDS is FW.PAY_WORDS and PR.PERFORMANCE_WORDS is FW.PERFORMANCE_WORDS
    assert PR.PAY_STEMS is FW.PAY_STEMS and PR.LOOKALIKES is FW.LOOKALIKES
    assert IP.PAY_WORDS == FW.PAY_WORDS + FW.PEOPLE_PAY_WORDS
    assert IP.PERFORMANCE_WORDS == FW.PERFORMANCE_WORDS + FW.PEOPLE_PERFORMANCE_WORDS
    assert IP._field_words is FW.field_words and PR._field_words is FW.field_words
    words = {"salary", "payroll", "wages", "remuneration", "appraisal", "performance", "rating"}
    mine = ROOT / "agentic_core/migration/field_words.py"
    scan = sorted((ROOT / "agentic_core/migration").rglob("*.py")) + [
        ROOT / "agentic_core/org/imported_people.py", ROOT / "agentic_core/api/people.py"]
    held = {str(p.relative_to(ROOT)): _literal_lists_naming(p, words) for p in scan if p != mine}
    assert {k: v for k, v in held.items() if v} == {}, "a second pay or performance list"
    assert _literal_lists_naming(mine, words)
    for name in ("salary", "basesalary", "hourly_rate", "PerformanceScore", "lastappraisal", "\u0455alary",
                 "s4lary", "perf0rmance_rating", "given_name", "email", "company", "Order Total", "corporate"):
        p = PR.name_refusal(name) or ""
        q = IP.migration_field_refusal({name: "made-up"}) or ""
        assert ("pay field" in p) == ("pay field" in q) and ("performance" in p) == ("performance" in q), name
    #  the people writer's own words stay its own (an invoice's net is an amount)
    assert IP.migration_field_refusal({"net": "1"}) and IP.migration_field_refusal({"last_review": "1"})
    assert PR.name_refusal("net") is None and PR.name_refusal("Net Amount") is None


def test_g89_the_refusals_fold_digits_drawn_like_letters():
    """FU-2850 ACCEPT: the refusal folds digit look-alikes, driven red by a field named s4lary; a number standing on
    its own is never read as letters, so ordinary columns stay; the refusal names the field, never its value."""
    from agentic_core.migration import products as PR
    from agentic_core.org import imported_people as IP
    for k in ("s4lary", "S4LARY", "p4y", "b4se_s4lary", "w4ge", "p4yroll"):
        assert "pay field" in (PR.name_refusal(k) or ""), k
        assert "pay field" in (IP.migration_field_refusal({k: "52000"}) or ""), k
    for k in ("perf0rmance", "4ppraisal", "r4nking", "k9i_sc0re"):
        assert "performance" in (PR.name_refusal(k) or ""), k
    for k in ("r3ligion", "f4ith", "denomin4tion"):
        assert "religious" in (PR.name_refusal(k) or ""), k
    for k in ("p4ssword", "p4ssw0rd", "s3cretkey", "api_t0ken"):
        assert "password, hash or token" in (PR.name_refusal(k) or ""), k
    for k in ("fy2015", "address_line_1", "line1", "phone2", "o365", "x509", "top10", "2026", "q1_sales",
              "given_name", "email", "company", "Lifecycle Stage", "Total Spent", "Order Total", "operating_hours",
              "corporate", "jobTitle", "temperature", "contemplate", "separate"):
        assert PR.name_refusal(k) is None, k
    why = PR.field_refusal({"made_up": [{"s4lary": "52000"}]})
    assert why and "s4lary" in why and "52000" not in why
    why = IP.migration_field_refusal({"made_up": {"p4y": "41000"}})
    assert why and "41000" not in why


def test_g89_a_reseal_never_seals_an_erased_subjects_entry_it_completes_the_erasure(monkeypatch):
    """Review 1 of G89: a subject erased before the re-seal (their pre-G37 entry only superseded, the source id left in
    place) is never re-sealed with that source id: the re-seal tombstones the entry in place (the erasure completed,
    no keyed seal made of the erased id) and never resurrects it as a current entry."""
    from agentic_core.migration import crosswalk as XW, execute as X, fidelity as FD, lab_scenarios as L
    from agentic_core.ops import approvals as A
    mid = L.mandate_for(L.make("sole_trader"), REP)
    FD.keyed(mid, "made-up first use")
    old = _pre_g37_crosswalk(mid)
    ids = [e["entry_id"] for e in old["entries"]]
    assert XW.erase_hook(mid, ["MADE-UP-1"], {"journal_id": "j-made-up"}, "made-up erasure") >= 1
    assert XW._read(mid)["entries"][0]["source_id"] == "MADE-UP-1"
    monkeypatch.setattr(X, "_standing", lambda rec, a, r, kind=None: None)
    monkeypatch.setattr(A, "claim_exact", lambda ex: None)       # G180 review 1: a re-seal takes its approval's single use too
    monkeypatch.setattr(A, "refuse_used", lambda ex: None)       # (a made-up approval, on no record)
    monkeypatch.setattr(A, "authorise", lambda ex: {"approver": {"user_id": "made-up-approver"},
                                                    "ratifier": {"user_id": "made-up-board"}})
    rec = XW.reseal(mid, by=REP, reason="made-up one-off re-seal", approval_id="cc-made-up")
    assert set(ids) <= set(rec["entries"])
    doc = XW._read(mid)
    raw = XW._path(mid).read_text(encoding="utf-8")
    assert "MADE-UP-1" not in raw, "the re-seal kept (and sealed) an erased subject's source id"
    e1 = next(e for e in doc["entries"] if e["entry_id"] == ids[0])
    assert e1["source_id"] == XW.ERASED and e1["ws_id"] is None and e1["tombstone"]["reason"] == "made-up erasure"
    assert XW.current(mid, "files", "organisation", "MADE-UP-1") is None
    e2 = next(e for e in doc["entries"] if e["entry_id"] == ids[1])
    assert e2["source_id"] == "MADE-UP-2" and "seal" in e2 and "tombstone" not in e2
    assert XW.unsealed(mid) == []


def test_g89_the_refusals_read_signs_drawn_like_letters_and_letters_spelt_out():
    """Review 1 of G89: "$alary", "p@y" and a word spelt out letter by letter ("P A Y", "k_p_i") are refused by both
    writers, naming the field and never its value; ordinary names (a lone sign, single letters that spell nothing)
    stay."""
    from agentic_core.migration import products as PR
    from agentic_core.org import imported_people as IP
    for k in ("$alary", "p@y", "w@ge", "P A Y", "p_a_y", "s a l a r y"):
        assert "pay field" in (PR.name_refusal(k) or ""), k
        why = IP.migration_field_refusal({k: "52000"}) or ""
        assert "pay field" in why and "52000" not in why, k
    for k in ("r@ting", "k p i", "k_p_i"):
        assert "performance" in (PR.name_refusal(k) or ""), k
    assert "password, hash or token" in (PR.name_refusal("p@ssword") or "")
    for k in ("price_$", "$amount", "@mention", "user@host", "a_b_c", "item_a_y", "s_k_u", "type_a", "x_y"):
        assert PR.name_refusal(k) is None and IP.migration_field_refusal({k: "1"}) is None, k


# ── review 2 of G89: a camel name's digit look-alikes, and a UTF-8 file cut at the sample's end ─────────────────────

def test_g89_review2_a_camel_name_with_digit_look_alikes_is_refused_as_its_letters_are():
    """FU-2850 (review 2): "myPay" and "employeeRating" are refused by their words; read with its digits drawn like
    letters, "myP4y" and "employeeR4ting" must be too (the digits were read after lower-casing the run, which joined
    the camel words into one: "mypay"). Both writers; the refusal names the field, never its value."""
    from agentic_core.migration import products as PR
    from agentic_core.org import imported_people as IP
    for k in ("myP4y", "myP4Y", "baseP4yRate", "hourlyR4te"):
        assert "pay field" in (PR.name_refusal(k) or ""), k
        assert "pay field" in (IP.migration_field_refusal({k: "52000"}) or ""), k
    for k in ("employeeR4ting", "perfR4nk", "lastSc0re"):
        assert "performance" in (PR.name_refusal(k) or ""), k
        assert "performance" in (IP.migration_field_refusal({k: "4"}) or ""), k
    for k in ("unit2Cost", "line1Address", "fy2015Total", "addressLine1"):
        assert PR.name_refusal(k) is None, k


def test_g89_review2_a_utf8_file_cut_inside_a_character_at_the_sample_end_is_no_guess(tmp_path):
    """FU-2970 (review 2): the charset is read on the first 64 KiB; a UTF-8 file longer than that whose two-byte letter
    straddles the sample's end was taken as not UTF-8, so its charset became a guess (a single-byte one) and every
    record would be held for a person. A UTF-8 file is never a guess; a truncated last character in a whole file is."""
    from agentic_core.migration import screens as SC
    from agentic_core.migration.sources import files as F
    body = b"".join(f"{i},caf\u00e9 made-up\n".encode("utf-8") for i in range(1, 6000))
    for pad in range(0, 16):
        data = b"id,note\n0," + b"a" * pad + b"\n" + body
        if data[SC.CHUNK - 1] == 0xC3:
            break
    else:
        pytest.fail("no padding put a two-byte letter across the sample's end")
    big = tmp_path / "made_up_big_utf8.csv"
    big.write_bytes(data)
    assert F._charset_of(big) == ("utf-8", None)
    assert all("charset_guess" not in r for r in F._delimited(big, "made_up_big_utf8.csv", "item:0"))
    cut = tmp_path / "made_up_cut.csv"
    cut.write_bytes("id,note\n1,caf\u00e9".encode("utf-8")[:-1])
    assert F._charset_of(cut)[1] is not None, "a whole file ending inside a character was taken as UTF-8"
