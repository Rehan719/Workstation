"""merged round G186, step 5 (FU-9911, P16.21 clause 4) - AN ERASURE LEAVES NOTHING OF THE PERSON BUT WHAT THE REGISTER SAYS.
The last stores that held a person's rows and that no erasure reached: each erased, or its business's record kept without the
person's account; what an Owner's script set aside looked into as well; and the whole disk read afterwards (erasure_marks.py).
Two made-up people write the same rows, as each store's writer writes them; one of them is erased. The same reading runs after
the marks drive over the served routes (test_g159_bundle.py, bundle_marks_reach.py). A process of its own, sign-in on there.

    python integration_tests/test_g186_step5.py OUT.json        (the drive, by hand, on a fresh data root)"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
NAMES = {"alice": "nmalice0", "bobby": "nmbobby1"}
UID = {"alice": "11111111-aaaa-4aaa-8aaa-111111111111", "bobby": "22222222-bbbb-4bbb-8bbb-222222222222"}
T, S = "2026-12-20T10:00:00Z", 1797760800.0


def rows(w):
    """{store file: a record or the rows of one}, of one person, as the stores' writers write them."""
    n, u, v = NAMES[w], UID[w], f"vsb-{w}0001"

    def t(x):
        return f"zq{w}zq {x}"
    own = {"owner_id": n, "owner_account_id": u, "created_at": T}
    return {
        f"handoffs/h-{w}.json": {"handoff_id": f"h-{w}", "created_at": T, "filed_by": n, "task_title": t("task"), "status": "open"},
        f"agent_messages/m-{w}.json": {"id": f"m-{w}", "timestamp": T, "posted_by": n, "content": t("message")},
        "horizon/lessons.json": [{**own, "lesson_id": f"l-{w}", "subject": t("subject")}],
        "resource_compositions.json": [{**own, "id": f"c-{w}", "name": t("design")}],
        "composition_runs.json": [{**own, "id": f"r-{w}", "name": t("design")}],
        "assembly_specifications.json": [{**own, "id": f"s-{w}", "saved_by": n, "saved_at": T, "objective": t("objective")}],
        "deliverables.json": [{**own, "id": f"d-{w}", "vsb_id": None, "title": t("letter")},
                              {**own, "id": f"b-{w}", "vsb_id": v, "title": t("report")}],
        "swarm_cascades.json": [{**own, "id": f"w-{w}", "name": t("swarm")}],
        "meeting_log.json": [{"owner_id": n, "timestamp": T, "topic": t("topic")}],
        "board_directives.json": [{"directive_id": f"dir-{w}", "owner": n, "instruction": t("instruction"), "created_at": T,
                                   "plan": {"aims": [t("aim")]}, "governance": "recorded"}],
        "delivery_acceptances.json": [{"cascade_id": f"x-{w}", "version": 1, "accepted_by": n, "accepted_at": T}],
        "avatars/ratifications.json": {"ratifications": [{"id": f"rat-{w}", "user_id": n, "purpose": t("purpose"), "modes": ["coach"],
                                                          "signatories": [n], "recorded_by": n, "recorded_at": T, "revoked_at": None}]},
        "qms_state_vbs.json": {"gates_run": 2, "defects_total": 2, "defects": [
            {"id": f"DEF-{w}", "owner_id": n, "at": T, "figures": 7, "meta": {"description": t("description")},
             "delivery_ref": {"required_sections": [t("section")]}, "corrected_by": n, "corrected_at": T, "correction": t("correction")}]},
        "horizon/intent.json": [{"intent_id": f"i-{w}", "owner_id": n, "asked": t("asked"), "created_at": S},
                                {"intent_id": f"j-{w}", "asked": "a route", "created_at": S, "reflection_tag": t("tag"), "reflection_tag_by": n,
                                 "reflection_tag_at": T}],
        "horizon/consumption.json": [{"consumption_id": f"k-{w}", "created_at": S, "account": {"value": n}, "used_well": t("well"),
                                      "used_well_by": n, "wall_ms": {"value": 8.5}}],
        "deliverable_costs.json": {f"{v}/b-{w}": [{"vsb_id": v, "cost_wst": 3.0, "made_of": t("made of"), "declared_by": n, "declared_at": T}]},
        "entity_specialists.json": {v: [{"specialist_id": f"sp-{w}", "name": t("specialist"), "added_by": n, "added_at": T}]},
        "entity_signatures.json": {v: [{"signature_id": f"si-{w}", "name": t("specialist"), "version": 1, "entered_by": n, "entered_at": T}]},
        f"entity_profiles/{v}.json": {"vsb_id": v, "fields": {"legal_form": {"value": t("form"), "declared_at": T, "declared_by": n}}},
        "economy_invoices.json": {"invoices": {f"inv-{w}": {"invoice_id": f"inv-{w}", "lines": [{"description": t("line"), "amount_wst": 2.0}],
                                                            "raised_by": n, "raised_at": T, "approved_by": n, "approved_at": T}}},
        "economy_owner_accruals_pending.json": {f"p-{w}": {"id": f"p-{w}", "vsb_id": v, "owner": n, "requested_by": n, "amount_wst": 4.0, "at": T}},
        "vsb_contracts.json": [{"id": f"ctr-{w}", "client_vsb": v, "brief": t("brief"), "created_at": T,
                                "events": [{"at": T, "by": n, "reason": t("reason")}]}],
        f"economy/{v}_ledger.json": {"vsb_id": v, "transactions": [{"id": f"tx-{w}", "amount_wst": 5.0, "memo": t("memo"), "at": T,
                                                                      "requested_by": n, "reason": t("why")}]},
        "operations_outcomes.json": [{"id": f"op-{w}", "resource": f"composition:{t('design')}", "named_by": n, "at": T, "duration_ms": 18}],
        "method_amendments.json": {f"cca-{w}": {"title": t("batch"), "filed_by": n, "filed_at": T, "lesson_ids": ["M-1"]}},
        "method_breaches.json": {f"M-{w}": [{"round_id": "W1", "what_happened": t("happened"), "at": T, "filed_by": n}]},
        f"transformation_runs/tx-{w}.json": {"transformation_id": f"tx-{w}", "asked_by": n, "created_at": T, "vsb_id": v, "objective": t("aim"),
                                             "cascade": [{"output": {"chief": f"Chief of the Board, {n}'s standing charter"}}]},
        "evolution_proposals.json": [{"id": f"e1-{w}", "status": "pending", "title": t("proposal"), "maker_account_id": u, "created_at": T},
                                     {"id": f"e2-{w}", "status": "approved", "cca_id": "cca-1", "title": t("proposal"), "maker_account_id": u,
                                      "created_at": T}],
        f"integration/activity_{u}.json": [{**own, "action": t("action"), "ts": T}],
        "integration/bounty.json": [{**own, "id": f"bug-{w}", "title": t("bug"), "description": t("description"), "status": "received"}],
        f"marketplace/l1{w}.json": {"id": f"l1{w}", "name": t("listing"), "author": n, "creator_id": n, "created_at": S, "status": "active",
                                    "sales_count": 0},
        f"marketplace/l2{w}.json": {"id": f"l2{w}", "name": t("sold"), "author": n, "creator_id": n, "created_at": S, "status": "active",
                                    "sales_count": 3, "price_wst": 2.0},
        f"marketplace/receipts/r{w}.json": {"receipt_id": f"r{w}", "listing_name": "a listing", "user_id": n, "purchased_at": S},
        "token_ledger_snapshot.json": {"last_tx_hash": "0" * 64, "ledgers": {n: {"balance": 90.0, "tier": "FREE", "total_consumed": 10.0,
                                                                                  "last_refill": T, "created_at": T}}},
        "ops_entity_actions.json": {"approvals": [{"id": f"eap-{w}", "action_id": "entity.store_read", "for": t("typed"), "by": n and u, "at": T}],
                                    "runs": [], "offers": []},
    }


