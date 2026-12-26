"""W1716 (M12; FU-1862, P4.2) - THE RETENTION DRIVE: made-up people write through the platform's own routes, in a
process of their own, on a fresh data root, so the stores whose bytes then hold a person's canary can be read.

Run only by the retention guards (test_w1716_, test_w1717_), never on the real data root: it refuses a root that is
not a fresh temporary folder, and every root an environment variable can move (agentic_core.retention.MOVABLE_ROOTS)
must point inside it before anything is imported. Sign-in is turned on in THIS process's environment only, by the
guard that starts it (the tree sets no switch); AI_DISABLE_LOCAL=1, so every model call is the native floor.

    python integration_tests/retention_drive.py SPEC.json OUT.json

SPEC: {"roots": [VARIABLE, ...], "people": [{"name", "canary", "entity": bool}], "erase": [name, ...],
"after": bool}. Each person writes
the flows in FLOWS with their canary in every text; "erase" then runs agentic_core.retention.erase for each name, as
the administrator's command does; "after" probes the account with a token issued before. OUT holds, per person, the
flows' statuses, the entity ids, the UEG chain's count and verdict, and each erasure's report. The canary never
reaches a tracked file: it is made by the guard for one run.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))     # the tree the guard runs in
FLOWS = ("workspace", "profile", "project", "support_ask", "support_rating", "support_claim", "avatar_chat",
         "upload", "domain_tool", "genesis", "board_pack", "economy_cycle", "deliverable", "gmp_record", "feedback",
         "change_request", "care_hold", "evidence")


def main(spec_path: str, out_path: str) -> int:
    spec = json.loads(pathlib.Path(spec_path).read_text(encoding="utf-8"))
    root = pathlib.Path(os.environ["DATA_DIR"]).resolve()
    #  the fresh root: every movable root inside it, before any agentic_core import (the stores bind at import)
    for var in ["WORKSTATION_DATA_DIR", *spec["roots"]]:
        val = os.environ.get(var)
        moved = pathlib.Path(val).resolve() if val else None
        if moved is None or moved != root and root not in moved.parents:
            print(f"refused: {var} is not inside the drive's fresh root", file=sys.stderr)
            return 2
    if (root / "users.json").exists() or os.environ.get("AI_DISABLE_LOCAL") != "1":
        print("refused: the root is not fresh, or local inference is not off", file=sys.stderr)
        return 2
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core.auth import core
    out = {"people": {}, "erased": {}, "after": {}}
    with TestClient(app, raise_server_exceptions=False) as c:
        import asyncio
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        pw = "a made-up password for the retention drive"
        users = core._load_users()
        for p in spec["people"]:
            users[p["name"]] = {"user_id": p["name"] + "-id", "username": p["name"], "role": "user",
                                "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z",
                                "api_keys": []}
        users["w1716-adm"] = {"user_id": "w1716-adm-id", "username": "w1716-adm", "role": "admin",
                              "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z",
                              "api_keys": []}
        users["w1716-rev"] = {"user_id": "w1716-rev-id", "username": "w1716-rev", "role": "user",
                              "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z",
                              "api_keys": []}
        #  G146 (FU-3134) - the drive's made-up people stand for accounts a gated route made; written by hand and
        #  carrying no record of one, each would be refused every flow while the core's gate refuses
        from agentic_core.auth import account_origin
        for made in users.values():
            account_origin.stamp(made, "register", gate_asked=True)
        core._save_users(users)
        #  W1900 - the drive's administrator stands in for the Owner's acts on the machine and has no second factor; the
        #  required factor is test_w1900_'s to hold, so it is turned off in this drive's own process only
        from agentic_core.auth import second_factor as _sf1900
        _sf1900.REQUIRED_ENFORCED = False

        def token(name):
            r = c.post("/api/v1/auth/token", data={"username": name, "password": pw})
            return {"Authorization": "Bearer " + r.json()["access_token"]} if r.status_code == 200 else {}
        adm = token("w1716-adm")
        #  W1718 - a clinical reviewer engaged by the administrator, so a held score is kept for them
        out["reviewer"] = c.post("/api/v1/care/reviewers", headers=adm, json={
            "account": "w1716-rev", "role": "a made-up registered nurse"}).status_code
        for p in spec["people"]:
            out["people"][p["name"]] = _drive(c, token(p["name"]), adm, p)
        before = {p["name"]: token(p["name"]) for p in spec["people"]}
        out["chain_before"] = _chain()
        if spec.get("snapshot"):                       # every file's sha256 and each canary's files, before
            import hashlib
            from agentic_core import retention
            out["snapshot"] = {f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
                               for f in sorted(root.rglob("*")) if f.is_file()}
            out["reach_before"] = {p["canary"]: sorted(retention.canary_reach(root, p["canary"]))
                                   for p in spec["people"]}
        if spec.get("erase"):
            from agentic_core import retention
            for name in spec["erase"]:
                out["erased"][name] = retention.erase(name)
            out["chain_after"] = _chain()
        if spec.get("after"):
            for name, h in before.items():
                out["after"][name] = {
                    "old_token": c.get("/api/v1/user/workspace", headers=h).status_code,
                    "sign_in": c.post("/api/v1/auth/token", data={"username": name, "password": pw}).status_code,
                    "register_again": c.post("/api/v1/auth/register", headers=adm, json={
                        "username": name, "password": pw}).status_code}
    pathlib.Path(out_path).write_text(json.dumps(out), encoding="utf-8")
    return 0


def _chain():
    """The UEG chain's verdict and its count of events, read through its own verify_chain."""
    from agentic_core.gaas.v5.ueg import UEGLogger
    v = UEGLogger().verify_chain()
    return {"count": v.get("events"), "verifies": bool(v.get("valid"))}


