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
        #  the format before the review of G159 took a row of any store that named the business
        mp.setattr(B, "entity_store", lambda rel: None if rel.startswith(("migrations/", "vsb_ent")) else "business")
        mp.setattr(B, "own_row", lambda row, vid, ent: row)
        _put(biz["data"], "support_tickets.json", {"tk-1": {"vsb_id": biz["vid"], "text": "another person's words"}})
        old, man = _made(biz, name="old.zip")
    assert man["bundle"]["kind"] == "bundle/1" and sorted(_held(old)) == sorted(B.KINDS["bundle/1"])
    assert "OTHER-buyer" in json.dumps(_held(old))
    out = RS.restore(old, biz["tmp"] / "fresh", by=biz["rep"], entity=biz["vid"])
    assert out["round_trip"] == EQUAL, out
    assert [x.split(":")[0] for x in out["lacks"]] == list(MINE) and "make a new bundle" in out["lacks"][0]
    assert len(out["left_out"]) == 2 and not (biz["tmp"] / "fresh" / B.COMMERCE).exists()
    assert not (biz["tmp"] / "fresh" / "support_tickets.json").exists()
    assert not (biz["tmp"] / "fresh/migrations" / biz["mid"] / "blueprint.json").exists()
    #  a kind this format never had, and an older one claiming this one's partitions, are refused
    for change in ({"kind": "bundle/9"}, {"kind": "bundle/1", "partitions": list(B.PARTITIONS)}):
        bad = json.loads(json.dumps(man))
        bad["bundle"].update(change)
        with pytest.raises(B.Refused):
            B.check_manifest(bad)


def _secret(n):
    return f"SECRET{n:04d}Z"


def _whole(z):
    """Everything a bundle's reader can read of it: each member's name, bytes, comment and extra field."""
    with zipfile.ZipFile(z) as f:
        return "".join([repr(f.comment)] + [f"{i.filename}{i.comment!r}{i.extra!r}" + f.read(i).decode("utf-8")
                                            for i in f.infolist()])


def test_g159_review_no_store_but_the_businesss_own_is_in_its_bundle_and_the_list_tells_nothing(biz):
    """A row naming the business put into every store the retention register names, each with words of its own: the bundle
    holds the words of the business's own stores and of no other, and what it lists as left out is the same words, with
    no count, for a business that holds none of them."""
    import re

    from agentic_core.migration import bundle as B, restore as RS
    z0, before = _made(biz, name="before.zip")
    vid, put = biz["vid"], {}
    for s in json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))["stores"]:
        for pat in s.get("lives") or ():
            if not pat.endswith((".json", ".jsonl", "/*")) or pat.startswith((
                    "migrations", "ops_snapshots", "migration_bundles", "vsb_entities", "erasure_journal", "org/{vsb_id}/",
                    "names_history", "access_grant_log")) or "**" in pat:
                continue
            rel = re.sub(r"\{[a-z_]+\}|<32 hex>", "x", pat)
            rel = (rel[:-1] + "x.json" if rel.endswith("/*") else rel).replace("*", "x")
            p, n = biz["data"] / rel, len(put)
            if p.exists() or any(q.is_file() for q in p.parents):
                continue
            put[_secret(n)] = rel
            row = {"vsb_id": vid, "text": _secret(n), "owner_account_id": biz["rep"]["user_id"]}
            _put(biz["data"], rel, row if rel.endswith("l") else {"r1": row})
    assert len(put) > 180 and {"safeguarding_queue.jsonl", "org_between/x.json", "ops_approvals.json", "ops_incidents.json",
                               "change_control/x.json", "support_tickets.json", "users.json"} <= set(put.values())
    #  the organisation's own: a private channel, and links to it from what every member reads
    ch = json.loads((biz["data"] / f"org/{vid}/channels.json").read_text(encoding="utf-8"))
    ch["channels"].append({"channel_id": "ch-hidden", "kind": "direct", "title": "HIDDEN", "members": ["acct-1", "acct-2"]})
    _put(biz["data"], f"org/{vid}/channels.json", ch)
    _put(biz["data"], f"org/{vid}/messages/ch-hidden/seg/000001.json", {"messages": [{"message_id": "m", "body": "HIDDEN"}]})
    _put(biz["data"], f"org/{vid}/messages/ch-1/seg/000001.json", {"messages": [
        {"message_id": "msg-1", "seq": 1, "body": "news", "links": [{"kind": "channel", "id": "ch-hidden"},
                                                                    {"kind": "channel", "id": "ch-1"}]}]})
    _put(biz["data"], f"org/{vid}/challenges.json", {"challenges": [{"title": "c", "links": [
        {"kind": "channel", "id": "ch-hidden"}], "milestones": [{"by": "HIDDEN"}]}]})
    _put(biz["data"], f"org/{vid}/concerns.json", {"concerns": [{"text": "HIDDEN"}]})
    z, man = _made(biz)
    text = _whole(z)
    held = {rel for s, rel in put.items() if s in text}
    #  written out here, never read from the module: a store let in later is let in by a person who changes this too
    assert held <= {
        "agreement_parties.json", "agreements.json", "assembly_specifications.json", "assets.json", "business_plans/x.json",
        "composition_runs.json", "customers/x.json", "deliverables.json", "economy/x.json", "economy_funding/x.json",
        "economy_invoices.json", "economy_obligations/x.json", "economy_venture_funding_share.json",
        "economy_ventures_portfolio.json", "entity_assets.json", "entity_profiles/x.json", "entity_signatures.json",
        "entity_specialists.json", "genesis_journeys/x.json", "journey_artefacts/x.json", "living_vsbs.json", "marketplace/x.json",
        "org/organisation_designs.json", "people/imported.json", "pricing_choices.json", "pricing_terms_kept.json",
        "projects/x.json", "resource_compositions.json", "revenue_events.json", "swarm_cascades.json",
        "vsb_assurance/x.json", "vsb_compliance_history.json", "vsb_contracts.json",
        "vsb_repos/x.json"}, sorted(held)
    assert {"living_vsbs.json", "vsb_contracts.json", "deliverables.json", "people/imported.json"} <= held
    assert "HIDDEN" not in text and "ch-hidden" not in text and "concerns" not in text.replace("concerns_entity", "")
    assert '"id":"ch-1"' in text and '{"id":null,"kind":"channel"}' in text
    assert man["omitted"] == before["omitted"], "the list says what this business holds"
    assert {w for w, _y in B.FIXED_SAID} <= {o["path"] for o in man["omitted"] if o["count"] == 0}
    assert RS.restore(z, biz["tmp"] / "fresh", by=biz["rep"], entity=vid)["round_trip"] == EQUAL


def test_g159_review_a_shared_list_gives_up_the_businesss_rows_alone_and_only_its_owners(biz):
    """Many businesses' rows in one list, and a row another person made for this one."""
    ent = json.loads((biz["data"] / f"vsb_entities/{biz['vid']}.json").read_text(encoding="utf-8"))
    mine = {"vsb_id": biz["vid"], "owner_id": ent["owner_id"], "owner_account_id": ent["owner_account_id"]}
    other = "vsb-00000000ff"
    _put(biz["data"], "pricing_choices.json", {"choices": [{"choice_id": "c1", "vsb_id": biz["vid"]},
                                                           {"choice_id": "OTHERS", "vsb_id": other}]})
    _put(biz["data"], "living_vsbs.json", {biz["vid"]: {"name": "MINE"}, other: {"name": "OTHERS", "seen": biz["vid"]}})
    _put(biz["data"], "deliverables.json", [{"id": "d1", **mine}, {"id": "OTHERS", **mine, "owner_account_id": "acct-b"},
                                            {"id": "OTHERS", "vsb_id": other, "note": biz["vid"],
                                             "part": {"vsb_id": biz["vid"], "of": "OTHERS"}}])
    z, _man = _made(biz)
    text = _whole(z)
    assert "OTHERS" not in text and other not in text and "MINE" in text and '"c1"' in text and '"d1"' in text
    #  an administrator whose grant covers the entity alone: its record, none of its other stores or its people's words,
    #  and of the access log their own lines
    from agentic_core.auth import access_grants as AG, owner_ids as OI
    adm = biz["who"]["adm"]
    (biz["data"] / "access_grant_log.jsonl").write_text(json.dumps(
        {"entity": biz["vid"], "grantee": "acct-OTHERS", "kind": "entity", "op": "read"}) + "\n", encoding="utf-8")
    OI.note_request("POST", False)
    g = AG.request(adm, biz["vid"], ["entity"], "read", AG.PURPOSES[2], "the customer asked for their records", 2)
    AG.consent(biz["rep"], g["id"], True)
    z, _man = _made(biz, by=adm, name="adm.zip")
    rows = _held(z)
    assert [r["store"] for r in rows["organisation"]] == [f"vsb_entities/{biz['vid']}.json"] and rows["security"]
    assert "acct-OTHERS" not in _whole(z) and "acct-OTHERS" in _whole(_made(biz, name="mine.zip")[0])


