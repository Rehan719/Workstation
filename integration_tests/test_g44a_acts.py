"""G44a: the representative's remaining routes on the Command Centre (P16.23: FU-2749 finance, FU-2815 who reads what was
imported, FU-2849 the named products), the heavy tools and the activation from the mandate's page (P16.25: FU-2980), the
restore's rule (FU-2745), and what the journeys found: a business's bundle that left its records behind unsaid, and an
enquiry that said it was sent when no source was asked.

Every record is made up; sign-in is set by monkeypatch in a test's own process; nothing leaves the machine. The journeys
themselves are test_g44a_journeys.py's."""
from __future__ import annotations

import json
import pathlib
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g87_centre_acts import (LOOP, MACHINE, _app, _held_open, _land, _leave_no_migration_records,  # noqa: E402,F401
                                  _mandate, _own_stores, _people, _same404)
from test_g30_books import CHART  # noqa: E402

FIN = ROOT / "integration_tests" / "fixtures" / "migration" / "finance"
#  every route this round adds to the Command Centre: (method, path after the mandate's id, a body it would take)
ROUTES = (
    ("GET", "finance", None), ("POST", "finance/read", {"item_id": "up-0", "report": "bank"}),
    ("POST", "finance/import", {"mode": "federated", "federated": {}}),
    ("POST", "finance/reconcile", {"kind": "bank"}),
    ("POST", "finance/propose", {"import_id": "x", "item_id": "up-0", "account": "090"}),
    ("POST", "finance/decide", {"proposal_id": "mp-0", "decision": "accept"}),
    ("POST", "finance/review", {"subject": "x", "name": "M", "role": "r", "reviewed_on": "2026-12-01"}),
    ("GET", "products", None), ("POST", "products/run", {"profile": "xero", "uploads": {}}),
    ("POST", "products/roundtrip", {"profile": "twenty"}), ("GET", "products/pr-0/table?export=x&format=csv", None),
    ("GET", "readers", None), ("POST", "readers/person", {"ws_id": "ws-0", "account_id": "x"}),
    ("POST", "readers/record", {"ws_id": "ws-0", "accounts": []}),
    ("POST", "crosswalk/confirm", {"ws_id": "ws-0", "why": "x"}),
    ("GET", "tools", None), ("POST", "tools/changes", {"table": "customers"}), ("POST", "tools/text", {"item_id": "up-0"}),
    ("POST", "tools/process", {}), ("POST", "tools/profile", {"item_id": "up-0"}))


def _call(c, method, url, body):
    return c.get(url) if method == "GET" else c.post(url, json=body)


def test_g44a_every_new_route_is_the_representatives_alone(monkeypatch, tmp_path):
    """FU-2749, FU-2815, FU-2849, FU-2980 (the refusals each names). Another person and an administrator without a grant
    meet the unknown id's answer; a machine and a loop principal 403; the hold shut 423 for every id alike. The table
    above is every route the round added: a route left out of it is found."""
    from agentic_core import holds
    from agentic_core.api import migrations as MA
    who = _people(monkeypatch, tmp_path, "g44r")
    real = _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    state = {"now": who["rep"]}
    c = _app(state)
    seen = {(m, "/".join(p.split("?")[0].split("/")[:2])) for m, p, _b in ROUTES}
    mine = set()
    for r in MA.router.routes:
        tail = r.path.split("{mandate_id}/", 1)[-1]
        if tail.split("/")[0] in ("finance", "products", "readers", "tools") or tail == "crosswalk/confirm":
            for m in r.methods:
                mine.add((m, tail))
    for m, tail in mine:
        head = tail.split("/")[0]
        assert any(sm == m and s.split("/")[0] == head and len(s.split("/")) == min(2, len(tail.split("/")))
                   for sm, s in seen), (m, tail)
    assert len(mine) == 11, sorted(mine)          # finance/{act}, readers/{act} and tools/{tool} are one route each
    for method, tail, body in ROUTES:
        path = "/api/v1/migrations/{mid}/" + tail
        for k in ("other", "adm"):
            state["now"] = who[k]
            _same404(c, path, method, body, mid)
        for machine in (MACHINE, LOOP, {**who["rep"], "account_kind": "service"}):
            state["now"] = machine
            r = _call(c, method, path.format(mid=mid), body)
            assert r.status_code == 403, (tail, machine, r.status_code, r.text[:200])
    monkeypatch.setattr(holds, "is_open", lambda h, u: False if h == MA.CENTRE_HOLD else real(h, u))
    for method, tail, body in ROUTES:
        for m in (mid, str(uuid.uuid4())):
            state["now"] = who["rep"]
            assert _call(c, method, f"/api/v1/migrations/{m}/{tail}", body).status_code == 423, tail


