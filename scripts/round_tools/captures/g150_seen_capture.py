"""Capture Seen.g150.fixture.json from the app's own routes, on a fresh isolated store (usage: g150_seen_capture.py
TREE OUT).

G150 (FU-2171, FU-399): the answers the claims a person asking for help, a learner, a person paying or a person deciding
sees, and no kept capture held. No model installed, sign-in off, no switch given a value, nothing outside reached. Where
a claim needs a model's words, the route's own call is replaced in this process by one that answers made-up words under
a made-up name, as each claim's spine test does:
  refine        a Religion tool's draft rewritten: withheld, then (a made-up scholar on this store's roster approving
                that exact text through the review route) shown with who approved it (test_rel_refine_, test_w806_);
  translation   made-up teaching text, its composed translation withheld (test_w693_);
  lesson        a composed tajwid lesson approved the same way, with the label its answer gives (test_w1772_);
  research      a Law research answer whose made-up text names one Act the register holds and one no register names
                (test_w1170_);
  project       a made-up project whose description was then changed (test_p514_);
  economy       a made-up entity: the reads the page makes on opening; a cycle that lost money; after a profitable
                cycle and a transfer out, the board pack; a payout request approved and not yet paid; a waterfall kept
                from before the bound; and the living entities after a heartbeat visit that raised (test_w672_,
                test_w503g_, test_w699_, test_p330_r5_, test_w468_), and its ledger made unreadable. Virtual WST;
                nothing real moves;
  cca           three made-up changes a person decides: one the delivery-method gate kept from being approved by
                itself, one pre-validated by the health gate alone, one approved by a review before the rule changed,
                planted on its record as the spine plants one, waiting for the Board (test_w509_, test_p330_r6_,
                test_w464_)."""
import asyncio
import json
import os
import pathlib
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="g150seen_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), LISTINGS_DIR=os.path.join(d, "listings"),
                  AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                   # noqa: E402
from agentic_core.ai.gateway import gateway                 # noqa: E402
import agentic_core.ai.native.model_resource as mr          # noqa: E402
import agentic_core.api.change_control as cc               # noqa: E402
import agentic_core.api.law as law                          # noqa: E402
import agentic_core.api.qep_intelligence as qi              # noqa: E402
import agentic_core.api.refine as rf                        # noqa: E402
import agentic_core.economy.governance as gv                # noqa: E402
import agentic_core.economy.living_vsbs as lv               # noqa: E402
import agentic_core.economy.metabolism as mb                # noqa: E402
from agentic_core.app_mvp import app                        # noqa: E402
from agentic_core.config import store_lock                  # noqa: E402
from agentic_core.economy import owner_payments as op       # noqa: E402
from agentic_core.organism import heartbeat as hb           # noqa: E402

E = "waqf_ltd_hybrid"
MODEL = "g150-made-up-model"


