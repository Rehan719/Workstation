"""G159 (P16.25): the gaps the reference migration found. A business's bundle carries the mandate's own records (finance,
blueprint, equivalence decisions, product runs, step history) to whoever may read them, and to nobody else (FU-3455); a
restore brings back nobody erased and nothing ended since; an entity's card names only what the lane answers (FU-3456);
a backup keeps each file's time.

Every record is made up; sign-in is set by monkeypatch in a test's own process; nothing leaves the machine."""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys
import zipfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g37_migration4 import _entity, _people, _sme  # noqa: E402
from test_g42_entities import EA, EB, EC, EK, EQ, ER, _in_force, g42  # noqa: E402,F401

MINE = ("finance", "blueprint", "equivalence", "products", "steps")
EQUAL = "equal on canonical forms"


@pytest.fixture
def biz(monkeypatch, tmp_path):
    """One data root of its own; a made-up business of `rep`, its mandate and three made-up customers imported; every
    one of the mandate's own records, each holding the first customer where its store names one."""
    from agentic_core import config
    from agentic_core.api import vsb as V
    from agentic_core.auth import access_grants as AG
    from agentic_core.migration import (blueprint as BP, equivalence as EQV, execute as X, finance as FN, mandate as M,
                                        products as PR, reconcile as RC)
    data = tmp_path / "data"
    (data / "vsb_entities").mkdir(parents=True)
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(data))
    monkeypatch.setattr(V, "_VSB_STORE", data / "vsb_entities")
    monkeypatch.setattr(M, "customer_entities_path", lambda: M.root() / "customer_entities.json")
    monkeypatch.setattr(AG, "log_path", lambda: data / "access_grant_log.jsonl")
    full, who, _ = _people(monkeypatch, tmp_path, "g159", users=("a", "b", "rep"), admins=("adm",))
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"], tag="G159")
    sme = _sme(rep, vid, n=3)
    mid = sme["mid"]
    (n0, e0, _), (n1, _e1, _) = sme["people"][:2]
    r0, r1 = sme["refs"][n0], sme["refs"][n1]

    def ln(ref, memo, d, c):
        return {"account": "1", "debit_minor": d, "credit_minor": c, "currency": "GBP", "memo": memo, "source_ref": ref}
    FN._write(mid, {**FN._new(), "imports": {"fi-1": {"import_id": "fi-1", "mode": "full_history", "journals": [
        {"journal_ref": "J1", "date": "2026-01-01", "source_ref": r0,
         "lines": [ln(r0, f"paid by {n0}", 1050, 0), ln(r1, f"owed by {n1}", 0, 1050)]}]}}})
    RC._write(mid, {**RC._new(), "runs": {"rec-1": {
        "run_id": "rec-1", "kind": "ar_ageing", "exceptions": [
            {"kind": "ageing", "ref": n0, "source_refs": [r0], "expected_minor": 1, "found_minor": 2}],
        "statement": {"lines": [{"source_ref": r0, "description": f"from {n0}", "amount_minor": 1050}]}}},
        "proposals": {"mp-1": {"proposal_id": "mp-1", "statement_ref": r0, "journal_ref": r1, "status": "proposed"}}})
    PR._write(mid, {**PR._new(), "roundtrips": {"rt-1": {"id": "rt-1", "exports": [
        {"export": "contacts", "differences": [{"source_ref": r0, "field": "name", "source": n0}],
         "unaccounted": []}]}}, "runs": {"pr-1": {"id": "pr-1", "exports": [
             {"export": "contacts", "refusals": [{"source_ref": r0, "why": f"a field of {n0}"}]}]}}})
    v = BP.propose(mid, {"areas": ["Customers"], "target": {"kind": "existing"}}, by=rep)
    BP.approve(mid, v["current"]["digest"], by=rep)
    fn = EQV.BUSINESS_FUNCTIONS[0][0]
    EQV.decide(mid, fn, "RETAIN", note="the business keeps its own", by=rep)
    EQV.propose(mid, fn, "RETAIN", note="SUGGESTED-words", by=rep)
    X.plan(mid, [{"step_id": "s1", "autonomy": "A1", "records": [{"source_ref": r0, "values": {"name": n0}}]},
                 {"step_id": "s2", "autonomy": "A0", "op": "read", "after": ["s1"]}], by=rep)
    doc = X._read(mid)
    doc["steps"]["s1"].update(state="failed", reason=f"attempts capped at 3: ValueError: cannot read {n0}")
    doc["steps"]["s2"].update(state="blocked", reason=f"a predecessor (s1) is failed: attempts capped at 3: ValueError: "
                                                      f"cannot read {n0}")
    doc["steps"]["s3"] = {"step_id": "s3", "state": "planned", "after": [], "records": None, "reason": None}
    doc["approvals_used"] = {"cca-spent": "s1"}
    X._write(mid, doc)
    #  the organisation's own stores, as an import and the owner made them
    _put(data, f"org/{vid}/channels.json", {"channels": [
        {"channel_id": "ch-1", "kind": "announcements", "title": "News", "members": ["acct-1", "acct-2"], "posters": []}]})
    _put(data, f"org/{vid}/messages/ch-1/seg/000001.json", {"messages": [
        {"message_id": "msg-1", "seq": 1, "author": "acct-1", "body": "made-up news"}]})
    _put(data, f"org/{vid}/knowledge.json", {"derived": [], "records": [
        {"record_id": "kr-1", "title": "t", "state": "active", "imported": True,
         "scope": {"kind": "acl", "accounts": ["acct-1"]}}]})
    _put(data, f"org/{vid}/meetings.json", {"meetings": [
        {"meeting_id": "mt-1", "imported": True, "title": "t", "invitees": ["acct-1"]}]})
    _put(data, "people/seats.json", {vid: {"seat-1": {"kind": "person", "account_id": "acct-seat", "vsb_id": vid}}})
    return {"data": data, "who": who, "full": full, "rep": rep, "vid": vid, "mid": mid, "n0": n0, "e0": e0, "n1": n1,
            "sme": sme, "tmp": tmp_path, "fn": fn}


