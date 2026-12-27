"""G180 - A SENSITIVE RECORD PUT RIGHT NEEDS BOTH (FU-3497), AND THE AUTHORITY REGISTER CARRIED OUT ON THE PAGE (FU-3498).

    test_g180_fu9180_  migration.remediate_sensitive: the customer's representative AND the Board, never one alone, whoever
                       filed it deciding neither side; what it would do shown only to who may read the mandate already
    test_g180_fu9181_  the register's acts over HTTP: no act without its two agreements; a stale, used, other business's or
                       other function's approval refused; a double press acting once; the page's own rendered tests
    test_g180_layout_  the page in a real browser at 375 px and 320 px, both themes, by the keyboard (where one is installed)
    test_g180_records_ the coordinator's decision recorded as theirs, never as the Owner's words

Made-up people, businesses and records in this test's own data root; sign-in is set by monkeypatch in this process only.
No switch is flipped, nothing connects outward."""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g164_owner_rulings import _doc, _read, _soon, g60_client, move  # noqa: E402,F401
from test_mvp_spine import client  # noqa: E402,F401

KIND = "migration.remediate_sensitive"
SOURCE_ID = "MADE-UP-SOURCE-PERSON-1"


def _role(m, who, role):
    users = json.loads(m.store.read_text(encoding="utf-8"))
    users[m.full[who]]["role"] = role
    m.store.write_text(json.dumps(users), encoding="utf-8")