def test_g44a_fu2749_the_representatives_finance_routes_read_import_reconcile_propose_decide_and_review(
        monkeypatch, tmp_path):
    """FU-2749 ACCEPT, each act: read and import from the staged upload only (a journal typed in the body is no field of
    the request, and a held upload is refused); a one-penny difference is an exception kept, never absorbed; a match is
    proposed, and final only by the person's decision, once; a review is recorded as stated and shown. An unmapped code
    keeps nothing. No route posts to a ledger."""
    who = _people(monkeypatch, tmp_path, "g44f")
    _held_open(monkeypatch)
    rep = who["rep"]
    mid = _mandate(rep)
    c = _app({"now": rep})
    base = f"/api/v1/migrations/{mid}/finance"

    def post(act, body, code=200):
        r = c.post(f"{base}/{act}", json=body)
        assert r.status_code == code, (act, r.status_code, r.text[:400])
        return r.json().get("finance")
    j = _land(mid, rep, "journals.csv", (FIN / "xero_journals.csv").read_bytes())["item_id"]
    b = _land(mid, rep, "bank.csv", (FIN / "bank_statement_gbp.csv").read_bytes())["item_id"]
    src = {"item_id": j, "profile": "xero", "currency": "GBP"}
    assert len(post("read", {**src, "report": "journal"})) == 4
    assert post("read", {**src, "report": "a guess"}, 422) is None
    typed = [{"source_ref": f"{j}:journal:J1", "journal_ref": "J1", "date": "2026-04-01", "lines": [
        {"account": a, "debit_minor": d, "credit_minor": cr, "currency": "GBP", "source_ref": f"{j}:journal:J1:{j}:0:1"}
        for a, d, cr in (("090", 100, 0), ("970", 0, 100))]}]
    r = c.post(f"{base}/import", json={"chart": CHART, "mode": "full_history", "journals": typed})
    assert r.status_code == 422 and "the body is" in r.text, r.text[:300]                    # typed journals: no field
    post("import", {"chart": {"090": "asset"}, "mode": "full_history", "journals_from": src}, 422)       # unmapped
    assert c.get(base).json()["finance"]["imports"] == []
    imp = post("import", {"chart": CHART, "mode": "full_history", "journals_from": src})
    ask = {"import_id": imp["import_id"], "item_id": b, "currency": "GBP", "account": "090"}
    assert post("reconcile", {"kind": "bank", **ask})["reconciled"] is True
    penny = (FIN / "bank_statement_gbp.csv").read_text(encoding="utf-8").replace("1250.00", "1250.01").replace(
        "250.00,1250.01", "250.01,1250.01").replace("1204.50", "1204.51").encode()
    off = post("reconcile", {"kind": "bank", **ask, "item_id": _land(mid, rep, "bank2.csv", penny)["item_id"]})
    assert off["reconciled"] is False and len(off["exceptions"]) == 1, off
    post("reconcile", {"kind": "vat_return", "given": {"records": 1}}, 422)
    props = post("propose", ask)
    assert len(props) == 3 and all(p["final"] is False for p in props)
    assert post("decide", {"proposal_id": props[0]["proposal_id"], "decision": "reject"})["final"] is True
    post("decide", {"proposal_id": props[0]["proposal_id"], "decision": "accept"}, 409)
    post("review", {"subject": imp["import_id"], "name": "Madeup Accountant", "role": "accountant",
                    "reviewed_on": "2026-12-01"})
    v = c.get(base).json()["finance"]
    assert v["imports"][0]["review"].startswith("reviewed by a professional, as recorded by a person")
    assert v["runs"][0]["review"] == "not reviewed by a professional" and "never money" in v["said"]
    assert [p["status"] for p in v["proposals"]].count("proposed") == 2