def _put(data, rel, doc):
    p = data / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc), encoding="utf-8")


def _made(b, by=None, name="b.zip"):
    from agentic_core.migration import bundle as B
    made = B.export({"entity": b["vid"]}, by=by or b["rep"])
    return pathlib.Path(shutil.copyfile(made["path"], b["tmp"] / name)), made["manifest"]


def _held(z):
    with zipfile.ZipFile(z) as f:
        return {n[len("files/bundle/"):-len(".jsonl")]: [json.loads(x) for x in f.read(n).decode().splitlines()]
                for n in f.namelist() if n != "MANIFEST.json"}


def test_g159_fu3455_the_bundle_carries_the_mandates_own_records_and_the_round_trip_compares_each(biz):
    from agentic_core.migration import bundle as B, restore as RS
    z, man = _made(biz)
    rows = _held(z)
    base = f"migrations/{biz['mid']}/"
    assert [r["store"] for n in MINE for r in rows[n]] == [base + x for n in MINE for x in B.RECORDS[n][0]]
    out = RS.restore(z, biz["tmp"] / "fresh", by=biz["rep"], entity=biz["vid"])
    assert out["round_trip"] == EQUAL and out["lacks"] == [] and out["left_out"] == [], out
    for rel in ("finance/finance.json", "finance/reconcile.json", "blueprint.json", "products.json"):
        assert json.loads((biz["tmp"] / "fresh" / base / rel).read_text(encoding="utf-8")) == \
            json.loads((biz["data"] / base / rel).read_text(encoding="utf-8")), rel
    #  each store of the organisation keeps its file's time, which pages order by
    old = 1_700_000_000 * 10 ** 9 + 12_000
    os.utime(biz["data"] / f"org/{biz['vid']}/channels.json", ns=(old, old))
    timed, _man = _made(biz, name="timed.zip")
    RS.restore(timed, biz["tmp"] / "timed", by=biz["rep"], entity=biz["vid"])
    assert (biz["tmp"] / f"timed/org/{biz['vid']}/channels.json").stat().st_mtime_ns == old
    #  record by record: a step's values and a failure's own words are left out, its state and spent approval carried;
    #  a decision is carried and a suggestion is not; each is listed with why
    [steps], [eq] = [r["record"] for r in rows["steps"]], [r["record"] for r in rows["equivalence"]]
    assert biz["n0"] not in json.dumps(steps) and steps["steps"]["s1"]["state"] == "failed"
    assert steps["steps"]["s1"]["reason"] == "attempts capped at 3: ValueError"
    assert steps["steps"]["s2"]["reason"].endswith("attempts capped at 3: ValueError")
    assert steps["approvals_used"] == {"cca-spent": "s1"}
    assert eq["rows"][biz["fn"]]["note"] == "the business keeps its own" and "SUGGESTED-words" not in json.dumps(eq)
    said = {(o["path"], o["why"]) for o in man["omitted"]}
    for tail, why in (("execution.json: a step's records", B.STEP_VALUES_SAID),
                      ("execution.json: a failed step's words", B.STEP_WORDS_SAID),
                      ("equivalence.json: a suggestion", B.SUGGESTION_SAID)):
        assert (base + tail, why) in said, (tail, sorted(said))
    #  the round trip compares every partition: one changed on its way back is named
    real = B.rows_of
    for n in MINE:
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(B, "rows_of", lambda s, root, n=n: {**real(s, root), n: []})
            got = RS.restore(z, biz["tmp"] / f"fresh_{n}", by=biz["rep"], entity=biz["vid"])["round_trip"]
        assert got == {"differ": [n]}, (n, got)
    #  a store too large or not whole is said, never left out unsaid; and so is a working file nobody carries
    (biz["data"] / base / "products.json").write_text("{ torn", encoding="utf-8")
    _put(biz["data"], base + "sql_cursors.json", {"made": "up"})
    with pytest.MonkeyPatch.context() as mp:
        from agentic_core.ops import snapshots as SN
        mp.setattr(SN, "verify", lambda s, by=None: {"state": "verified"})
        _z, man = _made(biz, name="torn.zip")
    said = {(o["path"], o["why"]) for o in man["omitted"]}
    assert (base + "products.json", B.UNREAD_SAID) in said and (base + "sql_cursors.json", B.OTHER_FILE_SAID) in said