def test_g159_review_a_persons_own_bundle_never_says_a_safety_record_names_them(biz):
    """A child's words to the safeguarding lead name the guardian too: the guardian's bundle neither holds nor lists it."""
    from agentic_core.migration import bundle as B
    rep = biz["rep"]["user_id"]
    before = B.export({"person": rep}, by=biz["rep"])["manifest"]["omitted"]
    row = json.dumps({"guardian_id": rep, "child_id": biz["who"]["a"]["user_id"], "text": "TOLD"}) + "\n"
    alone = json.dumps({"about": rep, "text": "TOLD"}) + "\n"
    (biz["data"] / "safeguarding_queue.jsonl").write_text(row + alone, encoding="utf-8")
    _put(biz["data"], "qep_moderation.json", {"cases": [{"subject": rep, "words": "TOLD"}]})
    _put(biz["data"], "handoffs/h.json", {"to": rep, "from": biz["who"]["a"]["user_id"], "text": "TOLD"})
    _put(biz["data"], "org_between/x__y.json", {"by": rep, "text": "TOLD"})
    made = B.export({"person": rep}, by=biz["rep"])
    assert "TOLD" not in _whole(made["path"]) and made["manifest"]["omitted"] == before


ENDED_ROWS = {                                             # store: (as the bundle holds it, what ends it in the live store)
    "entity_specialists.json": (lambda v: {v: [{"id": "sp-1", "role": "r"}]}, lambda d, v: d[v][0].update(retired_at="now")),
    "vsb_contracts.json": (lambda v: [{"contract_id": "c-0", "client_vsb": v, "status": "active"},
                                      {"contract_id": "c-1", "client_vsb": v, "status": "active"}],
                           lambda d, v: d[1].update(status="cancelled")),
    "agreements.json": (lambda v: [{"id": "agr-1", "concerns_entity": v, "state": "in force"}],
                        lambda d, v: d[0].update(state="terminated")),
    "economy_invoices.json": (lambda v: {"invoices": {"inv-1": {"issuer_vsb": v, "state": "approved"}}},
                              lambda d, v: d["invoices"]["inv-1"].update(state="withdrawn")),
    "marketplace/l1.json": (lambda v: {"id": "l1", "vsb_id": v, "status": "listed"},
                            lambda d, v: d.update(status="delisted"))}


@pytest.mark.parametrize("rel", sorted(ENDED_ROWS))
def test_g159_review_a_record_of_the_businesss_own_stores_ended_since_refuses_the_bundle(biz, rel):
    from agentic_core.migration import restore as RS
    doc, end = ENDED_ROWS[rel][0](biz["vid"]), ENDED_ROWS[rel][1]
    for r in doc if isinstance(doc, list) else [doc]:       # a row a person makes names them (their page's rule)
        if rel.startswith(("agreements", "marketplace")):
            r["owner_account_id"] = biz["rep"]["user_id"]
    _put(biz["data"], rel, doc)
    z, _man = _made(biz)
    assert RS.restore(z, biz["tmp"] / "f0", by=biz["rep"], entity=biz["vid"])["round_trip"] == EQUAL
    end(doc, biz["vid"])
    _put(biz["data"], rel, doc)
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, biz["tmp"] / "f1", by=biz["rep"], entity=biz["vid"])
    assert e.value.status == 409 and "ended or withdrawn" in str(e.value) and not (biz["tmp"] / "f1").exists()
    (biz["data"] / rel).write_text("{", encoding="utf-8")
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, biz["tmp"] / "f2", by=biz["rep"], entity=biz["vid"])
    assert e.value.status == 503


def test_g159_review2_no_count_time_or_folder_of_the_platforms_is_in_a_bundle(biz):
    """The second review: what else happened on the platform is not read from a bundle. Before, the manifest listed every
    account's erasure, a shared list's file time told when another business wrote, a manifest held the server's folder."""
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B, restore as RS
    vid, rep = biz["vid"], biz["rep"]["user_id"]
    lines = [{"event": "erased", "id": f"ej-OTHER{i}"} for i in range(3)] + [
        {"event": "subject_erased", "id": "ej-OTHERS", "mandate_id": "mdt-another"}]
    _put(biz["data"], "revenue_events.json", [{"id": "rev-1", "vsb_id": vid}, {"id": "rev-2", "vsb_id": "vsb-00000000ff"}])
    _put(biz["data"], f"economy/{vid}.json", {"vsb_id": vid})
    _put(biz["data"], f"vsb_repos/{vid}.manifest.json", {"vsb_id": vid, "repo_root": str(biz["data"] / "vsb_repos" / vid)})
    _put(biz["data"], f"vsb_board_packs/{vid}/latest.json", {"vsb_id": vid, "narrative": "MY-PACK"})
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(EP, "read_journal", lambda strict=False: list(lines))
        z, man = _made(biz)
        text = _whole(z)
        assert "ej-OTHER" not in text and isinstance(man["bundle"]["accounts_erased_before"], str)
        assert man["bundle"]["erasures_before"] == []
        one, two = (_made(biz, name=f"{n}.zip")[1]["bundle"]["accounts_erased_before"] for n in "xy")
        assert one != two, "two bundles say whether an account was erased between them"
        p = B.export({"person": rep}, by=biz["rep"])["manifest"]["bundle"]
        assert p["register_walk"] is True, "how many files the platform holds"
        assert RS.restore(z, biz["tmp"] / "f0", by=biz["rep"], entity=vid)["round_trip"] == EQUAL
        lines.append({"event": "erased", "id": "ej-new"})
        with pytest.raises(RS.Refused) as e:
            RS.restore(z, biz["tmp"] / "f1", by=biz["rep"], entity=vid)
        assert e.value.status == 409 and "account's erasure" in str(e.value)
    [times] = [r["times"] for r in _held(z)["recovery"] if "times" in r]
    assert f"economy/{vid}.json" in times and "revenue_events.json" not in times
    assert str(biz["data"]) not in text and B.FOLDER_SAID + f"/vsb_repos/{vid}" in text.replace("\\\\", "/")
    assert "MY-PACK" in text, "the business's own board packs, where vsb.py writes them"


def test_g159_review2_a_customer_business_named_deep_in_a_large_record_keeps_it_out(biz):
    """owner_ids.named_entity_ids stops at a depth and a count, which a bundle may not."""
    from agentic_core.migration import mandate as M
    other = "vsb-00000000ff"
    cp = pathlib.Path(M.customer_entities_path())
    cp.write_text(json.dumps(json.loads(cp.read_text(encoding="utf-8")) + [{"vsb_id": other}]), encoding="utf-8")
    deep = {"memo": f"DEEP {other}"}
    for _ in range(10):
        deep = {"x": deep}
    _put(biz["data"], "revenue_events.json", [{"id": "r1", "vsb_id": biz["vid"], "d": deep},
                                              {"id": "r2", "vsb_id": biz["vid"], "d": [0] * 21000 + [f"DEEP {other}"]},
                                              {"id": "r3-MINE", "vsb_id": biz["vid"]}])
    text = _whole(_made(biz)[0])
    assert "DEEP" not in text and other not in text and "r3-MINE" in text


def test_g159_review2_an_imported_channel_tells_nothing_of_what_was_said_in_it_since(biz):
    from agentic_core.migration import restore as RS
    vid, d = biz["vid"], biz["data"]
    ch = json.loads((d / f"org/{vid}/channels.json").read_text(encoding="utf-8"))
    ch["channels"].append({"channel_id": "ch-imp", "kind": "group", "imported": True, "title": "t", "members": []})
    _put(d, f"org/{vid}/channels.json", ch)
    base = f"org/{vid}/messages/ch-imp/"
    _put(d, base + "head.json", {"format": "log/2", "seg_size": 2, "seq": 907, "marks": {}})
    _put(d, base + "seg/000001.json", {"messages": [{"message_id": "m1", "seq": 1, "imported": True, "body": "OLD"},
                                                    {"message_id": "m-SINCE", "seq": 2, "body": "SINCE"}]})
    _put(d, base + "seg/000002.json", {"messages": [{"message_id": "m-SINCE2", "seq": 907, "body": "SINCE"}]})
    _put(d, base + "ids/aa.json", {"ids": {"m1": 1, "m-SINCE": 2}})
    _put(d, base + "ids/bb.json", {"ids": {"m-SINCE2": 907}})
    z, _man = _made(biz)
    text = _whole(z)
    assert "OLD" in text and "SINCE" not in text
    assert [r["record"]["seq"] for r in _held(z)["organisation"] if r["store"] == base + "head.json"] == [1]
    assert {r["store"][len(base):] for r in _held(z)["organisation"] if r["store"].startswith(base)} == {
        "head.json", "seg/000001.json", "ids/aa.json"}
    assert RS.restore(z, biz["tmp"] / "f0", by=biz["rep"], entity=vid)["round_trip"] == EQUAL