def test_g44a_fu2849_a_named_products_run_on_uploads_its_round_trip_and_its_safe_table(monkeypatch, tmp_path):
    """FU-2849 ACCEPT: a profile run on the representative's own uploads, every record accounted; an export left out,
    another mandate's upload and an upload read twice are refused; the table's formula cells are text, in CSV and XLSX;
    a round trip's record names each difference's disposition and line."""
    import io
    import openpyxl
    from agentic_core.api import vsb as V
    from agentic_core.migration import mandate as M, products as PR
    from test_g38_migration5 import _doc
    who = _people(monkeypatch, tmp_path, "g44p")
    _held_open(monkeypatch)
    monkeypatch.setattr(V, "_VSB_STORE", tmp_path)
    rep = who["rep"]
    vid = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": vid, "name": "Made-up existing business", "owner_id": rep["username"],
                 "owner_account_id": rep["user_id"], "stage": "launch", "status": "operating"})
    mid = M.make(_doc(target={"kind": "existing", "vsb_id": vid}), by=rep)["mandate_id"]
    other = _mandate(who["other"])
    c = _app({"now": rep})
    base = f"/api/v1/migrations/{mid}/products"
    v = c.get(base).json()["products"]
    assert {p["profile"] for p in v["profiles"]} == set(PR.names()) and all(p["basis"] for p in v["profiles"])
    p = PR.load("hubspot")
    fx = ROOT / "integration_tests" / "fixtures" / "migration" / "products"
    first = p["exports"][0]
    text = (fx / first["file"]).read_bytes() if (fx / first["file"]).is_file() else \
        (fx / "hubspot" / pathlib.PurePosixPath(first["file"]).name).read_bytes()

    def bytes_of(e):
        q = fx / e["file"]
        return (q if q.is_file() else fx / "hubspot" / pathlib.PurePosixPath(e["file"]).name).read_bytes()
    ups = {e["export"]: _land(mid, rep, f"{e['export']}{pathlib.PurePosixPath(e['file']).suffix}", bytes_of(e))["item_id"]
           for e in p["exports"]}
    foreign = _land(other, who["other"], "x.csv", text)["item_id"]
    for bad in ({}, {**ups, "more": "up-0"}):
        assert c.post(base + "/run", json={"profile": "hubspot", "uploads": bad}).status_code == 422
    r = c.post(base + "/run", json={"profile": "hubspot", "uploads": {**ups, first["export"]: foreign}})
    assert r.status_code == 409 and "no such upload of this mandate" in r.text, r.text[:300]
    r = c.post(base + "/run", json={"profile": "hubspot", "uploads": ups})
    assert r.status_code == 200 and r.json()["run"]["unaccounted"] == 0, r.text[:400]
    run = r.json()["run"]
    assert all(e["records"] == e["imported"] + e["failed"] + e["unresolved"] > 0 for e in run["exports"])
    r = c.post(base + "/run", json={"profile": "hubspot", "uploads": ups})
    assert r.status_code == 409 and "read by a spec already" in r.text
    #  a formula planted in an imported record is text in both tables
    from agentic_core.migration import execute as X
    with X._lock(mid):
        store = X._written_path(mid)
        d = json.loads(store.read_text(encoding="utf-8"))
        k = next(k for k, x in d.items() if str(x.get("source_ref", "")).startswith(run["exports"][0]["item"]))
        d[k]["values"][sorted(d[k]["values"])[0]] = "=1+1"
        store.write_text(json.dumps(d), encoding="utf-8")
    q = f"{base}/{run['id']}/table?export={run['exports'][0]['export']}&format="
    csv = c.get(q + "csv")
    assert csv.headers["content-type"].startswith("text/csv") and "'=1+1" in csv.text, csv.text[:300]
    ws = openpyxl.load_workbook(io.BytesIO(c.get(q + "xlsx").content)).active
    cells = [x for row in ws.iter_rows() for x in row]
    assert not [x for x in cells if x.data_type == "f"] and any("=1+1" in str(x.value) for x in cells)
    assert c.get(q + "html").status_code == 422
    assert c.get(f"{base}/pr-none/table?export=x&format=csv").status_code == 404
    rt = c.post(base + "/roundtrip", json={"profile": "twenty"})
    assert rt.status_code == 200, rt.text[:400]
    diffs = [x for e in rt.json()["roundtrip"]["exports"] for x in e["differences"]]
    assert diffs and all(x["disposition"] in PR.DISPOSITIONS for x in diffs) and rt.json()["roundtrip"]["unaccounted"] == 0
    assert c.post(base + "/roundtrip", json={"profile": "hubspot"}).status_code == 409
    assert [x["id"] for x in c.get(base).json()["products"]["roundtrips"]] == [rt.json()["roundtrip"]["id"]]