def test_g159_fu3455_only_who_may_read_the_mandates_records_takes_them_in_a_bundle(biz):
    """The owner who is not the representative, and an administrator whose grant names the entity alone, read none of
    these records on their pages: none is in their bundle, and each is listed. One who may read them has them."""
    from agentic_core.auth import access_grants as AG, owner_ids as OI
    from agentic_core.migration import bundle as B, restore as RS
    p = biz["data"] / "vsb_entities" / f"{biz['vid']}.json"
    ent = json.loads(p.read_text(encoding="utf-8"))
    a, adm = biz["who"]["a"], biz["who"]["adm"]
    g = AG.request(adm, biz["vid"], ["entity"], "read", AG.PURPOSES[2], "the customer asked for their records", 2)
    AG.consent(biz["rep"], g["id"], True)
    OI.note_request("POST", False)
    p.write_text(json.dumps({**ent, "owner_id": a["username"], "owner_account_id": a["user_id"]}), encoding="utf-8")
    for by, name in ((a, "owner.zip"), (adm, "admin.zip")):
        z, man = _made(biz, by=by, name=name)
        rows = _held(z)
        assert [n for n in MINE if rows[n]] == [], (name, "carried what its reader may not read")
        #  the owner takes the imported records as their business's own; the administrator's grant names no such kind
        older = {n for n in B.OLDER if any(r.get("store") != B.CUSTOMER_LIST for r in rows[n])}
        assert older == (set(B.OLDER) if by is a else set()), (name, older)
        assert rows["organisation"]
        left = {o["path"].rsplit(biz["mid"], 1)[-1].lstrip("/") for o in man["omitted"] if o["why"] == B.NOT_YOURS_SAID}
        assert left == {x for n in MINE for x in B.RECORDS[n][0]} | (
            set() if by is a else {f": the {n} partition" for n in B.OLDER}), (name, left)
    assert RS.restore(biz["tmp"] / "owner.zip", biz["tmp"] / "f_owner", by=biz["rep"], entity=biz["vid"])[
        "round_trip"] == EQUAL
    #  a grant that names the mandate's page too: what that page reads, and no other
    g = AG.request(adm, biz["vid"], ["entity", "migration_mandate"], "read", AG.PURPOSES[2], "their records", 2)
    AG.consent(a, g["id"], True)
    rows = _held(_made(biz, by=adm, name="wide.zip")[0])
    assert [n for n in MINE if rows[n]] == ["blueprint", "steps"]
    assert rows["sources"] and len(rows["authority"]) > 1 and not (rows["data"] or rows["mappings"] or rows["assurance"])
    #  a subject erased since: the administrator's bundle holds no index to find them by, so it is never restored
    from agentic_core import retention as R
    p.write_text(json.dumps(ent), encoding="utf-8")
    z, _man = _made(biz, by=adm, name="blind.zip")
    R.erase_subject(biz["mid"], biz["sme"]["wids"][biz["n0"]], by=biz["rep"])
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, biz["tmp"] / "f_blind", by=biz["rep"], entity=biz["vid"])
    assert e.value.status == 409 and "what would tell" in str(e.value) and not (biz["tmp"] / "f_blind").exists()