def _drive(c, h, adm, p):
    """Every flow, with the canary in each text; each status kept (a flow that fails is a finding, not a crash)."""
    k = p["canary"]
    st, ids = {}, {}

    def go(flow, method, path, **kw):
        try:
            r = c.request(method, path, headers=kw.pop("headers", h), **kw)
            st[flow] = r.status_code
            try:
                return r.json()
            except ValueError:
                return {}
        except Exception as exc:                                  # a flow that raised: said, never hidden
            st[flow] = f"raised {exc.__class__.__name__}"
            return {}
    go("workspace", "PUT", "/api/v1/user/workspace", json={
        "history": [{"id": "w1716-r1", "prompt": f"my workspace note {k}", "output": f"an answer about {k}"}],
        "prefs": {"note": f"pref {k}"}})
    go("profile", "PUT", "/api/v1/user/profile", json={"about_you": f"about me {k}", "goals": f"goals {k}"})
    j = go("project", "POST", "/api/v1/projects/", json={"title": f"project {k}", "description": f"about {k}"})
    ids["project"] = (j or {}).get("id") or (j or {}).get("project_id")
    j = go("support_ask", "POST", "/api/v1/support/ask", json={"query": f"how do I export my work {k}"})
    ids["ticket"] = (j or {}).get("ticket_id")
    go("support_rating", "POST", "/api/v1/support/satisfaction", json={"subject": f"support {k}", "rating": 4,
                                                                       "comment": f"helpful {k}"})
    go("avatar_chat", "POST", "/api/v1/avatar/chat", json={"session_id": None, "message": f"hello there {k}",
                                                           "context": "general"})
    go("upload", "POST", "/api/v1/ingest/", files={"file": (f"note-{k}.txt", f"an uploaded note {k}".encode(),
                                                            "text/plain")}, data={"category": "document"})
    go("domain_tool", "POST", "/api/v1/care/care-plan", json={"patient_profile": {"about": f"a made-up person {k}"},
                                                              "care_needs": [f"needs {k}"]})
    if p.get("entity", True):
        j = go("genesis", "POST", "/api/v1/genesis/establish", json={"problem": f"a made-up venture {k}",
                                                                      "ship_output": False, "name": f"Venture {k}"})
        vid = (j or {}).get("vsb_id")
        ids["entity"] = vid
        if vid:
            go("board_pack", "POST", f"/api/v1/vsb/{vid}/board-pack")
            go("economy_cycle", "POST", "/api/v1/economy/cycle", json={"vsb_id": vid, "revenue": 50.0})
            j = go("deliverable", "POST", "/api/v1/deliverables/produce", json={
                "type": "report", "title": f"report {k}", "brief": f"a brief {k}", "vsb_id": vid})
            ids["deliverable"] = (j or {}).get("id") or (j or {}).get("deliverable_id")
            go("support_claim", "POST", "/api/v1/support/claims", json={
                "artefact_kind": "deliverable", "artefact_id": str(ids["deliverable"]),
                "what_is_wrong": f"it was wrong about {k}"})
            go("change_request", "POST", "/api/v1/cca/submit", json={"title": f"change {k}",
                                                                     "description": f"a change {k}", "vsb_id": vid})
            #  G56 (W1926, P6.15) - the entity's own customers: a made-up customer, a request, its move and the rating
            #  the customer gave, each carrying the canary
            j = go("customer", "POST", f"/api/v1/vsb/{vid}/customers", json={
                "name": f"a made-up customer {k}", "note": f"a note {k}", "made_up": True})
            cid = ((j or {}).get("customer") or {}).get("customer_id")
            j = go("customer_request", "POST", f"/api/v1/vsb/{vid}/customers/{cid}/requests",
                   json={"what": f"a request {k}"})
            rid = ((j or {}).get("request") or {}).get("request_id")
            go("customer_answered", "POST", f"/api/v1/vsb/{vid}/customers/requests/{rid}/move",
               json={"to": "answered", "note": f"answered {k}"})
            go("customer_rating", "POST", f"/api/v1/vsb/{vid}/customers/requests/{rid}/rating", json={
                "score": 4, "given_on": "2026-12-01", "how_given": "in writing", "customer_words": f"thank you {k}"})
    go("gmp_record", "POST", "/api/v1/science/gmp/records", json={"record_id": f"BR-{k[-6:]}", "kind": "batch_record",
                                                                  "body": f"a batch {k}"})
    go("feedback", "POST", "/api/v200/contribute/feedback", json={"text": f"feedback {k}", "page": "/"})
    go("care_hold", "POST", "/api/v1/care/risk-assess", json={
        "tool": "news2", "purpose": "direct_care", "reviewer": "w1716-rev", "clinical_context": f"a made-up ward {k}",
        "patient_data": {"respiratory_rate": 22, "spo2": 93, "on_oxygen": False, "systolic_bp": 105,
                         "heart_rate": 115, "consciousness": "alert", "temperature": 38.5}})
    #  W2302 (SC02) - the evidence store has no write route yet (the adapters and the library call its writers), so its
    #  flow writes through the writers, as the person's account (its user_id, made in main): a source, a span, a claim,
    #  a link and an interpretation
    try:
        from agentic_core.science import claims as _cl2302, evidence as _ev2302
        acct = p["name"] + "-id"
        src = _ev2302.add_source(acct, None, {"ids": {"doi": f"10.5555/w1716.{k}"}, "title": f"a made-up study {k}",
                                              "authors": [f"a made-up author {k}"],
                                              "rights": {"abstract_may_be_stored": True}}, "entered_by_person")
        spn = _ev2302.add_span(acct, None, src["id"], {"kind": "abstract"}, f"a made-up abstract {k}",
                               "entered_by_person")
        clm = _cl2302.add_claim(acct, None, {"text": f"a made-up finding {k}", "kind": "finding",
                                             "origin": {"kind": "person"}})
        _cl2302.add_link(acct, None, {"claim_id": clm["id"], "span_id": spn["id"], "relation": "supports",
                                      "made_by": {"kind": "person"}})
        _cl2302.add_interpretation(acct, None, clm["id"], f"my reading {k}")
        st["evidence"], ids["source"] = 201, src["id"]
    except Exception as exc:                                      # a flow that raised: said, never hidden
        st["evidence"] = f"raised {exc.__class__.__name__}"
    return {"status": st, "ids": ids}


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