#  a store of these tables that the erasure leaves nothing of (every record is the person's own)
WHOLE = ("handoffs/", "agent_messages/", "horizon/lessons.json", "resource_compositions.json", "composition_runs.json",
         "assembly_specifications.json", "swarm_cascades.json", "meeting_log.json", "integration/activity_", "token_ledger")


NAMED = ("deliverables.json", "swarm_cascades.json")


def put(data, more):
    for rel, doc in more.items():
        p = data / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        if isinstance(old, list):
            doc = old + doc
        elif isinstance(old, dict):
            key = next((k for k in doc if isinstance(doc[k], (dict, list)) and k in old), None)
            if key and isinstance(doc[key], list):
                doc = {k: old[k] + doc[k] if isinstance(old.get(k), list) else v for k, v in doc.items()}
            else:
                doc = {**old, key: {**old[key], **doc[key]}} if key else {**old, **doc}
        p.write_text(json.dumps(doc), encoding="utf-8")


def main(to):
    import shutil
    import zipfile
    data = pathlib.Path(os.environ["DATA_DIR"])
    from agentic_core import person_rows as P, retention as R
    from agentic_core.auth import core, erase_person as EP
    from agentic_core.migration import bundle as B
    from erasure_marks import left
    admin = {"admin": {"user_id": "a-1", "username": "admin", "role": "admin", "hashed_password": "x", "api_keys": []}}
    core._save_users(admin | {NAMES[w]: {"user_id": UID[w], "username": NAMES[w], "role": "user", "hashed_password": "x", "api_keys": [],
                                 "created_at": "2026-12-01T00:00:00Z"} for w in NAMES})
    for w in NAMES:
        put(data, rows(w))
    out = {}

    def whole(w):
        """W's own part of every store: each value of theirs that stands, by its file and field."""
        from erasure_marks import _where
        marks = [NAMES[w], UID[w], f"zq{w}zq"]
        return {p.relative_to(data).as_posix(): sorted(map(list, _where(p, p.read_bytes(), marks))) for p in sorted(data.rglob("*"))
                if p.is_file() and any(m.encode() in p.read_bytes() for m in marks) and not p.relative_to(data).as_posix().startswith("migration_b")}
    with zipfile.ZipFile(B.export({"person": UID["alice"]}, by=core._load_users()[NAMES["alice"]])["path"]) as z:
        text = "\n".join(z.read(n).decode("utf-8") for n in z.namelist())
        got = [json.loads(x) for n in z.namelist() if n.endswith(".jsonl") for x in z.read(n).decode("utf-8").splitlines() if x.strip()]
    out["carried"] = sorted({str(r.get("store") or r.get("kept_in")) for r in got})
    out["others in it"] = [m for m in (NAMES["bobby"], UID["bobby"], "zqbobbyzq") if m in text]
    out["said aside"] = "your erasure takes yours out of them" in text
    #  what an Owner's script set aside: both folders, and the list kept in a manifest
    live = [p for p in data.rglob("*") if p.is_file() and p.relative_to(data).as_posix() in {**rows("alice"), **rows("bobby")}]
    for p in live:
        for at in ("quarantine/20261201T000000Z", "_pruned_20261201/files"):
            q = data / at / p.relative_to(data)
            q.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, q)
    put(data, {"_pruned_ops_1/manifest.json": {"record": "operations_outcomes.json", "taken": [
        {"index": i, "row": r} for i, r in enumerate(rows("alice")["operations_outcomes.json"])]},
        "quarantine/20261201T000000Z/memory.json": [{"text": f"zq{w}zq asked", "metadata": {"owner_id": NAMES[w], "made_at": T}} for w in NAMES]})
    (data / "quarantine" / "20261201T000000Z" / "chroma").mkdir()
    (data / "quarantine" / "20261201T000000Z" / "chroma" / "index.bin").write_bytes(b"\x00")
    #  a sale cut off half way: one of a business, one of nobody's; and a purchase of bobby's
    snap = data / "token_ledger_snapshot.json"
    out["before"] = {k: [x[0] for x in v] for k, v in left(data, NAMES["alice"], UID["alice"], ["zqalicezq"]).items()}
    out["bobby before"], out["held before"] = whole("bobby"), sorted(whole("alice"))
    rep = R.erase(NAMES["alice"])
    out["stopped"], out["done"] = rep["stopped"], {d["store"]: d["removed"] for d in rep["done"]}
    out["report"] = R.report_text(rep)
    out["left"] = left(data, NAMES["alice"], UID["alice"], ["zqalicezq"])
    out["bobby after"] = whole("bobby")
    out["stands"] = whole("alice")
    out["files"] = {p.relative_to(data).as_posix(): json.loads(p.read_text(encoding="utf-8")) for p in data.rglob("*.json")
                    if not p.relative_to(data).as_posix().startswith(("migration", "ops_snap"))}
    #  the wallet, with sales open: bobby's now, whose other half is a business's in one and nobody's in the other
    doc = json.loads(snap.read_text(encoding="utf-8"))
    doc["open_sales"] = {k: {"payer_key": NAMES["bobby"], "vsb_id": v, "total": 2.0, "receipt": {"receipt_id": k, "user_id": NAMES["bobby"], "purchased_at": S}}
                         for k, v in (("ra", "vsb-alice0001"), ("rb", None))}
    snap.write_text(json.dumps(doc), encoding="utf-8")
    from agentic_core.api import marketplace as mk
    mk.settle_sales = lambda *a, **k: None              # one that cannot be settled now
    out["wallet"] = [P.erase_wallet(NAMES["bobby"], core._load_users()[NAMES["bobby"]]), json.loads(snap.read_text(encoding="utf-8"))]
    out["held"] = EP.held()
    pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)