def test_g44a_fu2815_a_person_names_who_reads_what_was_imported_and_an_erasure_takes_them_out(monkeypatch, tmp_path):
    """FU-2815 ACCEPT: nobody reads an imported private channel, meeting or listed item until the representative maps an
    imported person to an appointed member or names the record's readers, each act recorded with who and when; an
    account that is no member is refused; naming nobody closes it again; a record every member reads is never narrowed;
    no match is suggested. An account's erasure takes it out of the acts and the readers; a subject's out of theirs."""
    from agentic_core.api import people as PP
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import assimilate as AS, readers as RD, staging as ST
    from agentic_core.org import comms, knowledge, meetings
    from test_g38_migration5 import _born, _land as _land38
    monkeypatch.setattr(PP, "_seats_path", lambda: tmp_path / "seats.json")
    who = _people(monkeypatch, tmp_path, "g44m", users=("rep", "other", "mem"))
    _held_open(monkeypatch)
    rep, mem = who["rep"], who["mem"]
    mid, out = _born(rep)
    vid = out["entities"][0]["vsb_id"]
    for name, head, rows, kind in (
            ("p.csv", ["source_id", "label", "role_as_stated"], [["U0", "Madeup One", "x"], ["U1", "Madeup Two", "x"]], "person"),
            ("c.csv", ["source_id", "kind", "title", "members"], [["C1", "private", "room", "U0"], ["C2", "public", "hall", ""]], "channel"),
            ("m.csv", ["title", "starts_at", "organiser", "attendees", "notes"], [["review", "2025-01-02T10:00Z", "U1", "U0", "notes"]], "meeting"),
            ("k.csv", ["kind", "title", "body", "acl", "author", "at"], [["manual", "steps", "body", "U1", "U0", "2025-02-02T10:00:00Z"]], "knowledge")):
        assert AS.batch(mid, kind, _land38(mid, rep, name, head, rows), by=rep)["refused"] == []
    c = _app({"now": rep})
    base = f"/api/v1/migrations/{mid}/readers"
    recs = c.get(base).json()["readers"]
    ws = {}
    for r in recs["records"]:
        ws.setdefault(r["object_type"], []).append(r["ws_id"])
    assert recs["acts"] == [] and set(recs) == {"records", "members", "acts"}, "a match is suggested"
    chan = {x["title"]: x for x in comms.read_channels(vid)}

    def reads():
        h = comms.Here(vid)
        me = mem["user_id"]
        room = next(x for x in comms.read_channels(vid) if x["title"] == "room")
        return (me in comms.readers(room, h), me in meetings.readers(meetings._read(vid)["meetings"][0], h),
                knowledge.readable(knowledge._read(vid)["records"][0], vid, me, h))
    assert c.post(base + "/person", json={"ws_id": ws["person"][0], "account_id": mem["user_id"]}).status_code == 409
    assert RD.lines(mid) == [], "an act refused was recorded"
    seat = PP.roster_seats(__import__("agentic_core.api.vsb", fromlist=["x"])._load_vsb(vid))[0]["seat_id"]
    (tmp_path / "seats.json").write_text(json.dumps({vid: {seat: {"kind": "person", "state": "appointed", "label": "M",
                                                                   "account_id": mem["user_id"]}}}), encoding="utf-8")
    assert reads() == (False, False, False)
    people = {p["label"]: p["ws_id"] for p in __import__("agentic_core.org.imported_people", fromlist=["x"]).imported_people(vid)}
    r = c.post(base + "/person", json={"ws_id": people["Madeup One"], "account_id": mem["user_id"]})
    assert r.status_code == 200 and reads() == (True, True, False), r.text[:300]
    item = ws["knowledge"][0]
    assert c.post(base + "/record", json={"ws_id": item, "accounts": [mem["user_id"]]}).status_code == 200
    assert reads() == (True, True, True)
    room = chan["room"]["ws_id"]
    assert c.post(base + "/record", json={"ws_id": room, "accounts": []}).status_code == 200
    assert reads() == (False, True, True), "naming nobody left the room open"
    r = c.post(base + "/record", json={"ws_id": chan["hall"]["ws_id"], "accounts": []})
    assert r.status_code == 409 and "every member reads" in r.text
    assert c.post(base + "/record", json={"ws_id": item, "accounts": [who["other"]["user_id"]]}).status_code == 409
    acts = c.get(base).json()["readers"]["acts"]
    assert all(a["by"] == rep["user_id"] and a["at"] for a in acts) and len(acts) >= 3
    for machine in (MACHINE, LOOP):
        with pytest.raises(RD.Refused) as e:
            RD.map_person(mid, people["Madeup Two"], mem["user_id"], by=machine)
        assert e.value.status in (403, 404)
    #  the member's seat ends: they read nothing from the next read, whatever was named
    held = (tmp_path / "seats.json").read_text(encoding="utf-8")
    (tmp_path / "seats.json").write_text("{}", encoding="utf-8")
    assert reads() == (False, False, False)
    (tmp_path / "seats.json").write_text(held, encoding="utf-8")
    #  erasures: the subject's line loses its account; then the account leaves the readers and every line
    refs = [k for k, x in AS._read(mid)["records"].items() if k == people["Madeup One"]]
    AS.erase_hook(mid, [AS._read(mid)["records"][refs[0]]["source_ref"]], {"journal_id": "j"}, "made-up")
    assert [a["accounts"] for a in RD.lines(mid) if a["ws_id"] == people["Madeup One"]] == [[RD.ERASED]]
    assert "migrations/readers" in EP.HOOKS and EP.HOOKS["migrations/readers"][2].endswith("readers:erase_account_hook")
    assert RD.erase_account_hook(mem["username"], mem) >= 2
    assert reads()[2] is False and mem["user_id"] not in json.dumps(RD.lines(mid))
    assert ST is not None