def kept(r, ask=None):
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": r.json()}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def post(url, ask, code=200):
        r = c.post(url, json=ask)
        assert r.status_code == code, (url, r.status_code, r.text[:300])
        return kept(r, ask)

    def approve(body):
        """The one waiting item holding this text, approved by the made-up scholar through the review route."""
        q = c.get("/api/v1/scholar-review/queue").json()["items"]
        it = next(i for i in q if i.get("body") == body)
        post("/api/v1/scholar-review/decide", {"content_key": it["content_key"], "scholar_id": "g150", "approve": True,
                                               "seen_hash": it["body_hash"]})
    post("/api/v1/scholar-review/roster", {"scholar_id": "g150", "name": "A made-up scholar", "credential": "stated"})

    REWRITE = "G150 made up: the same study note, in fewer words."

    async def _ai(prompt, agent, **kw):
        return REWRITE, {"served_by": MODEL, "is_external": False}
    rf.ai_text = _ai
    ask = {"previous": "G150 made up: a study note, as the person wrote it.", "instruction": "make it shorter",
           "context": "A tool", "source_endpoint": "/api/v1/religion/quran-tafsir"}
    out["refine_withheld"] = post("/api/v1/refine", ask)
    approve(REWRITE)
    out["refine_approved"] = post("/api/v1/refine", ask)

    WORDS = {"text": "G150 MADE-UP COMPOSED WORDS"}

    async def _meta(prompt, **kw):
        return {"output": WORDS["text"], "served_by": MODEL, "is_external": False}
    real_models, real_meta = mr.local_models, gateway.query_meta
    mr.local_models = lambda: ["a-made-up-model"]
    gateway.query_meta = _meta
    out["translation"] = post("/api/v1/qep/translation/translate", {"text": "G150 made up: be kind to your neighbour",
                                                                   "target_language": "French", "preserve_tajweed": True})
    TRANSLATED, WORDS["text"] = WORDS["text"], "G150 MADE-UP COMPOSED LESSON"
    out["lesson_withheld"] = post("/api/v1/qep/tajweed/lesson", {"rule_name": "idgham"})
    approve(WORDS["text"])
    out["lesson_approved"] = post("/api/v1/qep/tajweed/lesson", {"rule_name": "idgham"})
    mr.local_models = real_models
    del gateway.query_meta

    async def _law(prompt, agent, **kw):
        return ("## The law\nThe Employment Rights Act 1996 applies. The Made Up Fairness Act 2031 would apply too.",
                {"served_by": MODEL, "is_external": False})
    law.ai_text = _law
    out["research"] = post("/api/v1/law/research", {"question": "what does the law say about a fair dismissal?"})

    made = post("/api/v1/projects/", {"title": "G150 made up: a walking bus", "description": "Walk my street's children "
                                      "to school together", "domain": "operations"}, 201)
    pid = made["body"]["id"]
    r = c.patch(f"/api/v1/projects/{pid}", json={"description": "A rota of adults who walk eleven children to school"})
    assert r.status_code == 200, r.text[:300]
    out["project"] = kept(r)
    out["projects"] = kept(c.get("/api/v1/projects/"))

    est = [post("/api/v1/genesis/establish", {"problem": "G150 made up: a tool library for one street", "name": n,
                                              "ship_output": False})["body"]["vsb_id"]
           for n in ("G150 Tool Library", "G150 Seed Swap")]
    V, W = est
    PAY, PACK = f"/api/v1/economy/owner-payments?vsb_id={V}", f"/api/v1/economy/board-pack?vsb_id={V}&entity_type={E}"
    FALL, LIVING = f"/api/v1/economy/waterfall?vsb_id={V}&entity_type={E}", "/api/v1/economy/living-vsbs"
    opening = ["/api/v1/economy/entity-types", LIVING, PAY, PACK, FALL,
               f"/api/v1/economy/ventures/portfolio?vsb_id={V}", f"/api/v1/economy/ventures/candidates?vsb_id={V}&top=5",
               f"/api/v1/economy/transfers/open?from_vsb={V}", f"/api/v1/economy/transfers/intake-sources?vsb_id={V}",
               "/api/v1/economy/charity/directives", "/api/v1/economy/charity/candidates?top=12",
               "/api/v1/economy/contracts"]
    eco = {"vsb_id": V, "opening": {p: kept(c.get(p)) for p in opening}}
    eco["loss"] = post("/api/v1/economy/cycle", {"vsb_id": V, "entity_type": E, "revenue": 1000, "costs": 4000})
    eco["after_loss"] = {p: kept(c.get(p)) for p in (PAY, PACK)}
    post("/api/v1/economy/cycle", {"vsb_id": V, "entity_type": E, "revenue": 10000, "costs": 3000})
    eco["transfer"] = post("/api/v1/economy/transfer", {"from_vsb": V, "to_vsb": W, "amount": 25})
    eco["pack_split"] = kept(c.get(PACK))
    owner = (op._registry_owner(V) or {}).get("owner")
    op.accrue(V, 100.0, owner, memo="G150 made-up accrual", simulated=False)
    held = post("/api/v1/economy/owner-payments/payout", {"vsb_id": V, "amount": 40})["body"]
    cid = held["governance"]["cca_id"]
    r = c.post(f"/api/v1/cca/{cid}/review", json={"override_decision": "approved", "admin_decision_for_critical": True,
                                                     "reviewer_notes": "G150 made-up reason"})
    assert r.status_code == 200, r.text[:300]
    eco["pay_approved"] = kept(c.get(PAY))
    with store_lock(mb._WATERFALL_OVERRIDES):
        rows = mb._load_waterfall_overrides()
        rows[V] = {"owner": 0.97, "self_investment": 0.01, "capital_fund": 0.02, "user_projects": 0.0, "charity": 0.0}
        mb._save_waterfall_overrides(rows)
    eco["out_of_bound"] = kept(c.get(FALL))
    real = gv.governed_cycle_sync

    def _raises(*a, **k):
        raise RuntimeError("G150 made up: this entity's cycle raised")
    from agentic_core.economy import revenue as rev
    rev.record_event(V, "revenue", 400.0, "marketplace", ref="g150")
    gv.governed_cycle_sync = _raises
    lv.operate_vsb(V)
    gv.governed_cycle_sync = real
    eco["living_failed"] = kept(c.get(LIVING))
    LEDGER = f"/api/v1/economy/ledger/{V}"
    eco["ledger"] = kept(c.get(LEDGER))
    path = next(p for p in sorted(pathlib.Path(d).rglob("*.json")) if V in p.name and "ledger" in p.as_posix())
    path.write_text("{not json", encoding="utf-8")
    eco["ledger_unread"] = kept(c.get(LEDGER))
    out["economy"] = eco

    #  a person deciding a change: one the delivery-method gate kept from being approved by itself, one pre-validated by
    #  the health gate alone, and one a review approved before the rule changed, which waits for the Board
    real_ctx = cc.biobus.organism_context

    def _healthy():
        x = dict(real_ctx())
        x.update(composite_health=0.87, composite_health_measured_only=0.87, composite_health_measured_weight=0.4,
                 mode_decidable=True, immune={**(x.get("immune") or {}), "threat_level": "NOMINAL"})
        return x
    cc.biobus.organism_context = _healthy                    # as the spine's own helper states a healthy organism
    withheld = post("/api/v1/cca/submit", {"title": "G150 made up: a clearer label", "change_type": "config_minor",
                                           "description": "G150 made up: a clearer label on one button"})
    gated = post("/api/v1/cca/submit", {"title": "G150 made up: a new reader", "change_type": "code_change",
                                        "description": "G150 made up: a reader of one more file type",
                                        "rationale": "G150 made up: people asked", "affected_systems": ["ingest"]})
    waits = post("/api/v1/cca/submit", {"title": "G150 made up: a second reader", "change_type": "code_change",
                                        "description": "G150 made up: another", "rationale": "G150 made up",
                                        "affected_systems": ["ingest"]})
    gid, wid = gated["body"]["cca_id"], waits["body"]["cca_id"]
    cc.biobus.organism_context = real_ctx
    r = c.post(f"/api/v1/cca/{gid}/twin-prevalidate", json={})
    assert r.status_code == 200, r.text[:300]
    rec = cc._load_change(wid)
    rec.update(status="approved", decision_source="model_decision_marker")
    cc._save_change(rec)
    out["cca"] = {"withheld": withheld["body"]["cca_id"], "gated": gid, "waits": wid, "queue": kept(c.get("/api/v1/cca")),
                  "records": {i: kept(c.get(f"/api/v1/cca/{i}")) for i in (withheld["body"]["cca_id"], gid, wid)}}