def test_g159_fu3455_a_resume_by_someone_who_may_read_less_is_refused(biz):
    from agentic_core.migration import bundle as B

    class Killed(Exception):
        pass

    def kill(name, n):
        if name == "steps":
            raise Killed()
    with pytest.raises(Killed):
        B.export({"entity": biz["vid"]}, by=biz["rep"], _rows_hook=kill)
    [work] = [x for x in B.folder().iterdir() if x.name.endswith(".partial")]
    bid = json.loads((work / "progress.json").read_text(encoding="utf-8"))["bundle_id"]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(B, "authorise", lambda scope, by: {"account_id": "x", "as": "owner"})
        with pytest.raises(B.Refused) as e:
            B.export({"entity": biz["vid"]}, by=biz["who"]["b"], resume=bid)
    assert e.value.status == 409 and "may read changed" in str(e.value) and not work.exists()


def test_g159_fu3455_a_subject_erased_since_is_out_of_the_finance_and_product_rows_before_a_byte_is_written(biz):
    from agentic_core import retention as R
    from agentic_core.migration import restore as RS
    z, _man = _made(biz)
    assert biz["n0"] in json.dumps([_held(z)[n] for n in ("finance", "products")]), "the bundle must hold the subject"
    R.erase_subject(biz["mid"], biz["sme"]["wids"][biz["n0"]], by=biz["rep"])
    written = []
    with pytest.MonkeyPatch.context() as mp:
        real = RS._write_rows
        mp.setattr(RS, "_write_rows", lambda into, rows: (written.append(json.dumps(rows)), real(into, rows))[1])
        out = RS.restore(z, biz["tmp"] / "fresh", by=biz["rep"], entity=biz["vid"])
    assert out["round_trip"] == EQUAL and out["replayed"] >= 6, out
    left = "".join(p.read_text(encoding="utf-8") for p in (biz["tmp"] / "fresh").rglob("*") if p.is_file())
    for text in (written[0], left):
        assert biz["n0"] not in text and biz["e0"] not in text and biz["n1"] in text
    #  the live step graph too: the values it was given and a failure's words (the bundle holds neither)
    live = (biz["data"] / "migrations" / biz["mid"] / "execution.json").read_text(encoding="utf-8")
    assert biz["n0"] not in live and json.loads(live)["steps"]["s1"]["records"][0]["erased"] is True
    assert json.loads(live)["steps"]["s1"]["reason"] == "attempts capped at 3: ValueError"
    fin = json.loads((biz["tmp"] / "fresh/migrations" / biz["mid"] / "finance/finance.json").read_text(encoding="utf-8"))
    assert [x["debit_minor"] - x["credit_minor"] for x in fin["imports"]["fi-1"]["journals"][0]["lines"]] == [1050, -1050]