def test_g44a_fu2980_each_heavy_tool_is_off_and_says_so_and_on_its_text_is_kept_only_with_its_upload(
        monkeypatch, tmp_path):
    """FU-2980 ACCEPT: each tool offered to the representative only, off with its switch's own sentence and nothing read;
    with the switch on (this process only; the client here is the committed recording, no service) its answer is
    labelled made-up data; an extracted text is kept in its upload's own folder and goes with the upload's erasure; the
    activation is offered with the approval it needs said, and refused before the Owner's customer-import release."""
    from agentic_core.migration import cdc, extract_text as T, mandate as M, process_mining as PMI, staging as ST
    from test_g38_migration5 import _born
    from test_g60_heavy_tools import _heavy_document
    who = _people(monkeypatch, tmp_path, "g44t")
    _held_open(monkeypatch)
    rep = who["rep"]
    mid, out = _born(rep)
    vid = out["entities"][0]["vsb_id"]
    c = _app({"now": rep})
    base = f"/api/v1/migrations/{mid}/tools"
    doc = _land(mid, rep, "delivery-note.pdf", _heavy_document())["item_id"]
    asks = {"changes": {"table": "customers"}, "text": {"item_id": doc}, "process": {}, "profile": {"item_id": doc}}
    switch = {"changes": "SERVICE_CDC", "text": "SERVICE_TIKA", "process": "SERVICE_PM4PY", "profile": "WORKER_DUCKDB"}
    v = c.get(base).json()["tools"]
    assert all(switch[t["tool"]] in t["off"] for t in v["tools"]) and "P16.26" in v["activation_waits"]
    before = ST._read(mid)
    for tool, body in asks.items():
        r = c.post(f"{base}/{tool}", json=body)
        assert r.status_code == 409 and r.json()["detail"].startswith("off: ") and switch[tool] in r.text, r.text[:200]
    assert ST._read(mid) == before
    assert c.post(f"{base}/anything", json={}).status_code == 404
    lives = []
    for mod in (cdc, T, PMI):
        real = mod.client
        monkeypatch.setattr(mod, "client", lambda *, live=False, _r=real, **k: lives.append(live) or _r())
    for s in ("SERVICE_CDC", "SERVICE_TIKA", "SERVICE_PM4PY"):
        monkeypatch.setenv(s, "true")
    got = {t: c.post(f"{base}/{t}", json=asks[t]) for t in ("changes", "text", "process")}
    assert all(r.status_code == 200 and "made-up data" in r.json()["tool"]["label"] for r in got.values()), \
        {t: r.text[:200] for t, r in got.items()}
    assert lives == [True, True, True] and got["changes"].json()["tool"]["result"]["landed"] == 3
    kept = M.zone_path(mid, "raw", "files", doc, T.KEPT_NAME)
    assert "Delivery note 0042" in kept.read_text(encoding="utf-8")
    assert ST._read(mid)["items"][doc]["extracted"]["by"]
    ref = next(r for r, x in ST._read(mid)["records"].items() if x["item"] == doc) if any(
        x["item"] == doc for x in ST._read(mid)["records"].values()) else None
    if ref:
        ST.erase_subject(mid, [ref], by=rep, reason="made-up")
    else:
        ST.erase_mandate(mid, by=rep, reason="made-up")
    assert not kept.exists(), "an upload's text outlived the upload"
    #  the activation (CHANGED ON PURPOSE, G164: the Owner's ruling of 26 Dec 2026, "Both must agree"): the page says whose
    #  two yeses it needs, a request that could not follow is not filed, and the act is refused before the release
    assert "both must agree" in c.get(base).json()["tools"]["activation_needs"]
    ask = lambda v: c.post(f"/api/v1/migrations/{mid}/approvals", json={"vsb_id": v})        # noqa: E731
    assert ask("vsb-0000000000").status_code == 404 and ask(vid).json()["request"]["tier"] == "high"
    from agentic_core.migration import execute as X
    with pytest.raises(X.Refused) as e:
        X.activate(mid, vid, "CCA-NONE", by=rep)
    assert e.value.status == 409 and "P16.26" in str(e.value)


def test_g44a_fu2745_a_bundle_made_before_an_accounts_erasure_is_refused_and_that_is_the_rule(monkeypatch, tmp_path):
    """FU-2745 ACCEPT (its second form): the refusal is recorded as the rule in the module that holds it, and holds: a
    bundle made before an account's erasure is refused and writes nothing; one made after it is restored."""
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B, restore as RS
    from test_g38_migration5 import _born
    who = _people(monkeypatch, tmp_path, "g44b")
    rep = who["rep"]
    vid = _born(rep)[1]["entities"][0]["vsb_id"]
    assert "THE RULE" in RS.__doc__ and "FU-2745" in RS.__doc__
    z = tmp_path / "before.zip"
    made = B.export({"entity": vid}, by=rep)
    z.write_bytes(pathlib.Path(made["path"]).read_bytes())
    real = EP.read_journal
    line = {"event": "erased", "id": "er-" + uuid.uuid4().hex}
    monkeypatch.setattr(EP, "read_journal", lambda *a, **k: list(real(*a, **k)) + [line])
    with pytest.raises(RS.Refused) as e:
        RS.restore(z, tmp_path / "fresh", by=rep, entity=vid)
    assert e.value.status == 409 and "make a new bundle" in str(e.value) and not (tmp_path / "fresh").exists()
    after = B.export({"entity": vid}, by=rep)
    RS.restore(after["path"], tmp_path / "fresh2", by=rep, entity=vid)
    assert (tmp_path / "fresh2" / "migration_bundle").is_dir()