def test_g159_review2_a_row_nobody_owns_is_the_administrators_never_the_businesss(biz):
    """projects/api.py: a project made before ownership existed names nobody and "never leaked to a tenant"."""
    _put(biz["data"], "swarm_cascades.json", [{"id": "NOBODYS", "vsb_id": biz["vid"], "owner_id": None},
                                              {"id": "NOBODYS", "vsb_id": biz["vid"], "owner_account_id": None},
                                              {"id": "MINE", "vsb_id": biz["vid"], "owner_id": "x",
                                               "owner_account_id": biz["rep"]["user_id"]}])
    text = _whole(_made(biz)[0])
    assert "NOBODYS" not in text and "MINE" in text


def test_g159_review2_a_persons_bundle_names_no_other_person_and_no_store_that_names_them(biz):
    """Another person by their account's name, or inside words, or as a key; a customer business's record of them. G186
    (FU-3516, the Owner's ruling of 2026-12-26): the person's own record that names them is carried, without their part."""
    import sqlite3
    from agentic_core.migration import bundle as B, mandate as M
    me, a, b = biz["rep"], biz["who"]["a"], biz["who"]["b"]
    db = biz["data"] / "interactions.db"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE logs (owner_id TEXT, user_query TEXT)")
    con.executemany("INSERT INTO logs VALUES (?, ?)", [(b["username"], "x")] * 41 + [(me["username"], "MY-PROMPT")])
    con.commit()
    con.close()
    before = B.export({"person": me["user_id"]}, by=me)["manifest"]["omitted"]
    cp = pathlib.Path(M.customer_entities_path())
    other = "vsb-00000000ff"
    cp.write_text(json.dumps(json.loads(cp.read_text(encoding="utf-8")) + [{"vsb_id": other}]), encoding="utf-8")
    deep = {"by": a["user_id"], "words": "THEIRS"}
    for _ in range(14):
        deep = {"x": deep}
    _put(biz["data"], "support_tickets.json", [
        {"id": "t1", "user_id": me["username"], "query": "MY-WORDS", "role": "admin"},
        {"id": "t2", "user_id": me["username"], "messages": [{"by": a["username"], "words": "THEIRS"}]},
        {"id": "t3", "user_id": me["username"], "query": f"THEIRS: {a['user_id']} said so"},
        {"id": "t4", "user_id": me["username"], "answer": {a["username"]: "THEIRS"}},
        {"id": "t5", "user_id": me["username"], "query": "MINE-BESIDE", "answer": deep, "history": [
            {"by": a["username"], "words": "THEIRS"}, {"by": f"user:{me['username']}", "state": "MY-STATE"}]},
        {"id": "t6", "user_id": me["username"], "query": "ALSO-MINE", "words": "THEIRS: a field no rule names"}])
    _put(biz["data"], "ops_incidents.json", [{"id": "i1", "account": me["user_id"], "vsb_id": other, "words": "THEIRS"}])
    made = B.export({"person": me["user_id"]}, by=me)
    text = _whole(made["path"])
    assert "THEIRS" not in text and "MY-WORDS" in text and "MY-PROMPT" in text and "ALSO-MINE" in text
    assert "MINE-BESIDE" in text and "MY-STATE" in text and '"t2"' in text, "a record of theirs was left out for whom it names"
    assert a["username"] not in text and a["user_id"] not in text and other not in text
    assert "ops_incidents" not in text and made["manifest"]["omitted"] == before, "the list names the store"
    assert "sqlite:logs:1" in text and "sqlite:logs:42" not in text, "how many rows others hold"


def test_g159_review2_a_restore_stopped_half_way_leaves_nothing_and_never_another_businesss_record(biz):
    from agentic_core.migration import bundle as B, restore as RS
    z, _man = _made(biz)
    into = biz["tmp"] / "half"
    for name in ("_set_times", "_write_rows"):
        with pytest.MonkeyPatch.context() as mp:
            real = getattr(RS, name)

            def full(*a, real=real):
                real(*a)
                raise OSError(28, "No space left on device")
            mp.setattr(RS, name, full)
            with pytest.raises(OSError):
                RS.restore(z, into, by=biz["rep"], entity=biz["vid"])
        assert not into.exists() and [p for p in biz["tmp"].iterdir() if "restoring" in p.name] == [], name
    into.mkdir()                                            # an empty folder there already; and one filled meanwhile
    assert RS.restore(z, into, by=biz["rep"], entity=biz["vid"])["round_trip"] == EQUAL
    late = biz["tmp"] / "late"
    with pytest.MonkeyPatch.context() as mp:
        real = RS._set_times
        mp.setattr(RS, "_set_times", lambda *a: (real(*a), late.mkdir(), (late / "theirs").write_text("x")))
        with pytest.raises(RS.Refused) as e:
            RS.restore(z, late, by=biz["rep"], entity=biz["vid"])
    assert e.value.status == 409 and [p.name for p in late.iterdir()] == ["theirs"]
    #  an older bundle's row of another business's own record
    other = {"store": "vsb_entities/vsb-00000000ff.json", "key": None, "record": {"parent": biz["vid"]}}
    assert B.own_row(other, biz["vid"], {}) is None


def test_g159_review2_a_broken_archive_is_refused_in_words_wherever_it_is_broken(biz):
    from agentic_core.migration import restore as RS
    z, _man = _made(biz)
    raw, bad = z.read_bytes(), biz["tmp"] / "bad.zip"
    step = max(1, len(raw) // 150)
    for i in range(4, len(raw), step):
        for data in (raw[:i], raw[:i] + bytes([raw[i] ^ 0xFF]) + raw[i + 1:]):
            bad.write_bytes(data)
            try:
                RS.restore(bad, biz["tmp"] / "f_bad", by=biz["rep"], entity=biz["vid"])
            except RS.Refused:
                assert not (biz["tmp"] / "f_bad").exists()
            else:                                           # a byte nobody reads (an attribute, a time): the bundle as made
                shutil.rmtree(biz["tmp"] / "f_bad")


@pytest.mark.parametrize("rel,doc,end", [
    ("living_vsbs.json", lambda v: {v: {"name": "n"}, "vsb-00000000ff": {}}, lambda d, v: d.pop(v)),
    ("vsb_contracts.json", lambda v: [{"id": "ctr-1", "client_vsb": v, "status": "accepted"}], lambda d, v: d.clear()),
    ("vsb_contracts.json", lambda v: [{"id": "ctr-1", "client_vsb": v, "status": "accepted"}],
     lambda d, v: d[0].update(status="settled")),
    ("vsb_contracts.json", lambda v: [{"id": "ctr-1", "client_vsb": v, "status": "offered"}],
     lambda d, v: d[0].update(status="declined"))])
def test_g159_review2_a_settled_or_declined_contract_and_a_business_off_the_roster_stay_so(biz, rel, doc, end):
    from agentic_core.migration import restore as RS
    d = doc(biz["vid"])
    _put(biz["data"], rel, d)
    z, _man = _made(biz)
    end(d, biz["vid"])
    _put(biz["data"], rel, d)
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, biz["tmp"] / "f1", by=biz["rep"], entity=biz["vid"])
    assert e.value.status == 409 and not (biz["tmp"] / "f1").exists()


def test_g159_review2_a_store_added_tomorrow_is_out_of_a_businesss_bundle_until_it_is_named(biz):
    from agentic_core import retention
    reg = retention.load_register()
    new = ("tomorrow.json", "economy/deep/tomorrow.json", f"org/{biz['vid']}/tomorrow.json", f"tomorrow/{biz['vid']}.json")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(retention, "load_register", lambda *a: {**reg, "stores": reg["stores"] + [
            {"store": "tomorrow", "lives": list(new)}]})
        before = _made(biz, name="t0.zip")[1]["omitted"]
        for rel in new:
            _put(biz["data"], rel, {"vsb_id": biz["vid"], "owner_account_id": biz["rep"]["user_id"], "words": "TOMORROWS"})
        from agentic_core.migration import bundle as B
        z, man = _made(biz)
        assert set(new) <= set(B._files(biz["data"])), "the walk must reach them"
    assert "TOMORROWS" not in _whole(z) and man["omitted"] == before