def _change(rel, fn):
    def go(b):
        p = b["data"] / rel.format(**b)
        d = json.loads(p.read_text(encoding="utf-8"))
        fn(d, b)
        p.write_text(json.dumps(d), encoding="utf-8")
    return go


def _void(b):
    from agentic_core.migration import blueprint as BP
    BP.propose(b["mid"], {"areas": ["Suppliers"], "target": {"kind": "existing"}}, by=b["rep"])


def _redecide(b):
    from agentic_core.migration import equivalence as EQV
    EQV.decide(b["mid"], b["fn"], "ARCHIVE", by=b["rep"])


ENDED = {
    "an approval of the blueprint was voided": _void,
    "a decision of the equivalence matrix was changed": _redecide,
    "an approval was spent by a step": _change("migrations/{mid}/execution.json", lambda d, b: d["approvals_used"].update(
        {"cca-new": "s3"})),
    "a step was done, stopped or taken out": _change("migrations/{mid}/execution.json", lambda d, b: d["steps"]["s3"].update(
        state="stopped_by_authority")),
    "a function was moved or returned": _change("migrations/{mid}/authority.json", lambda d, b: d["cutovers"].append({})),
    "owner was changed": _change("vsb_entities/{vid}.json", lambda d, b: d.update(owner_account_id="acct-9")),
    "a member was taken out of a channel": _change("org/{vid}/channels.json", lambda d, b: d["channels"][0][
        "members"].remove("acct-2")),
    "a message was removed": _change("org/{vid}/messages/ch-1/seg/000001.json", lambda d, b: d["messages"][0].update(
        body=None, tombstone={"by_role": "author"})),
    "a reader was taken out of a meeting": _change("org/{vid}/meetings.json", lambda d, b: d["meetings"][0].update(
        invitees=[])),
    "a knowledge record was withdrawn": _change("org/{vid}/knowledge.json", lambda d, b: d["records"][0].update(
        state="withdrawn")),
    "or a reader was taken out of it": _change("org/{vid}/knowledge.json", lambda d, b: d["records"][0]["scope"].update(
        accounts=[])),
}


def test_g159_fu3455_a_restore_brings_back_nothing_a_person_ended_since(biz):
    from agentic_core.migration import mandate as M, restore as RS
    _put(biz["data"], f"migrations/{biz['mid']}/authority.json", {"api": "x", "objects": {}, "functions": {}, "writes": [],
                                                                  "cutovers": [], "approvals_used": []})
    #  a second mandate of the same business, which the bundle carries too: revoked since, it is not made current again
    from test_g37_migration4 import _doc
    #  it has made no digest, so no key: the bundle makes one, or this installation could never restore it
    second = M.make(_doc(biz["vid"]), by=biz["rep"])["mandate_id"]
    z, man = _made(biz)
    assert sorted(man["bundle"]["mandates"]) == sorted([biz["mid"], second])
    #  a seat is what makes a member (org/membership.py), and the seats are in no bundle, so none ended comes back: a
    #  round that lists them in the retention register's stores judges them in restore._ended
    assert "acct-seat" not in json.dumps(_held(z))

    def restore(n):
        return RS.restore(z, biz["tmp"] / f"r{n}", by=biz["rep"], entity=biz["vid"])
    assert restore("_nothing_ended")["round_trip"] == EQUAL
    kept = biz["tmp"] / "kept"
    shutil.copytree(biz["data"], kept)

    def revoke(b):
        M.revoke(second, by=b["rep"], reason="made up")
    for i, (said, act) in enumerate({**ENDED, "a mandate was revoked or changed": revoke}.items()):
        act(biz)
        print("ended since:", said)
        with pytest.raises(RS.Refused) as e:
            restore(i)
        assert e.value.status == 409 and said in str(e.value) and "make a new bundle" in str(e.value), (said, str(e.value))
        assert not (biz["tmp"] / f"r{i}").exists(), said
        shutil.rmtree(biz["data"])
        shutil.copytree(kept, biz["data"])
    #  a store the live installation lost says nothing ended: the bundle is what brings it back
    (biz["data"] / f"migrations/{biz['mid']}/blueprint.json").unlink()
    assert restore("_lost")["round_trip"] == EQUAL
    #  one that is there and torn: what ended is not known
    (biz["data"] / f"migrations/{biz['mid']}/blueprint.json").write_text("{", encoding="utf-8")
    with pytest.raises(RS.Refused) as e:
        restore("_torn")
    assert e.value.status == 503 and not (biz["tmp"] / "r_torn").exists()