# ══ what the reference migration found: the bundle of a business born under a mandate ═══════════════════════════════

def _brought_in(who, monkeypatch, tmp_path):
    """A made-up business born under a mandate, a person, a private room and their message assimilated into it."""
    from agentic_core.migration import assimilate as AS
    from test_g38_migration5 import _born, _land as _land38
    rep = who["rep"]
    mid, out = _born(rep)
    for name, head, rows, kind in (
            ("p.csv", ["source_id", "label", "role_as_stated"], [["U0", "Madeup One", "x"], ["U1", "Madeup Two", "x"]], "person"),
            ("c.csv", ["source_id", "kind", "title", "members"], [["C1", "private", "made-up room", "U0;U1"]], "channel"),
            ("m.csv", ["channel", "author", "body", "at"],
             [["C1", "U0", "made-up words of one", "2025-01-01T09:00:00Z"]], "message")):
        assert AS.batch(mid, kind, _land38(mid, rep, name, head, rows), by=rep)["refused"] == []
    return mid, out["entities"][0]["vsb_id"], rep


def test_g44a_a_born_businesss_bundle_carries_its_records_and_never_a_person_erased_since(monkeypatch, tmp_path):
    """P16.25 (the exit of the reference migration). A business born under a mandate leaves with its mandate, its
    crosswalk and its organisation's own stores (it left with none of them, and nothing said so); what the format does
    not carry is listed; a data subject erased after the bundle was made is never brought back: refused, nothing
    written; and a bundle that names no mandate for a born business is refused. The organisation's stores are walked
    because a register path's {vsb_id} is read as any one name."""
    from agentic_core import retention as R
    from agentic_core.migration import bundle as B, restore as RS
    from agentic_core.org.imported_people import imported_people
    for rel in ("org/vsb-0123456789/channels.json", "org/vsb-0123456789/messages/ch-0/seg/000001.json",
                "org/vsb-0123456789/knowledge.json"):
        assert R.entry_for(rel), rel
    assert not R.entry_for("org/vsb-0123456789/no_store_of_that_name.json")
    #  the whole data root moved for this test: a bundle is read from a snapshot of it, the customer list included
    from agentic_core import config
    from agentic_core.api import vsb as V
    from agentic_core.migration import mandate as M
    (tmp_path / "data" / "vsb_entities").mkdir(parents=True)
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(V, "_VSB_STORE", tmp_path / "data" / "vsb_entities")
    monkeypatch.setattr(M, "customer_entities_path", lambda: M.root() / "customer_entities.json")
    who = _people(monkeypatch, tmp_path, "g44x")
    mid, vid, rep = _brought_in(who, monkeypatch, tmp_path)

    def made(name):
        z = tmp_path / name
        z.write_bytes(pathlib.Path(B.export({"entity": vid}, by=rep)["path"]).read_bytes())
        return z
    early = made("early.zip")
    man, tmp = RS.open_bundle(early)
    assert man["bundle"]["mandates"] == [mid]
    rows = {n: RS._rows(tmp, n) for n in B.STORE_PARTITIONS}
    RS.close(tmp)
    stores = {r["store"] for rs in rows.values() for r in rs}
    assert {f"migrations/mandates/{mid}.json", f"migrations/{mid}/crosswalk.json", f"migrations/{mid}/assimilated.json",
            f"org/{vid}/channels.json", B.CUSTOMER_LIST} <= stores, sorted(stores)
    assert "made-up words of one" in json.dumps(rows) and not any(
        "blueprint.json" in o["path"] for o in man["omitted"])          # CHANGED ON PURPOSE (G159): the bundle carries it
    assert f"migrations/{mid}/blueprint.json" in stores
    out = RS.restore(early, tmp_path / "f1", by=rep, entity=vid)
    assert out["round_trip"] == "equal on canonical forms", out
    #  another business's records are never in it
    _mid2, vid2, rep2 = _brought_in(who | {"rep": who["other"]}, monkeypatch, tmp_path)
    assert vid2 not in json.dumps(rows) and rep2["user_id"] not in json.dumps(rows)
    #  the subject erased since: the early bundle is never restored; a new one is, and holds nothing of them
    one = {p["label"]: p["ws_id"] for p in imported_people(vid)}["Madeup One"]
    R.erase_subject(mid, one, by=rep)
    with pytest.raises(RS.Refused) as e:
        RS.restore(early, tmp_path / "f2", by=rep, entity=vid)
    assert e.value.status == 409 and "bring them back" in str(e.value) and not (tmp_path / "f2").exists()
    RS.restore(made("late.zip"), tmp_path / "f3", by=rep, entity=vid)
    left = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "f3").rglob("*") if p.is_file())
    assert "Madeup One" not in left and "made-up words of one" not in left and "Madeup Two" in left
    #  a bundle that names no mandate for a business born under one
    with monkeypatch.context() as mp:
        mp.setattr(B, "_mandates_of", lambda root, v: [])
        blind = made("blind.zip")
    with pytest.raises(RS.Refused) as e:
        RS.restore(blind, tmp_path / "f4", by=rep, entity=vid)
    assert "make a new bundle" in str(e.value) and not (tmp_path / "f4").exists()