def test_g159_review2_who_may_ask(biz):
    """A former representative and former owner, a person of another business, an administrator with no grant, one whose
    grant ended, an issued key's identity, a model, nobody."""
    from agentic_core.auth import access_grants as AG, owner_ids as OI
    from agentic_core.migration import bundle as B
    vid, who = biz["vid"], biz["who"]

    def refused(by):
        with pytest.raises(B.Refused) as e:
            B.export({"entity": vid}, by=by)
        assert e.value.status in (403, 404) and vid not in str(e.value), by
    for by in (who["a"], who["adm"], None, {}, {"username": "svc", "user_id": "svc", "role": "service"},
               {"username": "biobus", "user_id": "biobus", "role": "admin"},
               {**biz["rep"], "account_kind": "service"}):
        refused(by)
    OI.note_request("POST", True)                           # the owner's own issued key
    refused(biz["rep"])
    OI.note_request("POST", False)
    g = AG.request(who["adm"], vid, ["entity"], "read", AG.PURPOSES[2], "the customer asked for their records", 2)
    AG.consent(biz["rep"], g["id"], True)
    assert B.export({"entity": vid}, by=who["adm"])
    AG.revoke(biz["rep"], g["id"])
    refused(who["adm"])
    p = biz["data"] / "vsb_entities" / f"{vid}.json"
    ent = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps({**ent, "owner_id": who["a"]["username"], "owner_account_id": who["a"]["user_id"]}),
                 encoding="utf-8")
    refused(biz["rep"])                                     # its owner once, and still its mandate's representative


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


def test_w3525_p16_25_is_marked_on_its_three_clauses_and_nothing_of_it_waits_unsaid():
    """P16.25 ACCEPT: (1) every attack row names its guard; (2) each of the five levels is verified or not assessed, with
    its basis (as the served run in the tester sandbox recorded them); (3) every P16 build item is listed before P5.22.
    The item is marked only so; the rows that wait for the Owner are on the Owner's list, and none is on the item."""
    import re

    from agentic_core import plan_followups as pf

    def read(p):
        return json.loads((ROOT / p).read_text(encoding="utf-8"))
    #  (1)
    tests = {m for p in (ROOT / "integration_tests").glob("test_*.py")
             for m in re.findall(r"^(?:async )?def (test_\w+)", p.read_text(encoding="utf-8"), re.M)}
    rows = read("docs/ATTACK_CENSUS.json")["partitions"]["MIGRATION_ATTACKS"]["rows"]
    assert len(rows) >= 93
    for r in rows:
        assert r["driven_by"] and any(t.startswith(r["driven_by"]) for t in tests), (1, r["id"])
    #  (2) the names are the Command Centre's five, and none is said without a basis
    [got] = [j["levels"] for j in read("docs/REFERENCE_JOURNEYS.json")["served"]["journeys"] if j["id"] == "R"]
    levels = list(got.values()) if isinstance(got, dict) else got
    assert len(levels) == 5, (2, got)
    for said in levels:
        assert re.search(r"(verified true|not assessed): \S.{9,}", str(said)), (2, said)
    #  (3) each build item of the phase, opened alone, is held before the audit; and the plan as it stands lists none after
    fable = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    items = {i["slot"]: i for i in pf.plan_items(fable) if i["slot"].startswith("P16.")}
    build = [s for s in items if f"\n {s} " in fable and "before the final audit" in " ".join(
        pf._item_blocks(pf.delivery_plan_body(fable))[s].split())]
    assert len(build) == 32, (3, len(build))
    for s in build:
        assert s in pf.ORDERED_AFTER_ITEMS["P5.22"] and s not in pf.ORDERED_AFTER_AUDIT["P5.22"], (3, s)
    #  marked, with nothing left on it, and what waits for a real export said where it waits
    reg = {r["id"]: r for r in read("docs/FOLLOWUPS.json")["items"]}
    assert items["P16.25"]["done_by"] == "W3525" == reg["FU-2380"]["closed_by"]
    assert [r["id"] for r in reg.values() if r["slot"] == "P16.25" and r["status"] == "open"] == []
    for i in ("FU-2750", "FU-2846", "FU-3010", "FU-3011"):
        assert reg[i]["status"] != "open" or reg[i]["slot"] == "OWNER" and "P16.26" in reg[i]["slot_source"], i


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


# ── FU-3515: a person's own bundle takes a store by its rule alone, and says what it leaves out ──────────────────────