def test_g180_fu9180_a_sensitive_record_is_put_right_only_when_the_representative_and_the_board_agree_and_no_filer_decides(move):
    """The coordinator's decision of 26 December 2026 (under the Owner's standing ruling to go with the recommendation),
    driven over HTTP with an ORDINARY representative and one person's record to be joined to an existing one. R1 filed and
    decided by nobody; R2 the Board alone; R3 two administrators, neither the representative; R4 the representative alone;
    R5 the filer confirming for the Board, however many administrators there are; R6 a representative who filed it, at the
    page, at Change Control's door and again at the act; R7 what it would do is shown to the representative (its names
    fenced) and to nobody else: another person, an administrator without a grant, Change Control's record; R8 the
    representative's page does not file it; R9 one approval, one join; R10 a re-seal asks for both too."""
    from agentic_core.migration import centre as CE, crosswalk as XW, execute as X, mandate as M
    m, CC, A = move, move.CC, move.A
    mid = M.make(_doc(), by=m.rep)["mandate_id"]
    base = f"/api/v1/migrations/{mid}"
    c1, c2 = "ws-" + "a" * 20, "ws-" + "b" * 20
    cands = [{"ws_id": w, "keys": {"exact_external_id": "E-9"}} for w in (c1, c2)]
    exc = [XW.resolve(mid, "files", "person", s, {"exact_external_id": "E-9"}, cands)["exception"]["exception_id"]
           for s in (SOURCE_ID, "MADE-UP-SOURCE-PERSON-2")]

    def filed(by="filer", args=None):
        r = m.post(by, "/api/v1/ops/approvals", {"action_id": KIND, "targets": [mid], "args": args or XW.merge_args(exc[0], c1),
                                                 "environment": A.machine_environment()[0], "expires_at": _soon()})
        return {"cca_id": r["cca_id"], "payload_sha256": r["payload_sha256"]}

    def join(cid, status=403, x=0, ws=c1):
        return m.post("rep", f"{base}/crosswalk/decide", {"exception_id": exc[x], "ws_id": ws, "approval_id": cid}, status)
    say = lambda k, r, status=200, word="approved": m.post(k, f"{base}/approvals/{r['cca_id']}/decide", {       # noqa: E731
        "decision": word, "payload_sha256": r["payload_sha256"]}, status)
    listed = lambda: {a["id"]: a for a in m.c.get(f"{base}/approvals", headers=m.H["rep"]).json()["approvals"]}  # noqa: E731

    r = filed()
    join(r["cca_id"])                                                                          # R1
    m.ratify("board", r["cca_id"], 409)                                                        # R2
    #  R7
    row = listed()[r["cca_id"]]
    assert row["yours"] is True and row["what"]["open"] is True, row
    assert row["what"]["source_id"] == {"untrusted": json.dumps(SOURCE_ID)} and row["what"]["ws_id"] == c1, row
    seen = m.c.get(f"{base}/centre", headers=m.H["rep"]).json()
    assert CE.vocabulary_problems({k: v for k, v in seen.items() if k != "api"}) == [], CE.vocabulary_problems(seen)
    for k in ("a", "board", "filer"):
        for path in ("approvals", "centre"):
            got = m.c.get(f"{base}/{path}", headers=m.H[k])
            assert got.status_code == 404 and SOURCE_ID not in got.text, ("R7", k, path)
    assert SOURCE_ID not in json.dumps(CC._load_change(r["cca_id"])), "R7: the request carries the record itself"
    with pytest.raises(XW.Refused) as e:
        XW.to_put_right(mid, XW.merge_args(exc[0], c1), {"username": m.full["a"], "user_id": f"{m.full['a']}-id", "role": "user"})
    assert e.value.status == 404
    gone = filed(args=XW.merge_args(exc[0], "ws-" + "f" * 20))                                  # names no candidate
    assert listed()[gone["cca_id"]]["what"]["open"] is False
    #  R5 and R4: the representative's yes; then the filer, with one administrator counted or many
    assert say("rep", r)["decision"]["waits_for_the_board"] is True
    join(r["cca_id"])
    for n in (1, 2):
        with m.mp.context() as mp:
            mp.setattr(CC, "admins_counted", lambda n=n: n)
            assert "filed it" in m.ratify("filer", r["cca_id"], 403)["detail"] or n == 2, "R5"
    join(r["cca_id"])
    m.ratify("rep", r["cca_id"], 403)
    #  R3: a third administrator overrides, another ratifies: neither is the representative
    _role(m, "a", "admin")
    r3 = filed()
    #  CHANGED ON PURPOSE (the join with G164 review 2): refused at Change Control's door now, and at the act still
    assert "sensitive record put right" in m.post("a", f"/api/v1/cca/{r3['cca_id']}/review", {
        "override_decision": "approved", "reviewer_notes": "made-up", "board_ratification_requested": True}, 403)["detail"]
    with m.mp.context() as mp:
        mp.setattr(CC, "refuse_for_the_customer", lambda c, u: None)
        m.override("a", r3["cca_id"])
    m.ratify("board", r3["cca_id"])
    assert "representative" in join(r3["cca_id"])["detail"], "R3: an administrator stood for the customer"
    _role(m, "a", "user")
    #  R6: a representative who is an administrator too, and files it
    _role(m, "rep", "admin")
    #  CHANGED ON PURPOSE (review 1): a filing nobody could ever agree to is refused at the door; past it, still refused
    assert m.post("rep", "/api/v1/ops/approvals", {"action_id": KIND, "targets": [mid], "args": XW.merge_args(exc[0], c1), "environment":
                  A.machine_environment()[0], "expires_at": _soon()}, 409)["detail"]["refused"] == "nobody_to_confirm", "R6"
    with m.mp.context() as mp:
        mp.setattr(X, "cannot_be_agreed", lambda *a: None)
        own = filed(by="rep")
    assert listed()[own["cca_id"]]["yours"] is False, "R6: the page offers the filer a yes"
    assert "filed it" in say("rep", own, 403)["detail"] and CC._load_change(own["cca_id"])["status"] == "submitted", "R6"
    with m.mp.context() as mp:
        mp.setattr(CC, "refuse_filer", lambda *a, **k: None)
        say("rep", own)
        m.ratify("board", own["cca_id"])
    assert "the person who filed it" in join(own["cca_id"])["detail"], "R6: the act took a filer's yes"
    _role(m, "rep", "user")
    #  R8
    args = {"step_id": "s-1", "digest": "0" * 64, "version": 1}
    with m.mp.context() as mp:
        mp.setattr(X, "state", lambda _m: {"steps": {"s-1": {"step_id": "s-1", "autonomy": "A2", "state": "planned", "kind": KIND}}})
        mp.setattr(X, "execution_args", lambda _m, _s: args)
        assert X.FILED_APART_SAID in m.post("rep", f"{base}/approvals", {"step_id": "s-1"}, 409)["detail"], "R8"
        assert XW.to_put_right(mid, args, m.rep) == {"step": "s-1"}
    #  both agreed, another person filed it: joined, once (R9)
    m.ratify("board", r["cca_id"])
    join(r["cca_id"], ws=c2)
    join(r["cca_id"], x=1)
    assert XW.current(mid, "files", "person", SOURCE_ID) is None, "a refusal joined the record"
    e = join(r["cca_id"], 200)["entry"]
    assert e["ws_id"] == c1 and e["evidence_state"] == "human-confirmed"
    before = XW.entries(mid, m.rep)
    assert "was decided" in join(r["cca_id"], 422)["detail"] and XW.entries(mid, m.rep) == before, "R9"
    #  R10: the act itself asks _standing for both (a re-seal has no route)
    doc = {"reseal": mid, "chain_head": "0" * 64, "entries": ["xe-1"]}
    rec = M.current(mid)
    one = {"user_id": m.rep["user_id"]}
    assert X._standing(rec, one, one, KIND) == X.BOTH_SAID and X._standing(rec, one, None, KIND) == X.BOTH_SAID
    with m.mp.context() as mp:
        mp.setattr(A, "authorise", lambda _ex: {"approver": one, "ratifier": one})
        with pytest.raises(XW.Refused, match="both must agree"):
            XW._approved_reseal(mid, doc, "cca-0000000000")
        with pytest.raises(XW.Refused, match="both must agree"):
            XW._approved_merge(mid, exc[1], c1, "cca-0000000000")