def test_g44a_a_businesss_bundle_never_holds_words_its_owner_may_not_read(monkeypatch, tmp_path):
    """Review 1: the organisation's stores are in a snapshot now, so the business's bundle, handed to its owner or to an
    administrator under a grant, would have carried its members' direct messages, a mentee's unshared note, a person's
    own progress, drafts and notices. It carries what was imported and what every member reads; the rest is listed, and
    the round trip still holds. Another business's organisation store is never walked for this one."""
    from agentic_core import config, notifications
    from agentic_core.api import vsb as V
    from agentic_core.migration import bundle as B, mandate as M, restore as RS
    from agentic_core.org import comms
    (tmp_path / "data" / "vsb_entities").mkdir(parents=True)
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(V, "_VSB_STORE", tmp_path / "data" / "vsb_entities")
    monkeypatch.setattr(M, "customer_entities_path", lambda: M.root() / "customer_entities.json")
    who = _people(monkeypatch, tmp_path, "g44p")
    _mid, vid, rep = _brought_in(who, monkeypatch, tmp_path)
    org = tmp_path / "data" / "org"
    assert notifications._path("x").parent == tmp_path / "data" / "notifications"

    def put(p, doc):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc), encoding="utf-8")

    def msg(n, body, **more):
        return {"message_id": f"msg-{n:012d}", "seq": n, "author": "acct-one", "body": body, "acks": [{"by": "acct-ack"}],
                **more}
    ch = json.loads((org / vid / "channels.json").read_text(encoding="utf-8"))
    room = ch["channels"][0]["channel_id"]
    ch["channels"] += [{"channel_id": "ch-00000000000d", "kind": "direct", "title": "PRIVATE-title",
                        "members": ["acct-one", "acct-two"]},
                       {"channel_id": "ch-00000000000a", "kind": "announcements", "title": "PUBLIC-title", "members": []}]
    put(org / vid / "channels.json", ch)
    for cid, body in (("ch-00000000000d", "PRIVATE-direct"), ("ch-00000000000a", "PUBLIC-news")):
        put(org / vid / "messages" / cid / "head.json", {**comms._new_head(), "seq": 1, "marks": {"acct-mark": {"read": 1}}})
        put(org / vid / "messages" / cid / "seg" / "000001.json", {"messages": [msg(1, body)]})
    seg = org / vid / "messages" / room / "seg" / "000001.json"
    rows = json.loads(seg.read_text(encoding="utf-8"))
    rows["messages"].append(msg(2, "PRIVATE-after-import"))
    put(seg, rows)
    put(org / vid / "mentoring.json", {"offers": [], "pairs": [{"items": [{"text": "PRIVATE-note", "shared": False}]}]})
    put(org / vid / "ai_roles.json", {"roles": [], "drafts": [{"asked_by": "acct-one", "text": "PRIVATE-draft"}]})
    put(org / vid / "pathways.json", {"pathways": [], "progress": {"acct-one": {"PRIVATE-path": {"done": [1]}}}})
    put(org / vid / "meetings.json", {"meetings": [{"meeting_id": "mt-0", "title": "PRIVATE-meeting"}]})
    put(org / vid / "challenges.json", {"challenges": [{"title": "PUBLIC-challenge", "milestones": [
        {"by": "acct-one", "team": "PRIVATE-team"}]}]})
    put(org / vid / "knowledge.json", {"records": [
        {"title": "PUBLIC-item", "scope": {"kind": "entity"}},
        {"title": "PRIVATE-item", "scope": {"kind": "channel", "channel_id": "ch-00000000000d"}}],
        "derived": [{"asked_by": "acct-one", "question": "PRIVATE-question"}]})
    put(tmp_path / "data" / "notifications" / "acct-one.json", {"notices": [{"vsb_id": vid, "title": "PRIVATE-notice"}]})
    put(org / "vsb-00000000ff" / "assignments.json", {"assignments": [{"objective": "PRIVATE-other", "about": vid}]})

    z = tmp_path / "b.zip"
    z.write_bytes(pathlib.Path(B.export({"entity": vid}, by=rep)["path"]).read_bytes())
    man, tmp = RS.open_bundle(z)
    text = json.dumps([RS._rows(tmp, n) for n in B.PARTITIONS])
    RS.close(tmp)
    import re
    assert sorted(set(re.findall(r"PRIVATE-[a-z-]+", text))) == []
    assert "acct-mark" not in text and "acct-ack" not in text
    for held in ("PUBLIC-news", "PUBLIC-title", "PUBLIC-item", "PUBLIC-challenge", "made-up words of one"):
        assert held in text, held
    #  CHANGED ON PURPOSE (G159's review): said in fixed words with no count, whatever is held, so the list itself tells
    #  nobody that a private channel, a draft or a notice exists (test_g159_review_no_store_)
    said = {o["path"]: o["count"] for o in man["omitted"]}
    assert B.FIXED_SAID and all(said.get(w) == 0 for w, _y in B.FIXED_SAID), said
    assert RS.restore(z, tmp_path / "fresh", by=rep, entity=vid)["round_trip"] == "equal on canonical forms"