def _rows_of_rules(root, uid, name, word, more=()):
    """A row of one person in every store PERSON_STORES names, as its rule reads whose it is: each field it carries, and a
    field no rule names, in this person's own word. Rows of a store many people share are added to what it holds."""
    import sqlite3
    from agentic_core.migration import bundle as B
    keys = B._keys_of(uid, [name])
    learner = next(k for k, n in keys.items() if n == name)
    digest = next(k for k, n in keys.items() if n == name and k != learner)
    for i, (pat, at, by, fields) in enumerate(B.PERSON_STORES):
        doc = {f: f"{word}-{i}-{f}" for f in fields or ("all",)}
        doc.update({"created_at": "2026-12-02T00:00:00Z", "a_new_field": f"{word}-UNNAMED", **dict(more)})
        doc.update({"state": "released"} if pat == "care/holds.json" else {})       # a score is carried once released
        stem = f"{word.lower()}{i}"
        for f in by:
            who = uid if f.endswith("_id") and f not in ("owner_id", "user_id", "creator_id") else name
            if f == B.FILE:
                stem = uid if pat.startswith("notifications") else digest if pat.startswith("children") else name
            elif "|" in f:
                doc.update({f.split("|")[0]: f.split("|")[1] + who, f"{f.split('|')[0]}_verified": True})
            elif "." in f:
                doc[f.split(".")[0]] = {f.split(".")[1]: who}
            elif f != B.KEY:
                doc[f] = who
        rel = pat.replace("*", stem)
        p = root / rel
        if rel.endswith(".db"):
            con = sqlite3.connect(str(p))
            cols = sorted(set(doc) - {"created_at"})
            con.execute(f"CREATE TABLE IF NOT EXISTS logs ({', '.join(cols)})")
            con.execute(f"INSERT INTO logs ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [doc[c] for c in cols])
            con.commit()
            con.close()
            continue
        if "*" in pat:
            _put(root, rel, doc)
            continue
        held = json.loads(p.read_text(encoding="utf-8")) if p.exists() else ({} if at or B.KEY in by else [])
        if B.KEY in by:
            (held.setdefault(at, {}) if at else held)[uid if pat.startswith("sign_in") else name] = doc
        elif at:
            held.setdefault(at, []).append(doc)
        else:
            held.append(doc)
        _put(root, rel, held)


def _person(b, by=None, name="p.zip"):
    from agentic_core.migration import bundle as B
    made = B.export({"person": (by or b["rep"])["user_id"]}, by=by or b["rep"])
    return pathlib.Path(shutil.copyfile(made["path"], b["tmp"] / name)), made["manifest"]


def test_g159_fu3515_a_persons_bundle_holds_every_named_stores_own_rows_and_named_fields_and_no_one_elses(biz):
    from agentic_core.migration import bundle as B, restore as RS
    me, b = biz["rep"], biz["who"]["b"]
    before = _person(biz, name="p0.zip")[1]["omitted"]
    _rows_of_rules(biz["data"], me["user_id"], me["username"], "MINE")
    _rows_of_rules(biz["data"], b["user_id"], b["username"], "THEIRS")
    z, man = _person(biz)
    text = _whole(z)
    missing = [(r[0], f) for i, r in enumerate(B.PERSON_STORES) for f in r[3] or ("all",)
               if f not in ("created_at", "metadata", "given_by_verified") and f not in r[2]
               and (r[0], f) != ("care/holds.json", "state") and f"MINE-{i}-{f}\"" not in text]
    assert missing == []
    assert "THEIRS" not in text and "UNNAMED" not in text.replace("MINE-UNNAMED", "", sum(r[3] is None for r in B.PERSON_STORES))
    assert man["omitted"] == before, "what is left out is said the same whatever is held"
    assert RS.restore(z, biz["tmp"] / "p", by=me)["round_trip"] == EQUAL


def test_g159_fu3515_every_register_store_has_a_rule_or_a_reason_and_the_bundle_says_each_reason(biz):
    from agentic_core import retention
    from agentic_core.migration import bundle as B
    for scope in ("person", "entity"):
        assert B.census(scope) == ([], []), ("a store in the retention register with neither a rule nor a recorded reason: "
                                             "name it in PERSON_STORES or in LEFT_OUT (agentic_core/migration/bundle.py)", scope)
    left = [p for row in B.LEFT_OUT.values() for p in row[3]]
    assert len(left) == len(set(left))
    assert [p for p in left if any(B.person_rules(x) for x in B._samples(p))] == [], "both a rule and a reason to be out"
    assert [p for k, row in B.LEFT_OUT.items() for p in row[3] if k != "business"
            and any(B.entity_store(x) for x in B._samples(p))] == []
    _z, man = _person(biz)
    said = {o["path"]: o["why"] for o in man["omitted"]}
    for label, why, business, _stores in B.LEFT_OUT.values():
        assert said[label] == why and B.ASK in why and len(why) <= 300     # the page shows 300 (api/migrations.py)
        assert business is None or business in [w for _l, w in B.FIXED_SAID]
    for what, why in B.PERSON_FIELDS_OUT:
        assert said[what] == why and B.ASK in why
    from agentic_core.api.migrations import OMITTED_ROWS_MOST
    assert len(man["omitted"]) <= OMITTED_ROWS_MOST
    #  every store the erasure takes a person out of is carried, or left out under a reason that is not "no person's"
    platform = set(B.LEFT_OUT["platform"][3])
    assert [e["lives"] for e in retention.load_register()["stores"] if "account's" in str((e.get("erasure") or {}).get("key"))
            and platform & set(e["lives"])] == []


def test_g159_fu3515_a_store_added_tomorrow_is_out_said_and_red_with_a_second_persons_rows_in_it(biz):
    from agentic_core import retention
    from agentic_core.migration import bundle as B
    reg, me, b = retention.load_register(), biz["rep"], biz["who"]["b"]
    new = ("tomorrow.json", "tomorrow/*", "economy/deep/tomorrow.json")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(retention, "load_register", lambda *a: {**reg, "stores": reg["stores"] + [
            {"store": "tomorrow", "lives": list(new)}]})
        rows = [{"owner_id": p["username"], "owner_account_id": p["user_id"], "text": "TOMORROWS"} for p in (me, b)]
        _put(biz["data"], "tomorrow.json", rows)
        _put(biz["data"], f"tomorrow/{me['user_id']}.json", rows[0])
        _put(biz["data"], "economy/deep/tomorrow.json", {me["user_id"]: rows[0], b["user_id"]: rows[1]})
        assert {"tomorrow.json", f"tomorrow/{me['user_id']}.json"} <= set(B._files(biz["data"])), "the walk must reach them"
        assert B.census("person")[0] == B.census("entity")[0] == list(new)
        z, man = _person(biz)
        said = {o["path"]: o["why"] for o in man["omitted"]}
        assert "TOMORROWS" not in _whole(z)
        assert all("not included" in said[f"{p}: this kind of record"] and B.ASK in said[f"{p}: this kind of record"]
                   for p in new)
        assert all(f"{p}: this kind of record" in {o["path"] for o in _made(biz)[1]["omitted"]} for p in new)


def test_g159_fu3515_a_rule_or_a_reason_taken_away_leaves_the_store_out_says_so_and_is_red(biz):
    from agentic_core.migration import bundle as B
    me = biz["rep"]
    _rows_of_rules(biz["data"], me["user_id"], me["username"], "MINE")
    for pat in sorted({r[0] for r in B.PERSON_STORES}):
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(B, "PERSON_STORES", tuple(r for r in B.PERSON_STORES if r[0] != pat))
            red = B.census("person")[0]
            assert len(red) == 1 and (red[0].split("*")[0].split("{")[0]) == pat.split("*")[0], (pat, red)
            assert list(B.person_partitions(biz["data"], me["user_id"], [me["username"]], (set(), set()), {}, {})["data"])
            if pat in ("support_tickets.json", "projects/*.json"):
                z, man = _person(biz)
                assert pat.split("*")[0].rstrip("/") not in "".join(json.dumps(r) for r in _held(z)["data"])
                assert f"{red[0]}: this kind of record" in {o["path"] for o in man["omitted"]}
    for kind, row in B.LEFT_OUT.items():
        for p in row[3][:3]:
            with pytest.MonkeyPatch.context() as mp:
                mp.setitem(B.LEFT_OUT, kind, (*row[:3], tuple(x for x in row[3] if x != p)))
                assert p in B.census("person")[0] or p.startswith("people/"), p
    for table in ("ENTITY_STORES", "MADE_BY"):
        for pat in getattr(B, table):
            with pytest.MonkeyPatch.context() as mp:
                mp.setattr(B, table, tuple(x for x in getattr(B, table) if x != pat))
                red = B.census("entity")[0]
                assert red or any(B.person_rules(x) for x in B._samples(pat)) or pat in (
                    "economy_funding/*.json", "economy_obligations/*.json"), pat


def test_g159_fu3515_a_name_an_earlier_account_held_brings_none_of_its_records(biz, monkeypatch):
    """The name was another account's until 1 November; the account that holds it now was made on the 29th."""
    from agentic_core.auth import names
    from agentic_core.migration import bundle as B
    me = biz["rep"]
    monkeypatch.setattr(names, "removed_record", lambda n: {"user_id": "earlier-id", "username": n, "at":
                        "2026-11-01T00:00:00Z"} if n == me["username"] else None)
    who = me["username"]
    _put(biz["data"], "support_tickets.json", [
        {"id": "t1", "user_id": who, "query": "EARLIER", "created_at": "2026-10-01T00:00:00Z"},
        {"id": "t2", "user_id": who, "query": "EARLIER, NO TIME"},
        {"id": "t3", "user_id": who, "query": "MINE-NOW", "created_at": "2026-12-01T00:00:00Z"},
        {"id": "t4", "user_id": who, "query": "EARLIER, BOUND", "created_at": "2026-12-01T00:00:00Z",
         "owner_account_id": "earlier-id"}])
    _put(biz["data"], "work_budget.json", {"owners": {who: {"vsbs": "EARLIER"}}})
    z, man = _person(biz)
    text = _whole(z)
    assert "MINE-NOW" in text and "EARLIER" not in text
    assert B.EARLIER_SAID in [o["why"] for o in man["omitted"]]


#  fields the platform's writers keep that a rule leaves out on purpose, each said by PERSON_FIELDS_OUT
OUT_ON_PURPOSE = {"care/holds.json": {"score", "reviewer", "note", "reviewed_by", "reviewer_account_id"}}


def test_g159_fu3515_the_rules_name_every_field_the_platforms_own_writers_keep(tmp_path, monkeypatch):
    """The retention drive: a made-up person writes through every flow of the platform's own routes, in a process of its own
    on a fresh root. Every store the drive fills with their words is carried by a rule or left out for a reason, and no
    field of theirs is cut that is not said."""
    from agentic_core import retention
    from agentic_core.migration import bundle as B
    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.setenv("AUTH_ENABLED", "true")
    env = {**os.environ, "DATA_DIR": str(root), "WORKSTATION_DATA_DIR": str(root), "AI_DISABLE_LOCAL": "1",
           "PYTHONDONTWRITEBYTECODE": "1", **{v: str(root / r) for v, r in retention.MOVABLE_DEFAULTS.items()}}
    env.pop("PYTEST_XDIST_WORKER", None)
    (tmp_path / "spec.json").write_text(json.dumps({"roots": sorted(retention.MOVABLE_DEFAULTS), "people": [
        {"name": "g159-driven", "canary": "cnryg159driven", "entity": True}]}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "integration_tests/retention_drive.py"), str(tmp_path / "spec.json"),
                        str(tmp_path / "out.json")], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-1500:]
    monkeypatch.setattr(B, "whose", lambda v, rec, path, uid, keys: v in keys)     # the drive's accounts are in its own store
    keys = B._keys_of("g159-driven-id", ["g159-driven"])
    seen, cut = set(), {}
    for rel in B._files(root):
        for pat, at, by, fields in B.person_rules(rel):
            got = list(B.person_rows(root, rel, "g159-driven-id", keys))
            whole = {**{r[0]: r for r in B.PERSON_STORES}, pat: (pat, at, by, B.ALL)}
            with pytest.MonkeyPatch.context() as mp:
                mp.setattr(B, "PERSON_STORES", tuple(whole.values()))
                raw = list(B.person_rows(root, rel, "g159-driven-id", keys))
            assert len(got) == len(raw)
            for a, z in zip(got, raw):
                seen.add(pat)
                pairs = [(a["record"], z["record"])] if at is None else \
                    list(zip(a["record"], z["record"])) if isinstance(a["record"], list) else \
                    [(a["record"][k], z["record"][k]) for k in z["record"]]
                for x, y in pairs:
                    gone = set(y) - set(x) - OUT_ON_PURPOSE.get(pat, set()) if isinstance(y, dict) else set()
                    if gone and not pat.startswith("vsb_entities/"):    # its words are named; the rest is said
                        cut.setdefault(pat, set()).update(gone)
    assert cut == {}
    assert {"user_workspace/*.json", "support_tickets.json", "support_claims.json", "user_satisfaction.json", "feedback.json",
            "interactions.db", "memory.json", "projects/*.json", "ingestion_registry.json", "deliverables.json",
            "care/holds.json", "science/evidence/*.json", "sign_in_days.json", "work_budget.json",
            "vsb_entities/*.json"} <= seen, seen