b = out["refine_withheld"]["body"]
assert b["refine_withheld"] is True and REWRITE not in json.dumps(b), b
assert out["refine_approved"]["body"]["refine_withheld"] is False and out["refine_approved"]["body"]["refined"] == REWRITE
assert out["translation"]["body"]["translation"] is None and TRANSLATED not in json.dumps(out["translation"])
assert out["lesson_approved"]["body"]["approved_label"]["reviewer"], out["lesson_approved"]["body"]
assert len(out["research"]["body"]["authorities"]["withheld"]) == 1 and "Made Up" not in json.dumps(out["research"])
assert out["project"]["body"]["first_description"] != out["project"]["body"]["description"]
assert eco["loss"]["body"]["cycle"]["cycle_result_wst"] < 0, eco["loss"]["body"]
pl = eco["pack_split"]["body"]["profit_and_loss"]
assert pl["reserve_fund_live_wst"] != pl["total_reserves_wst"], pl
assert [q["state"] for q in eco["pay_approved"]["body"]["payout_requests"]] == ["approved_not_applied"], eco["pay_approved"]
assert eco["out_of_bound"]["body"]["out_of_bound"], eco["out_of_bound"]
assert any(v["vsb_id"] == V and v["economy_held"]["last_visit_error"] for v in eco["living_failed"]["body"]["living_vsbs"])
rows = {x["cca_id"]: x for x in out["cca"]["queue"]["body"]["changes"]}
assert rows[out["cca"]["withheld"]].get("auto_approval_withheld"), rows[out["cca"]["withheld"]]
assert rows[wid]["awaiting_board_ratification"] is True, rows[wid]
assert out["cca"]["records"][gid]["body"]["twin_prevalidation"]["method"], out["cca"]["records"][gid]
assert eco["ledger_unread"]["status"] == 503, eco["ledger_unread"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=True) + "\n")
print("captured", len(json.dumps(out)))