def test_g44a_a_snapshot_never_puts_back_what_a_person_ended_in_an_organisation():
    """Review 1: a snapshot copies the organisation's stores now, so a restore of one could have put back a removed
    channel member, an ended AI role, a withdrawn consent or a removed message, and an older copy of the commerce records
    could have let a signed mandate be charged again. Each is refused before anything is read; another store is not."""
    from agentic_core.ops import snapshots as SN
    v = "org/vsb-0123456789/"
    man = {"id": "snp-000000000000", "verification": {"state": "verified"}}
    refused = [v + x for x in ("channels.json", "messages/ch-0/seg/000001.json", "ai_roles.json", "knowledge.json",
                               "meeting_records.json", "mentoring.json", "assignments.json")]
    for rel in refused + ["notifications/acct-0.json", "interop/commerce/records.json", "projects.json"]:
        man["files"] = [{"path": rel, "sha256": "0" * 64}]
        if rel == "projects.json":
            assert SN._restore_args(man, rel)["path"] == rel
            continue
        with pytest.raises(SN.Refused) as e:
            SN._restore_args(man, rel)
        assert e.value.status == 409 and "no restore puts" in e.value.detail, rel


def test_g44a_the_refusals_never_stop_an_honest_restore_of_the_whole_installation(tmp_path):
    """Review 2: no restore of ONE store puts back an organisation's stores, a person's notices or the commerce records;
    the platform's own backup of the whole data root carries every one and puts every one back, byte for byte."""
    import os
    import subprocess
    from agentic_core.ops import snapshots as SN
    data, env = tmp_path / "data", {k: v for k, v in os.environ.items() if k not in (
        "PROJECTS_DIR", "WORKSTATION_UEG_PATH", "LISTINGS_DIR", "PROPOSALS_DIR", "SYNTHESIS_OUTPUT_DIR")}
    env.update(DATA_DIR=str(data), WORKSTATION_DATA_DIR=str(data))
    rels = ["org/vsb-0123456789/channels.json", "org/vsb-0123456789/messages/ch-0/seg/000001.json",
            "notifications/acct-0.json", "interop/commerce/records.json", "projects.json"]
    for i, rel in enumerate(rels):
        (data / rel).parent.mkdir(parents=True, exist_ok=True)
        (data / rel).write_text(json.dumps({"made_up": i}), encoding="utf-8")
    for rel in rels[:-1]:
        with pytest.raises(SN.Refused):
            SN._restorable(rel)

    def tool(*a):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "backup_stores.py"), *a], env=env, cwd=str(ROOT),
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, (a, r.stdout[-500:], r.stderr[-500:])
    tool("backup", "--to", str(tmp_path / "out"))
    [z] = (tmp_path / "out").glob("*.zip")
    tool("restore", str(z), "--into", str(tmp_path / "fresh"))
    assert {p.relative_to(tmp_path / "fresh").as_posix(): p.read_bytes() for p in (tmp_path / "fresh").rglob("*")
            if p.is_file()} == {rel: (data / rel).read_bytes() for rel in rels}


def test_g44a_a_search_no_provider_was_asked_for_is_never_said_to_be_sent():
    """What journey G found: an enquiry's answer said sent: True, and "evidence up to" a time, with retrieval off. The
    answer's word is now computed from the providers' own states (the journey drives it through the route)."""
    import ast
    for rel in ("search.py", "enquiry.py"):
        tree = ast.parse((ROOT / "agentic_core/science" / rel).read_text(encoding="utf-8"))
        for d in (n for n in ast.walk(tree) if isinstance(n, ast.Dict)):
            for k, v in zip(d.keys, d.values):
                if isinstance(k, ast.Constant) and k.value == "sent":
                    assert not (isinstance(v, ast.Constant) and v.value is True), (rel, v.lineno)