def test_g159_fu3515_a_rating_someone_typed_another_persons_name_on_is_not_theirs(biz):
    """The ratings' own page counts a rating as a person's only where the server stamped it as their account's."""
    me, b = biz["rep"]["username"], biz["who"]["b"]["username"]
    _put(biz["data"], "user_satisfaction.json", [
        {"id": "r1", "given_by": f"user:{me}", "comment": "TYPED-BY-SOMEONE", "created_at": "2026-12-02T00:00:00Z"},
        {"id": "r2", "given_by": f"user:{me}", "given_by_verified": True, "comment": "MY-RATING", "created_at": 1798298749.5},
        {"id": "r3", "given_by": f"user:{b}", "given_by_verified": True, "comment": "THEIR-RATING", "created_at": 1798298749.5}])
    text = _whole(_person(biz)[0])
    assert "MY-RATING" in text and "TYPED-BY-SOMEONE" not in text and "THEIR-RATING" not in text


# ── the third review: a person's own restore, their own part of others' records, and every mark searched for ─────────

def _own(b, kind):
    n, t = b["rep"]["username"], {"created_at": "2026-12-02T00:00:00Z"}
    word = {"title": "MINE-words", **t}
    entry = {"id": "w1", "text": "MINE-words", "owner": n, "written_at": t["created_at"]}
    consent = next(k for k in __import__("agentic_core.migration.bundle", fromlist=["x"])._keys_of(
        b["rep"]["user_id"], [n]) if k.startswith("k-"))
    opted = {"action": "opt_in", "at": t["created_at"], "wording_version": "MINE-words"}
    ag, ls = {"id": "ag-1", "owner": n, "ended": None, "approvals_ended": [], **word}, {
        "id": "l1", "creator_id": n, "name": "MINE-words", "status": "active", **t}
    return {"ended": ("agreements.json", [ag], [{**ag, "ended": {"on": "x"}}]),
            "approval": ("agreements.json", [ag], [{**ag, "approvals_ended": [{"at": "x"}]}]),
            "entry": ("wellbeing/entries.json", {"entries": [entry]}, {"entries": []}),
            "project": ("projects/p1.json", {"id": "p1", "owner_id": n, **word}, None),
            "delisted": ("marketplace/l1.json", ls, {**ls, "status": "delisted"}),
            "decided": ("care/holds.json", [{"hold_id": "h1", "tool": "MINE-words", "owner": n, "state": "held",
                                             "made_at": t["created_at"]}],
                        [{"hold_id": "h1", "tool": "MINE-words", "owner": n, "state": "agreed", "made_at": t["created_at"]}]),
            "consent": (f"qep_consent/{consent}.json", {"key": consent, "entries": [opted]},
                        {"key": consent, "entries": [opted, {"action": "withdraw", "at": "2026-12-03T00:00:00Z"}]})}[kind]


@pytest.mark.parametrize("kind", ["ended", "approval", "entry", "project", "delisted", "decided", "consent"])
def test_g159_review3_a_persons_old_bundle_brings_back_nothing_they_ended_withdrew_or_deleted(biz, kind):
    from agentic_core.migration import restore as RS
    rel, was, now = _own(biz, kind)
    _put(biz["data"], rel, was)
    z, _man = _person(biz)
    assert "MINE-words" in _whole(z)
    assert RS.restore(z, biz["tmp"] / "same", by=biz["rep"])["round_trip"] == EQUAL
    (biz["data"] / rel).unlink() if now is None else _put(biz["data"], rel, now)
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, biz["tmp"] / "back", by=biz["rep"])
    assert e.value.status == 409 and not (biz["tmp"] / "back").exists()


def test_g159_review3_a_delete_everything_since_refuses_a_persons_bundle_and_one_while_it_is_made(biz, monkeypatch):
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B, restore as RS
    me = biz["rep"]
    _put(biz["data"], f"user_workspace/{me['username']}.json", {
        "owner_id": me["username"], "history": [{"prompt": "MINE-words"}], "updated_at": "2026-12-02T00:00:00Z"})
    z, man = _person(biz)
    line = {"event": "self_deleted", "store": "user_workspace", "part": "history"}
    EP._append({**line, "name": "another", "user_id": "another-id"})        # another person's says nothing here
    assert RS.restore(z, biz["tmp"] / "same", by=me)["round_trip"] == EQUAL
    EP._append({**line, "name": me["username"], "user_id": me["user_id"]})
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, biz["tmp"] / "back", by=me)
    assert "you deleted records of your own" in str(e.value) and man["bundle"]["self_deletes_before"] == []
    _z, later = _person(biz, name="later.zip")
    assert len(later["bundle"]["self_deletes_before"]) == 1 and "another-id" not in json.dumps(later)
    real = B._erasures_before

    def meanwhile(mids):
        EP._append({**line, "name": me["username"], "user_id": me["user_id"]})
        return real(mids)
    monkeypatch.setattr(B, "_erasures_before", meanwhile)
    with pytest.raises(B.Refused) as e:
        _person(biz)
    assert e.value.status == 409


@pytest.mark.parametrize("rel", ["deliverables.json", "projects/p1.json"])
def test_g159_review3_what_the_owner_deleted_does_not_come_back_with_the_business(biz, rel):
    from agentic_core.migration import restore as RS
    row = {"id": "p1", "title": "MADE", "vsb_id": biz["vid"], "owner_id": biz["rep"]["username"],
           "created_at": "2026-12-02T00:00:00Z"}
    _put(biz["data"], rel, row if "/" in rel else [row])
    z, _man = _made(biz)
    assert "MADE" in _whole(z)
    (biz["data"] / rel).unlink() if "/" in rel else _put(biz["data"], rel, [])
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, biz["tmp"] / "back", by=biz["rep"], entity=biz["vid"])
    assert e.value.status == 409 and "deleted" in str(e.value)


def test_g159_review3_a_folder_that_cannot_take_the_root_in_one_step_is_refused_and_a_killed_ones_remains_go(biz, monkeypatch):
    from agentic_core.migration import restore as RS
    z, _man = _made(biz)
    mounted = biz["tmp"] / "mounted"
    mounted.mkdir()
    old, fresh = (biz["tmp"] / f".mounted.{c * 12}.restoring" for c in "ab")
    theirs = biz["tmp"] / ".mounted.words.restoring"
    for p in (old, fresh, theirs):
        p.mkdir()
        (p / "x").write_text("a record")
    for p in (old, theirs):
        os.utime(p, (1, 1))

    def busy(self):
        raise OSError(16, "Device or resource busy")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(pathlib.Path, "rmdir", busy)
        with pytest.raises(RS.Refused) as e:
            RS.restore(z, mounted, by=biz["rep"], entity=biz["vid"])
    assert e.value.status == 409 and list(mounted.iterdir()) == []
    assert not old.exists() and fresh.exists() and theirs.exists()