def test_g180_fu9181_each_act_of_the_register_goes_once_and_only_by_the_approval_both_gave_for_exactly_it(move):
    """The four acts the page sends, over HTTP. A1 registered or planned twice stands once; A2 one state on, a second press
    of the same one refused, never two states; A3 a cutover and a return need an id, a request nobody decided and one only
    the representative agreed to are refused; A4 another function's, another business's and a stale approval refused; A5 a
    used one refused; A6 two presses at the same moment: one transfer, one return; A7 another person and an administrator
    without a grant meet the unknown id; A8 the page is given the register's object types, their names fenced."""
    from agentic_core.migration import centre as CE, mandate as M
    m, AU = move, move.AU
    mids = [M.make(_doc(), by=m.rep)["mandate_id"] for _ in range(2)]
    url = lambda i, act: f"/api/v1/migrations/{mids[i]}/authority/{act}"                                        # noqa: E731
    adv = lambda fn, to, cid=None, status=200, i=0: m.post("rep", url(i, "advance"), {                           # noqa: E731
        "function": fn, "to": to, **({"approval_id": cid} if cid else {})}, status)
    back = lambda fn, cid, status=200: m.post("rep", url(0, "revert"), {"function": fn, "approval_id": cid}, status)   # noqa: E731
    at = lambda fn, i=0: AU._read(mids[i])["functions"][fn]                                                      # noqa: E731

    def agreed(fn, direction, i=0, halves=2):
        r = m.post("rep", f"/api/v1/migrations/{mids[i]}/approvals", {"function": fn, "direction": direction})["request"]
        if halves:
            m.post("rep", f"/api/v1/migrations/{mids[i]}/approvals/{r['cca_id']}/decide", {
                "decision": "approved", "payload_sha256": r["payload_sha256"]})
        if halves == 2:
            m.ratify("board", r["cca_id"])
        return r["cca_id"]
    for i in (0, 1):
        assert "empty" in m.c.get(f"/api/v1/migrations/{mids[i]}/centre", headers=m.H["rep"]).json()["authority"]
        m.post("rep", url(i, "register"), {"object_type": "invoice", "system_of_record": "source"})
        m.post("rep", url(i, "register"), {"object_type": "invoice", "system_of_record": "source"}, 409)        # A1
        m.post("rep", url(i, "register"), {"object_type": "ledger", "system_of_record": "workstation"}, 403)
        for fn in ("one", "two"):
            m.post("rep", url(i, "plan"), {"function": fn, "object_types": ["invoice"]})
            m.post("rep", url(i, "plan"), {"function": fn, "object_types": ["invoice"]}, 409)
            adv(fn, "staged", i=i)
            adv(fn, "staged", status=422, i=i)                                                                    # A2
            assert at(fn, i)["state"] == "staged" and len(at(fn, i)["history"]) == 2
            adv(fn, "verified", i=i)
            adv(fn, "parallel", i=i)
    #  A7, A8
    for k in ("a", "board"):
        m.post(k, url(0, "advance"), {"function": "one", "to": "authorised"}, 404)
        m.post(k, url(0, "revert"), {"function": "one", "approval_id": "cca-0000000000"}, 404)
    seen = m.c.get(f"/api/v1/migrations/{mids[0]}/centre", headers=m.H["rep"]).json()["authority"]
    assert seen["objects"] == [{"object_type": {"untrusted": '"invoice"'}, "fence": 1, "system_of_record": "source"}]
    assert CE.vocabulary_problems(seen) == [] and "empty" not in seen
    #  A3
    adv("one", "authorised", status=403)
    adv("one", "authorised", agreed("one", "forward", halves=0), 403)
    adv("one", "authorised", agreed("one", "forward", halves=1), 403)
    ones, twos, theirs = agreed("one", "forward"), agreed("two", "forward"), agreed("one", "forward", i=1)
    #  A4: another function's, another business's
    adv("one", "authorised", twos, 403)
    adv("one", "authorised", theirs, 403)
    assert at("one")["state"] == "parallel" and AU._read(mids[0])["approvals_used"] == []
    adv("two", "authorised", twos)
    adv("two", "authorised", twos, 422)

    #  A6: the same press lands twice at one moment (the second while the first takes its snapshot)
    def twice(inner):
        done = []

        def snap(*_a):
            if not done:
                done.append(1)
                inner()
            return {"snapshot": "made-up", "verified_at": "", "state": "verified"}
        return snap
    with m.mp.context() as mp:
        mp.setattr(AU, "_snapshot_before", twice(lambda: AU.advance(mids[0], "two", "transferred", by=m.rep)))
        assert "moved while this act was made" in adv("two", "transferred", status=409)["detail"]
    assert len(AU._read(mids[0])["cutovers"]) == 1 and AU.holder(mids[0], "invoice")["fence"] == 2, "A6: moved twice"
    #  A4: the first function's approval was given before authority over its object type changed
    assert "does not hold" in adv("one", "authorised", ones, 403)["detail"], "A4: a stale approval held"
    #  A3, the return
    back("two", agreed("two", "revert", halves=0), 403)
    back("two", agreed("two", "revert", halves=1), 403)
    back("two", twos, 403)                                          # the forward approval returns nothing
    ret = agreed("two", "revert")
    with m.mp.context() as mp:
        mp.setattr(AU, "_snapshot_before", twice(lambda: AU.revert(mids[0], "two", ret, by=m.rep)))
        back("two", ret, 403)
    doc = AU._read(mids[0])
    assert [c["direction"] for c in doc["cutovers"]] == ["forward", "revert"] and doc["objects"]["invoice"]["fence"] == 3
    assert at("two")["state"] == "parallel", "A6: returned twice, or not at all"
    #  A5: both used ones, forward again and back again
    assert "used" in adv("two", "authorised", twos, 403)["detail"]
    again = agreed("two", "forward")
    adv("two", "authorised", again)
    adv("two", "transferred")
    assert "used" in back("two", ret, 403)["detail"]
    assert at("one", 1)["state"] == "parallel" and AU._read(mids[1])["cutovers"] == [], "another business's register moved"