def test_g159_fu3455_an_older_bundle_still_opens_saying_what_it_lacks_and_no_spent_mandate_comes_back(biz):
    from agentic_core.migration import bundle as B, restore as RS
    _put(biz["data"], B.COMMERCE, {"sessions": {"cs_1": {"merchant": biz["vid"], "buyer": "acct-buyer"},
                                                "cs_2": {"merchant": "vsb-00000000ff", "buyer": "OTHER-buyer"}}})
    #  this format never carries them: the document holds other merchants' buyers, and which signed mandate was charged
    z, man = _made(biz)
    assert "OTHER-buyer" not in json.dumps(_held(z)) and (B.COMMERCE, B.COMMERCE_SAID) in {
        (o["path"], o["why"]) for o in man["omitted"]}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(B, "KIND", "bundle/1")
        mp.setattr(B, "PARTITIONS", B.KINDS["bundle/1"])
        mp.setattr(B, "COMMERCE", "not a store")
        old, man = _made(biz, name="old.zip")
    assert man["bundle"]["kind"] == "bundle/1" and sorted(_held(old)) == sorted(B.KINDS["bundle/1"])
    assert "OTHER-buyer" in json.dumps(_held(old))
    out = RS.restore(old, biz["tmp"] / "fresh", by=biz["rep"], entity=biz["vid"])
    assert out["round_trip"] == EQUAL, out
    assert [x.split(":")[0] for x in out["lacks"]] == list(MINE) and "make a new bundle" in out["lacks"][0]
    assert len(out["left_out"]) == 1 and not (biz["tmp"] / "fresh" / B.COMMERCE).exists()
    assert not (biz["tmp"] / "fresh/migrations" / biz["mid"] / "blueprint.json").exists()
    #  a kind this format never had, and an older one claiming this one's partitions, are refused
    for change in ({"kind": "bundle/9"}, {"kind": "bundle/1", "partitions": list(B.PARTITIONS)}):
        bad = json.loads(json.dumps(man))
        bad["bundle"].update(change)
        with pytest.raises(B.Refused):
            B.check_manifest(bad)


def test_g159_fu3456_an_entitys_card_names_only_what_the_lane_answers(g42):  # noqa: F811
    """Each skill of each kind of entity's card is asked through the lane, under an agreement both owners made that names
    it: a listed skill is answered, and an entity the lane never reaches lists none. No skill is one no agreement names."""
    M = g42
    from agentic_core.interop.a2a import entities as E
    from agentic_core.mcp import federation as F
    from agentic_core.migration.mandate import customer_entities_path
    M["mp"].setenv("A2A_ENTITIES", "true")
    cp = pathlib.Path(customer_entities_path())
    cp.parent.mkdir(parents=True, exist_ok=True)
    whose = {EA: "a", EB: "b", EC: "c", EK: "a", EQ: "q", ER: "b"}
    answered = {}
    for v, k in whose.items():
        asker, by = (EA, "a") if k != "a" else (EB, "b")
        agreed = None
        try:
            agreed = _in_force(M, v, asker, list(E.SKILLS), k, by)
        except F.Refused:                                  # an entity no agreement may name: its card must list nothing
            assert v in (EQ, ER), v
        if v == EC:                                        # agreed while it could be; a customer's from here on
            cp.write_text(json.dumps([{"vsb_id": EC}]), encoding="utf-8")
        card = E.card(v)
        assert E.problems(card) == [] and {s["id"] for s in card["skills"]} <= set(F.TOOLS), card
        answered[v] = {s for s in E.SKILLS if E.send(asker, v, s, principal=M["acct"][by])["status"]["state"] ==
                       "TASK_STATE_COMPLETED"}
        assert {s["id"] for s in card["skills"]} == answered[v], (v, card, answered[v])
        assert bool(card["unreachable"]) is (not answered[v]), card
        if agreed:                                         # one at a time: agreements may close no cycle
            F.revoke(agreed["id"], by={"decided_by_kind": "person", "decided_by": "an entity's owner at the terminal",
                                       "account_id": f"{M['names'][k]}-id"}, terminal_check=lambda: None)
    assert answered[EA] == answered[EB] == set(E.SKILLS) and answered[EC] == answered[EQ] == set(), answered
    assert [r["id"] for r in E.card(EC)["owner_reads"]] == [E.RIDER] and E.card(EA)["owner_reads"] == []
    assert "BM-03" in E.card(EC)["unreachable"] and E.problems({**E.card(EC), "skills": [{"id": E.RIDER}]})