def test_g159_review3_a_person_takes_their_own_part_of_every_record_a_rule_names_and_nobody_elses(biz):
    """P16.21 clause (4), as far as a rule carries it: in one document of each store, a row this person acted in and one
    another did, one whose every value names the other, one with one such value, and a value no rule names."""
    from agentic_core.migration import bundle as B
    me, b = biz["rep"], biz["who"]["b"]
    docs = {}
    for i, (pat, by, fields) in enumerate(B.PERSON_PARTS):
        def row(who, word, more=()):
            out = {"UNRULED": f"{word}-{i}-UNRULED", "submitted_at": "2026-12-02T00:00:00Z", "vsb_id": "vsb-00000000aa"}
            for f in fields:
                part, _, k = f.rpartition(".")
                v = f"{word}-{i}-{f}"
                if part and part != by[0].rpartition(".")[0]:
                    out.setdefault(part, [{}])[0][k] = v
                elif part:
                    out.setdefault(part, {})[k] = v
                elif f.endswith("{}"):                          # a table: words by name
                    out[f[:-2]] = {"d": v}
                else:
                    out[f] = v
            part, _, k = by[0].rpartition(".")
            is_ = ("account:" if "commerce" in pat else "") + who["user_id"]
            is_ = [is_] if k.endswith("[]") else {is_: f"{word}-{i}-{k}"} if k.endswith("{}") else is_
            (out.setdefault(part, {}) if part else out)[k.rstrip("[]{}")] = is_
            return {**out, **dict(more)}
        rel = pat.replace("migrations/mandates/*", "migrations/mandates/mandate-000000000001").replace("*", "x1")
        d = docs.setdefault(rel, {"rows": []})
        #  a word of a state or a kind may be an account's name; an account's id is another's wherever it stands
        named = {f: b["user_id"] if f in B._NOT_A_NAME else b["username"] for f in fields if "." not in f}
        named.update({f[:-2]: {"d": b["user_id"]} for f in fields if f.endswith("{}")})
        both = row(me, "BOTH", {"at": b["username"], **named}.items())
        for f in fields:
            if "." in f and isinstance(both[f.split(".")[0]], list):
                both[f.split(".")[0]][0][f.split(".")[1]] = b["user_id"]
        d["rows"] += [row(me, "MINE"), row(b, "THEIRS")]
        if by[0][-1] != "}" and not any(f.startswith(by[0].rpartition(".")[0] + ".") for f in fields):
            d["rows"].append(both)
        d["rows"].append(row(me, "MIXED", list(named.items())[:1]))
    for rel, d in docs.items():
        _put(biz["data"], rel, d)
    z, man = _person(biz)
    rows = _held(z)["own_parts"]
    text = "\n".join(json.dumps(r) for r in rows)
    missing = [(p[0], f) for i, p in enumerate(B.PERSON_PARTS) for f in p[2] if f"MINE-{i}-{f}\"" not in text]
    missing += [(p[0], f) for i, p in enumerate(B.PERSON_PARTS) for f in [f for f in p[2] if "." not in f][1:]
                if f not in p[1] and f"MIXED-{i}-{f}\"" not in text]
    missing += [(p[0], p[1][0]) for i, p in enumerate(B.PERSON_PARTS) if p[1][0].endswith("{}")
                and f"MINE-{i}-{p[1][0]}\"" not in text]
    assert missing == []
    whole = _whole(z)
    assert "THEIRS" not in whole and "UNRULED" not in whole and "BOTH" not in text and "vsb-00000000aa" not in whole
    assert b["username"] not in whole and b["user_id"] not in whole and "x1" not in text
    #  a mandate's representative, as the mandate's own writer names them (biz made it): theirs, by its rule
    assert any(r["kept_in"].startswith("migrations/mandates/") and r["record"].get("representative.role") == [
        "the customer's representative"] for r in rows)
    #  no safety, sign-in or child's store is in the rules, and the clause is not said to be met
    out = {s for k in ("safety", "credentials", "children", "owner") for s in B.LEFT_OUT[k][3]}
    assert not out & {p[0] for p in B.PERSON_PARTS}


def test_g159_review3_an_ended_row_is_found_whatever_order_its_fields_are_in(biz):
    """A bundle's fields are sorted; a contract's writer puts its own id first and another's after."""
    from agentic_core.migration import restore as RS
    row = {"contract_id": "c-1", "provider_vsb": biz["vid"], "a_order_id": "o-1", "status": "active"}
    _put(biz["data"], "vsb_contracts.json", [row])
    z, _man = _made(biz)
    _put(biz["data"], "vsb_contracts.json", [{**row, "a_order_id": "o-2", "status": "terminated"}])
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, biz["tmp"] / "back", by=biz["rep"], entity=biz["vid"])
    assert e.value.status == 409 and "ended or withdrawn" in str(e.value)


def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()} if root.is_dir() else {}


def _in_a_child(fn):
    """fn() in a forked process that ends as a kill ends one: no cleanup runs after its os._exit."""
    pid = os.fork()
    if not pid:
        try:
            fn()
        except BaseException:                                       # noqa: BLE001 - its exit code says it
            os._exit(1)
        os._exit(0)
    return pid


@pytest.mark.skipif(not hasattr(os, "fork"), reason="the kill is made in a forked process")
def test_g159_review3_a_restore_killed_at_each_of_its_steps_leaves_nothing_or_the_whole_and_nothing_live_changes(biz, monkeypatch):
    from agentic_core.migration import restore as RS
    (biz["tmp"] / "opened").mkdir()                                 # what a killed one had opened stays, for the day-old sweep: the
    monkeypatch.setattr("tempfile.tempdir", str(biz["tmp"] / "opened"))     # test's own folder, not the machine's (150 a run)
    z, _man = _made(biz)
    RS.restore(z, biz["tmp"] / "whole", by=biz["rep"], entity=biz["vid"])
    names, live = set(_tree(biz["tmp"] / "whole")), _tree(biz["data"])
    writes = ("os.mkdir", "os.rename", "os.rmdir", "os.remove", "os.utime")
    n, ends = 0, []
    while n < 400:
        n += 1
        into, seen = biz["tmp"] / f"k{n}", [0]

        def hook(event, args):
            if event in writes or (event == "open" and isinstance(args[1], str) and set(args[1]) & set("wax+")):
                seen[0] += 1
                if seen[0] == n:
                    os._exit(9)

        def go():
            sys.addaudithook(hook)
            RS.restore(z, into, by=biz["rep"], entity=biz["vid"])
        code = os.waitstatus_to_exitcode(os.waitpid(_in_a_child(go), 0)[1])
        got = set(_tree(into))
        assert got in (set(), names), (n, sorted(got ^ names)[:5])
        ends.append(bool(got))
        if code != 9:
            assert code == 0 and got == names
            break
    assert n > 10 and not ends[0] and ends[-1] and _tree(biz["data"]) == live


@pytest.mark.skipif(not hasattr(os, "fork"), reason="the two restores are two processes")
def test_g159_review3_two_restores_at_once_into_one_folder_leave_one_of_them_whole(biz):
    from agentic_core.migration import restore as RS
    z, _man = _made(biz)
    mine, _m = _person(biz)
    RS.restore(z, biz["tmp"] / "a", by=biz["rep"], entity=biz["vid"])
    RS.restore(mine, biz["tmp"] / "b", by=biz["rep"])
    wholes = [set(_tree(biz["tmp"] / x)) for x in "ab"]
    for i in range(6):
        into = biz["tmp"] / f"two{i}"
        pids = [_in_a_child(lambda: RS.restore(z, into, by=biz["rep"], entity=biz["vid"])),
                _in_a_child(lambda: RS.restore(mine, into, by=biz["rep"]))]
        codes = [os.waitstatus_to_exitcode(os.waitpid(p, 0)[1]) for p in pids]
        assert sorted(codes) == [0, 1], codes
        assert set(_tree(into)) == wholes[codes.index(0)]


def test_g159_review3_words_holding_any_character_come_back_as_they_were(biz):
    from agentic_core.migration import restore as RS
    words = "one\u2028two\u2029three\x85four\x1cfive\x0bsix\r\nseven \ud83d\ude00".encode("utf-16", "surrogatepass").decode("utf-16")
    n = biz["rep"]["username"]
    _put(biz["data"], "projects/p1.json", {"id": "p1", "owner_id": n, "title": words, "created_at": "2026-12-02T00:00:00Z"})
    z, _man = _person(biz)
    assert RS.restore(z, biz["tmp"] / "back", by=biz["rep"])["round_trip"] == EQUAL
    assert json.loads((biz["tmp"] / "back" / "projects" / "p1.json").read_text(encoding="utf-8"))["title"] == words