def test_g180_fu9181_the_pages_rendered_tests(tmp_path):
    """The register's part of the page and the yes with what it would do, in both themes, at both widths, by the keyboard."""
    from test_mvp_spine import _m02_vitest
    page = _read("apps/workstation-superapp/src/pages/centre/AuthorityRegister.tsx")
    for act in ("'register'", "'plan'", "'advance'", "'revert'"):
        assert page.count(f"act({act}") == 1, act
    assert "<AuthorityRegister " in _read("apps/workstation-superapp/src/pages/centre/Centre.tsx")
    for rel, need in (("pages/centre/AuthorityRegister.test.tsx", ("[375, 320]", "'light', 'dark'")),
                      ("pages/centre/Centre.test.tsx", ("G180 (FU-3497)",))):
        src = _read("apps/workstation-superapp/src/" + rel)
        assert all(n in src for n in need), rel
        cases = _m02_vitest(ROOT, rel, "", tmp_path)
        if cases is not None:
            assert cases and set(cases.values()) == {"passed"}, (rel, cases)


def test_g180_layout_the_register_by_the_keyboard_in_a_browser_at_375_and_320_in_both_themes(tmp_path):
    """scripts/centre_register_check.mjs: every control reached by Tab with its focus seen, a double press sent once, and
    nothing wider than the page. It examines the built SPA, serves nothing and reaches nothing."""
    js = _read("scripts/centre_register_check.mjs")
    for held in ("['light', 'dark']", "[375, 320]", "if (u.origin !== BASE) return route.abort();", "checkBrowserLaunch(",
                 "is drawn outside the page", "shows no focus", "examined nothing"):
        assert held in js, held
    assert ".click(" not in js and "createServer" not in js, "the check uses a pointer, or listens"
    node = shutil.which("node")
    if node is None:
        pytest.skip("no node")
    ran = subprocess.run([node, "scripts/centre_register_check.mjs", str(tmp_path / "no-dist")], cwd=ROOT,
                         capture_output=True, text=True, timeout=60)
    if (ROOT / "node_modules/playwright").is_dir():
        assert ran.returncode == 1 and "examined nothing" in ran.stderr, ran.stderr[-300:]
    from test_g79_design4 import _browser_ready
    why = _browser_ready()
    if why:
        pytest.skip(f"not run here: {why}")
    ran = subprocess.run([node, "scripts/centre_register_check.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert ran.returncode == 0 and ran.stdout.count("9 acts sent by the keyboard") == 4, (ran.stdout[-800:], ran.stderr[-1500:])


def test_g180_records_the_coordinators_decision_is_recorded_as_theirs_and_never_as_the_owners_words():
    """What is built rests on the coordinator's decision, dated, under the Owner's standing ruling, told to the Owner the same
    day; no record calls it the Owner's ruling or words. FU-3451 is closed, and P15.14 waited only for the Owner's laptop (its runs came, and G187 marked it).
    CHANGED ON PURPOSE (2026-12-27): the Owner answered FU-3497 that day, "Yes, both must agree": the row is closed with those words
    and their date, the item says them, neither list asks it still, and the decision before it stays told as the coordinator's."""
    from agentic_core import plan_followups as fu
    fable, resume = _read("docs/FABLE_DELIVERY_PROMPT.md"), _read("docs/RESUME_ON_MY_MACHINE.md")
    rows = {r["id"]: r for r in json.loads(_read("docs/FOLLOWUPS.json"))["items"]}
    text = {k: " ".join(v.split()) for k, v in fu._item_blocks(fu.delivery_plan_body(fable)).items()}
    asked, page = rows["FU-3497"], rows["FU-3498"]
    assert page["status"] == rows["FU-3451"]["status"] == "done"
    assert (asked["status"], asked["slot"], asked["owner_gated"], asked["closed_by"]) == ("done", "OWNER", True, "W3534")
    for where, said in (("the row", asked["close_note"]), ("P16.10", text["P16.10"])):
        assert '"Yes, both must agree"' in said and "OWNER RULING 2026-12-27" in said, where
    plan = " ".join(_read("docs/WORKSTATION_IDBO_LIVING_PLAN.md").split())
    code = " ".join(_read("agentic_core/migration/execute.py").replace("\n#", "\n").split())
    for where, said in (("the row", asked["note"]), ("P16.10", text["P16.10"]), ("the changelog", plan[plan.index("2026-12-26 (G180"):]), ("the code", code)):
        low = said.lower()
        i = low.index("the coordinator's decision") if "the coordinator's decision" in low else low.index("coordinator's decision")
        part = low[i:i + 420]
        assert "26 december 2026" in part or "2026-12-26" in part, where
        for need in ("standing ruling to go with the recommendation", "told to the owner the same day", "not the owner's words"):
            assert need in part, (where, need)
    for where in (fable, resume):
        said = " ".join(where.split())
        assert "FU-3497 (G164, G180" not in said and "Is it your ruling too?" not in said
    assert [r["id"] for r in rows.values() if r["slot"] == "P15.14" and r["status"] == "open"] == []     # G187 closed both
    #  the run, as the joined item records it (G173's sitting and W3504's record; reworded at the join with G164's head)
    assert "FU-3451 closed. Run 51941245579" in text["P15.14"] and "open on FU-2954 alone" in text["P15.14"] and "NOT marked done" in text["P15.14"]
    assert "51941245579" in rows["FU-3451"]["close_note"] and (ROOT / "docs/agent_runs_2026-12-26_w3504.json").is_file()