@pytest.fixture(scope="module")
def drove(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("g186s5")
    data = tmp / "data"
    data.mkdir()
    drop = ("PROPOSALS_DIR", "SYNTHESIS_OUTPUT_DIR", "ACH_HANDOFFS_DIR", "ACH_MESSAGES_DIR", "ACH_REGISTRY_DIR")
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env |= {"DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "ueg.json"),
            "LISTINGS_DIR": str(data / "marketplace"), "PROJECTS_DIR": str(data / "projects"), "AI_DISABLE_LOCAL": "1",
            "AUTH_ENABLED": "true", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), str(tmp / "out.json")], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads((tmp / "out.json").read_text(encoding="utf-8"))


def test_g186_step5_nothing_of_an_erased_person_is_left_on_the_disk_but_what_the_register_says(drove):
    assert drove["stopped"] is None and not drove["held"]
    #  every one of these stores held them before, in the live folder and in both kinds of folder set aside: without its mend
    #  each is red here
    for rel in rows("alice"):
        for at in ("", "quarantine/20261201T000000Z/", "_pruned_20261201/files/"):
            assert at + rel in drove["held before"], at + rel
            #  a store whose entry says a business's record stays with its owner's name is read row by row below
            assert at + rel in drove["before"] or rel in NAMED, (at + rel, "the reading does not see it")
    for at in ("", "quarantine/20261201T000000Z/", "_pruned_20261201/files/"):
        for rel in NAMED:
            assert [r["id"] for r in drove["files"][at + rel] if "alice" in r["id"]] == ["b-alice"] * (rel == "deliverables.json"), at + rel
    assert drove["left"] == {}
    for rel in drove["stands"]:
        assert not [w for w in WHOLE if w in rel], (rel, "a person's own record stands")
    assert sorted(drove["files"]["users.json"]) == ["admin", NAMES["bobby"]]
    #  and nobody else's: every value of the other person's is where it was
    assert drove["bobby after"] == drove["bobby before"]