def test_g159_review3_a_prompt_written_about_anothers_business_is_not_the_askers(biz):
    """The platform writes a business's words and its owner's name into a prompt, and kept it as the asker's: found by the
    marks drive in an administrator's own file."""
    from agentic_core.migration import bundle as B
    me = biz["rep"]
    _put(biz["data"], "vsb_entities/vsb-00000000cc.json", {
        "vsb_id": "vsb-00000000cc", "name": "Theirs", "challenge": "a problem only that business wrote down",
        "owner_account_id": biz["who"]["b"]["user_id"], "owner_id": biz["who"]["b"]["username"]})
    _put(biz["data"], "vsb_entities/vsb-00000000dd.json", {
        "vsb_id": "vsb-00000000dd", "name": "Shop Two", "challenge": "tea", "owner_account_id": biz["who"]["b"]["user_id"]})

    def ask(text):
        return {"text": f"User: {text}", "metadata": {"owner_id": me["username"], "owner_account_id": me["user_id"],
                                                      "made_at": "2026-12-02T00:00:00Z"}}
    import sqlite3
    con = sqlite3.connect(str(biz["data"] / "interactions.db"))
    con.execute("CREATE TABLE logs (owner_id TEXT, timestamp TEXT, user_query TEXT)")
    con.executemany("INSERT INTO logs VALUES (?, '2026-12-02T00:00:00Z', ?)", [(me["username"], q) for q in (
        "KEEP-1", "DROP a problem only that business wrote down", "KEEP-2")])
    con.commit()
    con.close()
    _put(biz["data"], "memory.json", [ask("KEEP my own words about tea and about Theirs"),
                                      ask("DROP Mission: a problem only that business wrote down"),
                                      ask("DROP board pack for Shop Two: tea")])
    z, man = _person(biz)
    whole = _whole(z)
    assert "KEEP" in whole and "DROP" not in whole
    #  CHANGED ON PURPOSE (G186 review 1): a row was left out unseen, so another person's record could take a row out of a
    #  person's file and nothing told them. The row stands, and says that its words were left out and why; counted
    assert any(o["why"] == B.ASKS_SAID and o["count"] == 3 for o in man["omitted"]) and whole.count(B.ASK_LEFT_OUT) == 3
    assert any(o["why"] == B.UNOWNED_SAID and o["count"] == 0 for o in man["omitted"])
    #  its place among the rows carried, so that the restore equals the bundle
    assert [r["key"] for r in _held(z)["data"] if r["store"] == "interactions.db"] == [f"sqlite:logs:{n}" for n in (1, 2, 3)]
    #  G186 (FU-3516): and the prompt left out says so where it stood
    assert [r["record"]["user_query"] for r in _held(z)["data"] if r["store"] == "interactions.db"] == ["KEEP-1", B.ASK_LEFT_OUT, "KEEP-2"]
    assert __import__("agentic_core.migration.restore", fromlist=["x"]).restore(
        z, biz["tmp"] / "back", by=me)["round_trip"] == EQUAL


#  the routes the suite's run calls, so that it ends inside two minutes; by hand, with no pattern, it calls every one
MARKED = r"vsb|genesis|/care/|/agreements|/projects|/deliverables|/marketplace|/support|/memory|/wellbeing|/qep/|/feedback|/legal|/avatar/|/science|/integration"


def test_g159_review3_no_byte_of_anyones_file_is_anothers_and_nothing_of_their_own_is_missing(tmp_path):
    """The marks drive (bundle_marks_drive.py): two businesses, a member of both, one who left, one erased, a child and
    their parent, an administrator, a private, an imported and a pair's channel, over the served routes with sign-in on."""
    (tmp_path / "data").mkdir()
    env = {**os.environ, "DATA_DIR": str(tmp_path / "data"), "WORKSTATION_DATA_DIR": str(tmp_path / "data"),
           "WORKSTATION_UEG_PATH": str(tmp_path / "data" / "ueg.json"), "LISTINGS_DIR": str(tmp_path / "data" / "marketplace"),
           "PROJECTS_DIR": str(tmp_path / "data" / "projects"), "AI_DISABLE_LOCAL": "1", "AUTH_ENABLED": "true",
           "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    out = tmp_path / "out.json"
    r = subprocess.run([sys.executable, str(ROOT / "integration_tests" / "bundle_marks_drive.py"), str(out), MARKED],
                       cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got["found"] == {} and got["lost"] == {}
    assert got["missing"] == {}, "the erasure takes what the person's own file does not hold (P16.21 clause 4, FU-3516)"
    assert got["missing after"] == {}, "a former member's, an old owner's and a new owner's finished files"
    assert got["answered"] >= 60 and got["stores"] >= 100, (got["answered"], got["stores"])
    back = got["restored"]
    #  G186: the drive's first owner of that business gave a mandate to move it in, and its new owner is not its representative
    assert back.pop("after carol business") == ("refused 403: only a person with authority under the mandate (its current "
                                                "representative) restores its business's bundle"), back
    assert all(v == EQUAL for k, v in back.items() if k.startswith("after")), back
    assert all(str(v).startswith("refused") for k, v in back.items() if k.startswith("first")) and len(back) == 14, back


def test_g183_the_stores_left_out_are_read_by_no_bundle_and_named_only_in_its_table(tmp_path):
    """The Quran text's cache, the children's stores and the Owner's records are named in bundle.py, in the table of what it
    leaves out. Driven over the served routes (bundle_left_out.py): no byte of them is in an adult's, a guardian's, a
    learner's or a business's file, and bundle.py opens none of them; a learner who did not opt in takes no Quran record,
    because none was kept; an adult's notes of their numbered children go to that adult alone. Moved into what is carried,
    each store is seen; and so is its name anywhere but in the table."""
    import re
    import bundle_left_out as L
    (tmp_path / "data").mkdir()
    env = {**os.environ, "DATA_DIR": str(tmp_path / "data"), "WORKSTATION_DATA_DIR": str(tmp_path / "data"),
           "WORKSTATION_UEG_PATH": str(tmp_path / "data" / "ueg.json"), "LISTINGS_DIR": str(tmp_path / "data" / "marketplace"),
           "PROJECTS_DIR": str(tmp_path / "data" / "projects"), "AI_DISABLE_LOCAL": "1", "AUTH_ENABLED": "true",
           "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    out = tmp_path / "out.json"
    r = subprocess.run([sys.executable, str(ROOT / "integration_tests" / "bundle_left_out.py"), str(out)],
                       cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    got = json.loads(out.read_text(encoding="utf-8"))
    assert set(got["kept"].values()) == {409}, got["kept"]
    assert {"owner_release_records.json", "owner_qep_wording_records.json", "owner_release_manifests.json"} <= set(got["never copied"])
    now = got["files"]["as it is"]
    assert len(now) == 5 and all(f["read"] > 0 for f in now.values()), now
    for who, f in [*now.items(), *got["files"]["copied too"].items()]:
        #  G186 (FU-3516): a guardian's file asks the children's own rules (auth/child_accounts.py) for their child's records, and
        #  they open their two stores, never this module by a name of its own; none of the planted rows is in it
        #  named, never counted: the store of the codes a child signs in with is not one of them
        assert f["opened"] == (["child_consent.json", "child_facts.json"] if who == "paren own" else []), (who, f)
        assert f["marked"] == [] and f["others"] == [], (who, f)
        assert f["own note"] is (who in ("alice own", "paren own")), (who, f)
    #  the business's assets go to its own owner's file alone, and stay as they were
    assert [w for w, f in now.items() if f["assets"]] == ["alice business"] and got["assets as they were"] is True, now
    assert not [s for s in now["bobby own"]["stores"] if s.startswith(("hifz", "qep", "children"))], now["bobby own"]
    for pat in L.MOVED:                                             # the blinds
        f = got["files"][pat]
        for who in ("alice own", "bobby own", "paren own", "alice business", "bobby business"):
            assert f[who]["marked"] and f[who]["opened"], (pat, who, "a store moved into what is carried was not seen", f[who])
    #  and by the parsed code: in the table alone; a read planted anywhere else is seen
    src = (ROOT / L.BUNDLE).read_text(encoding="utf-8")
    for pat in L.MOVED:
        stem = re.escape(pat.split("/")[0])
        assert L.beside_the_table(stem) == [] and L.only_left_out(L.BUNDLE, stem), pat
        assert not L.only_left_out("agentic_core/holds.py", stem)
        name = pat.replace("*", "x")
        for planted in (f"\n\ndef _x(root):\n    return _load(root, {name!r})\n",
                        f"\n\nPERSON_STORES += (({pat!r}, None, (KEY,), ALL),)\n",
                        f"\n\ndef _x(root):\n    return _load(root, {name[:9]!r} + {name[9:]!r})\n"):
            assert L.beside_the_table(stem, src + planted), (pat, planted)
    assert L.beside_the_table("x", src + "\n\ndef _x(root):\n    return [_load(root, p) for r in LEFT_OUT.values() for p in r[3]]\n")
