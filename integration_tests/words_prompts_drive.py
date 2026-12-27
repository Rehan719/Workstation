"""G186 (FU-3517) - the prompts drive: whose words each person's prompt holds, read at the gateway as each is asked.

Made-up people, each with a mark: adama (an administrator) directs the Board and sets the platform's plan; alice owns a
business that carol and david are members of. Each then asks the AI CEO, a cascade, an answer from the business's records and
the avatar, and every prompt the gateway is handed is read for the other people's marks. What the interaction log and the
recall store keep of them is read after. Run only by test_g186_prompts.py (and by hand), in a process of its own, on a fresh
data root (bundle_marks_drive.py, whose start() and world() it uses): sign-in on in this process only, no outward connection.

    python integration_tests/words_prompts_drive.py OUT.json"""
from __future__ import annotations

import json
import os
import pathlib
import sqlite3
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bundle_marks_drive as M  # noqa: E402


def marks(text):
    return sorted(p for p, m in M.MARK.items() if m in str(text or ""))


def main(to):
    data = pathlib.Path(os.environ["DATA_DIR"])
    if any(data.iterdir()):
        raise SystemExit("the drive runs on a fresh data root alone")
    d = M.start(data)
    M.world(d, data)
    out, asked, at = {"prompts": {}, "answers": {}, "codes": {}}, [], {"who": "", "step": ""}
    from agentic_core.ai.gateway import gateway
    from agentic_core.ai import data_class
    meta, stream = gateway.query_meta, gateway.stream_meta

    def note(prompt, agent, k):
        with data_class.kept_here(None):
            asked.append((at["step"], at["who"], agent, marks(prompt), k.get("data_class")))

    async def query_meta(prompt, *a, **k):
        note(prompt, k.get("agent", ""), k)
        return await meta(prompt, *a, **k)

    async def stream_meta(prompt, *a, **k):
        note(prompt, k.get("agent", ""), k)
        async for ev in stream(prompt, *a, **k):
            yield ev
    gateway.query_meta, gateway.stream_meta = query_meta, stream_meta
    ea, eb = d.biz["alice"], d.biz["bobby"]

    def ask(step, who, method, url, body=None):
        at.update(step=step, who=who)
        r = d.c.request(method, url, headers=d.H[who], json=body)
        out["codes"][f"{step} {who}"] = r.status_code
        out["answers"][f"{step} {who}"] = marks(r.text)
        return r

    ask("instruct", "adama", "POST", "/api/v1/board/chief/instruct", {"instruction": d.word("adama", "platform direction"),
                                                                      "cascade_to_ceo": False})
    ask("plan", "adama", "POST", "/api/v1/business-plan/set", {"mission": d.word("adama", "platform mission")})
    r = ask("objective", "adama", "POST", "/api/v1/business-plan/objective", {"title": d.word("adama", "objective"), "kpi": "one"})
    oid = (r.json().get("objective") or r.json()).get("id") if r.status_code == 200 else None
    #  a directive the platform's Board resolved for each business
    p = data / "board_directives.json"
    rows = json.loads(p.read_text(encoding="utf-8"))
    for k, v in (("alice", ea), ("bobby", eb)):
        rows.append({"kind": "board_directive", "topic": d.word(k, "business direction"), "instruction": d.word(k, "business direction"),
                     "resolution": d.word(k, "business direction"), "business_plan_scope": v, "domain": "enterprise"})
    p.write_text(json.dumps(rows), encoding="utf-8")
    for who in ("alice", "bobby", "carol", "david", "paren", "adama"):
        r = ask("ceo", who, "POST", "/api/v138/ceo/chat", {"message": d.word(who, "what has the Board directed?")})
        out["answers"][f"said {who}"] = "which are for the Owner and administrators" in r.text
    ask("ceo-own", "alice", "POST", "/api/v138/ceo/chat", {"message": d.word("alice", "and my own?"), "scope": ea})
    ask("ceo-other", "carol", "POST", "/api/v138/ceo/chat", {"message": d.word("carol", "and theirs?"), "scope": ea})
    r = ask("cascade", "alice", "POST", "/api/v1/swarm/cascade", {"mission": d.word("alice", "mission"), "csuite_roles": ["CTO"],
                                                                "objective_id": oid})
    out["bound"] = (r.json().get("plan_binding") or {}).get("result")
    ask("cascade", "adama", "POST", "/api/v1/swarm/cascade", {"mission": d.word("adama", "mission"), "csuite_roles": ["CTO"]})
    out["objective"] = [bool(oid), "org_cascade_run" in ask("plan-read", "adama", "GET", "/api/v1/business-plan").text]
    ask("align", "alice", "POST", "/api/v1/cognition/align", {"execute": True})
    #  the business's records: one for the whole business from each member, and one in a channel paren does not read
    kn = f"/api/v1/org/{ea}/knowledge"
    for who in ("alice", "carol", "david"):
        ask("record", who, "POST", kn, {"kind": "sop", "title": d.word(who, "till"), "body": f"{M.MARK[who]} The till is counted at nine.",
                                       "review_by": "2030-01-01"})
    r = ask("direct", "alice", "POST", f"/api/v1/org/{ea}/channels", {"kind": "group", "title": d.word("alice", "two of us"),
                                                                    "members": [d.seat["david"]]})
    ask("record-two", "david", "POST", kn, {"kind": "sop", "title": d.word("david", "safe"), "review_by": "2030-01-01",
                                           "body": f"{M.MARK['david']} The safe word is pangolin.", "channel_id": r.json().get("channel_id")})
    for step, who, q in (("answer", "alice", "when is the till counted"), ("answer", "carol", "when is the till counted"),
                         ("answer-safe", "alice", "which safe word is pangolin"), ("answer-safe", "carol", "which safe word is pangolin"),
                         ("answer-out", "paren", "when is the till counted")):
        ask(step, who, "POST", f"{kn}-answers", {"question": q})
    #  the avatar on a business: its owner, a member, another person, an administrator; then once it is a customer's business
    for step in ("avatar", "avatar-customer"):
        for who in ("alice", "carol", "paren", "adama"):
            ask(step, who, "POST", "/api/v1/avatar/chat", {"message": d.word(who, "question"), "vsb_id": ea})
        if step == "avatar":
            from agentic_core.migration.mandate import customer_entities_path
            f = customer_entities_path()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps([{"vsb_id": ea}]), encoding="utf-8")
    ask("ceo-customer", "adama", "POST", "/api/v138/ceo/chat", {"message": d.word("adama", "and now?")})
    for step, who, agent, got, cls in asked:
        k = f"{step} {who}"
        out["prompts"][k] = sorted({*out["prompts"].get(k, []), *got})
    con = sqlite3.connect(str(data / "interactions.db"))
    whos = {v: k for k, v in d.names.items()}
    out["log"] = [[a, whos.get(o, o), marks(q), marks(r), (q or "")[:200], (r or "")[:200], s]
                  for a, q, r, o, s in con.execute("SELECT agent, user_query, ai_response, owner_id, said FROM logs "
                                                   "WHERE agent = 'org_drafter'")]
    con.close()
    out["memory"] = [m["metadata"].get("agent") for m in json.loads((data / "memory.json").read_text(encoding="utf-8"))
                     if m["metadata"].get("agent") == "org_drafter"]
    pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1])