def test_g186_step5_a_business_keeps_the_fact_and_not_the_person(drove):
    f = drove["files"]
    acc = next(r for r in f["delivery_acceptances.json"] if r["cascade_id"] == "x-alice")
    assert acc == {"cascade_id": "x-alice", "version": 1, "accepted_by": "an erased account", "accepted_at": T}
    d = next(r for r in f["board_directives.json"] if r["directive_id"] == "dir-alice")
    assert d["instruction"] == "[erased]" and d["created_at"] == T and d["governance"] == "recorded" and d["owner"] == "an erased account"
    rat = next(r for r in f["avatars/ratifications.json"]["ratifications"] if r["id"] == "rat-alice")
    assert rat["revoked_at"] and rat["modes"] == ["coach"] and rat["recorded_at"] == T, "an approval whose learner is gone opens nothing"
    q = next(r for r in f["qms_state_vbs.json"]["defects"] if r["id"] == "DEF-alice")
    assert q["figures"] == 7 and q["at"] == T and q["owner_id"] == "an erased account" and q["correction"] == "[erased]"
    inv = f["economy_invoices.json"]["invoices"]["inv-alice"]
    assert inv["lines"][0]["amount_wst"] == 2.0 and inv["raised_by"] == inv["approved_by"] == "an erased account" and inv["raised_at"] == T
    tx = f["economy/vsb-alice0001_ledger.json"]["transactions"][0]
    assert tx["amount_wst"] == 5.0 and tx["memo"].startswith("zqalicezq") and tx["reason"] == "[erased]"
    assert [e["id"] for e in f["evolution_proposals.json"] if "alice" in e["id"]] == ["e2-alice"], "the pending one goes whole"
    assert "marketplace/l1alice.json" not in f and f["marketplace/l2alice.json"]["sales_count"] == 3 and f[
        "marketplace/l2alice.json"]["status"] == "draft"
    assert len(f["method_breaches.json"]["M-alice"]) == 1, "the count of breaches acts, so the breach stays"