def test_g159_a_backup_keeps_each_files_time_so_the_order_of_requests_is_the_same_after_a_restore(monkeypatch, tmp_path):
    """The restored Change Control store lists its requests newest first as the live one did: three made-up requests whose
    times are neither their names' order nor the order they are written back in. Run as a person runs it."""
    from agentic_core.api import change_control as CC
    data, base = tmp_path / "data", 1_700_000_000 * 10 ** 9
    #  two of them 100 microseconds apart: a time kept to the zip's two seconds would tie them
    times = {"cca-c": base + 5_000_000_000, "cca-a": base + 5_000_100_000, "cca-b": base + 1_000_000_000}
    for n, t in times.items():
        _put(data, f"change_control/{n}.json", {"cca_id": n})
        os.utime(data / f"change_control/{n}.json", ns=(t, t))
    env = {k: v for k, v in os.environ.items() if k not in ("PROJECTS_DIR", "WORKSTATION_UEG_PATH")}
    env.update(DATA_DIR=str(data), WORKSTATION_DATA_DIR=str(data), PYTHONIOENCODING="utf-8")

    def tool(*a):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/backup_stores.py"), *map(str, a)], env=env, cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8", timeout=300)
        assert r.returncode == 0, (a, r.stdout[-500:], r.stderr[-500:])
        return r.stdout

    def order(root):
        return [p.stem for p in sorted((root / "change_control").glob("*.json"), key=CC._mtime, reverse=True)]
    tool("backup", "--to", tmp_path / "out")
    [z] = (tmp_path / "out").glob("*.zip")
    said = tool("restore", z, "--into", tmp_path / "fresh")
    assert order(data) == order(tmp_path / "fresh") == ["cca-a", "cca-c", "cca-b"] and "NOT SET" not in said
    for n, t in times.items():                             # NTFS keeps 100 nanoseconds; these are whole ones
        assert (tmp_path / "fresh/change_control" / f"{n}.json").stat().st_mtime_ns == t, n
    #  an archive made before times were kept: the zip's own, in order to two seconds, and it says so
    old = tmp_path / "old.zip"
    with zipfile.ZipFile(z) as f, zipfile.ZipFile(old, "w") as w:
        for i in f.infolist():
            raw = f.read(i)
            if i.filename == "MANIFEST.json":
                m = json.loads(raw)
                for e in m["files"]:
                    del e["mtime_ns"]
                raw = json.dumps(m).encode()
            w.writestr(i, raw)
    said = tool("restore", old, "--into", tmp_path / "f_old")
    assert "before backups kept each file's time: 3 file(s)" in said and order(tmp_path / "f_old")[-1] == "cca-b"
    #  a time no disk takes is said and stops nothing
    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_stores as BS
    got = BS._set_times([{"path": "change_control/cca-a.json", "mtime_ns": 10 ** 40}], {}, tmp_path / "fresh")
    assert got == (0, ["change_control/cca-a.json"])