def test_g186_step5_the_persons_file_carries_each_and_nobody_elses(drove):
    assert drove["others in it"] == [] and drove["said aside"]
    import fnmatch
    for rel in rows("alice"):
        assert [c for c in drove["carried"] if fnmatch.fnmatchcase(rel, c)], (rel, "erased, and not in the person's own file")


def test_g186_step5_a_wallet_goes_and_a_sale_keeps_the_business_half(drove):
    n, snap = drove["wallet"]
    assert n == 3 and snap["ledgers"] == {} and list(snap["open_sales"]) == ["ra"]
    s = snap["open_sales"]["ra"]
    assert s["vsb_id"] == "vsb-alice0001" and s["payer_key"] == s["receipt"]["user_id"] == "an erased account"


def test_g186_step5_the_report_counts_what_it_cannot_read_by_row(drove):
    line = next(x for x in drove["report"].splitlines() if "OLDER COPIES" in x)
    assert "3 folders set aside" in line and "1 file(s) there are of another kind" in line, line


def test_g186_step5_the_register_says_of_each_store_what_stays_and_the_census_has_nothing_open():
    from agentic_core import person_rows as P, retention as R
    from integration_tests import bundle_erasure_table as T2, store_census as C
    assert C.OPEN == {} and C.wrong() == [] and T2.wrong() == []
    by = {e["store"]: e for e in R.load_register()["stores"]}
    for s in (*P.TAKEN, *P.DENAMED, "evolution_proposals.json", "integration", "marketplace", "token_ledger_snapshot.json"):
        assert by[s]["erasure"]["method"].startswith("agentic_core.retention.erase") and s in R.ERASERS and not by[s].get("kept"), s
    assert not [s for s, e in by.items() if e.get("leaves") and not e.get("erasure")], "a store no erasure reaches says why it is kept"
    #  the reading trusts no store: a row the register says nothing of is red by its file
    assert len(by["dcms_ledger.jsonl"]["kept"]) > 100 and "Owner's to decide" in by["dcms_ledger.jsonl"]["kept"]


def test_g186_step5_a_writer_says_whose_words_it_keeps(monkeypatch):
    """The stores that named nobody: their writers stamp the signed-in account, and nothing with sign-in off."""
    from agentic_core.api import method as M
    from agentic_core.auth import core
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    assert M._filed_by({"username": "nmalice0"}) == {"filed_by": "nmalice0"} and M._filed_by(None) == {}
    monkeypatch.setattr(core, "auth_enabled", lambda: False)
    assert M._filed_by({"username": "nmalice0"}) == {}


def test_g186_step5_a_quality_record_erased_in_another_process_is_not_written_back(tmp_path, monkeypatch):
    from agentic_core import config
    from agentic_core.vbs import qms
    monkeypatch.setattr(config, "data_path", lambda *a: tmp_path.joinpath(*a))
    q = next(v for v in vars(qms).values() if isinstance(v, type) and hasattr(v, "_load_state"))
    one = q.__new__(q)
    one.__dict__.update(_store_name="qms_state_vbs.json", _state=None, _read_at=None, _store_unreadable=None)
    p = tmp_path / "qms_state_vbs.json"
    p.write_text(json.dumps({"gates_run": 1, "defects_total": 1, "defects": [{"id": "D", "owner_id": "nmalice0"}]}), encoding="utf-8")
    assert one._load_state()["defects"][0]["owner_id"] == "nmalice0"
    p.write_text(json.dumps({"gates_run": 1, "defects_total": 1, "defects": [{"id": "D", "owner_id": "an erased account"}]}), encoding="utf-8")
    assert one._load_state()["defects"][0]["owner_id"] == "an erased account"


if __name__ == "__main__":
    main(sys.argv[1])
