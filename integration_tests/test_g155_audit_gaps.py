"""G155 (three findings of 26 Dec 2026, before the final audit). One guard or more for each part:
  test_fu3444_  the one list of what waits on a person reads the nineteen kinds it named as not read: a safeguarding
                concern first, to the safeguarding lead only, with nothing of its words; each other kind to whoever its
                own module lets act on it; a store that cannot be read says so;
  test_fu3443_  no prompt, template or tool description of the platform asks a model for a figure it cannot know;
                and a figure in a model's answer that nobody gave it is withheld or marked, at every door;
  test_fu3436_  past a stated limit a caller is told the platform is busy (503, when to try again); getting help, signing
                out, the stops, the health checks and the files of the pages are always answered.

Every record is made up, every store under tmp, each switch only monkeypatched. Nothing connects outward."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g17_org import _done, _got  # noqa: E402
from test_g28_org2 import _world  # noqa: E402
from test_mvp_spine import client  # noqa: E402,F401

WORDS = "g155 made-up words a child wrote"
CHILD = {"username": "g155-made-up-child", "child": {"display_name": "G155 Madeup Name"}}
THEN = "2026-12-20T08:00:00Z"


# ── FU-3444: a safeguarding concern ─────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def people(client, monkeypatch, tmp_path):  # noqa: F811
    """Six made-up accounts, signed in: the lead (an administrator whose name is the configured owner's), another
    administrator, two people, a reviewer's account and an AI tester's stand-in."""
    from agentic_core.auth import child_accounts as ca, core
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setattr(ca, "queue_path", lambda: tmp_path / "queue.jsonl")
    users = core._load_users()
    before = json.dumps(users)
    #  a child's account left by another test closes child mode, and an administrator is told so: none stands here
    users = {k: a for k, a in users.items() if not core.is_child_account(a)}
    roles = {"lead": "admin", "adm": "admin", "one": "user", "two": "user", "rev": "reviewer", "ai": "admin"}
    for k, role in roles.items():
        users[f"g155-{k}"] = {"user_id": f"g155-{k}-id-0001", "username": f"g155-{k}", "role": role, "api_keys": [],
                              "hashed_password": core._pwd_ctx.hash("pw12345678"), "created_at": "2026-11-15T00:00:00Z",
                              **({"is_ai": True} if k == "ai" else {}),
                              **({"account_kind": "reviewer"} if k == "rev" else {})}
    core._save_users(users)
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "g155-lead")
    H = {}
    for k in roles:
        r = client.post("/api/v1/auth/token", data={"username": f"g155-{k}", "password": "pw12345678"})
        if r.status_code == 200:
            H[k] = {"Authorization": "Bearer " + r.json()["access_token"]}
    yield {"H": H, "users": users, "client": client, "tmp": tmp_path}
    core._save_users(json.loads(before))


def _list(P, who):
    return _got(P["client"].get("/api/v1/waiting", headers=P["H"][who]))


def test_fu3444_a_safeguarding_concern_comes_first_to_the_lead_only_and_says_nothing_of_its_words(people):
    from agentic_core.api import _waiting_people as WP, waiting as W
    from agentic_core.auth import child_accounts as ca, owner_ids
    ca.tell(CHILD, WORDS, "/children/made-up-page")
    ca.tell(CHILD, WORDS + " again", "/children/made-up-page")
    got = _list(people, "lead")
    first, second = got["items"][:2]
    assert {first["kind"], second["kind"]} == {"safeguarding"} and first["urgent"] is second["urgent"] is True
    assert first["said"].startswith("waiting ") and "Safeguarding page" in first["where"] and first["page"] == "/safeguarding"
    assert first["waiting_id"] != second["waiting_id"] and "safeguarding_said" not in got
    for said in (WORDS, CHILD["username"], CHILD["child"]["display_name"], "made-up-page"):
        assert said not in json.dumps(got), ("the list says more than that one waits", said)
    #  nobody else is shown it, or told that one waits: another administrator, a person, a reviewer, an AI
    assert {"lead", "adm", "one", "two"} <= set(people["H"])
    for who in ("adm", "one", "two", "rev", "ai"):
        if who in people["H"]:
            r = people["client"].get("/api/v1/waiting", headers=people["H"][who])
            assert r.status_code != 200 or "safeguarding" not in json.dumps([
                [i for i in r.json()["items"] if i["source"] not in ("followup", "defect")],     # a defect names its tool: care_safeguarding
                r.json()["unread"]]), who
    U = people["users"]
    lead = U["g155-lead"]
    assert WP._safeguarding(lead)[0]
    for other in (U["g155-adm"], U["g155-one"], U["g155-rev"], U["g155-ai"], None, {**lead, "role": "user"},
                  {**lead, "is_ai": True}, {**lead, "account_kind": "mcp_client"}):
        assert WP._safeguarding(other) == ([], []), other
    #  a machine carrying the lead's own issued key is not the lead
    tok = owner_ids._request_var().set({"via_key": True, "method": "GET", "logged": set()})
    try:
        assert WP._safeguarding(lead) == ([], []) and WP.safeguarding_said(lead) is None
    finally:
        owner_ids._request_var().reset(tok)
    #  the order is the kind's, never the date's
    assert W._RANK["safeguarding"] < min(v for k, v in W._RANK.items() if k != "safeguarding")


def test_fu3444_a_safeguarding_queue_not_read_or_a_lead_not_known_is_said_never_taken_for_none_waiting(
        people, monkeypatch):
    from agentic_core.api import _waiting_people as WP
    from agentic_core.auth import child_accounts as ca
    ca.queue_path().mkdir()                     # a file that cannot be read at all; one bad line is test_fu3478_'s
    got = _list(people, "lead")
    assert got["unread"][0] == {"store": "safeguarding", "said": WP.QUEUE_UNREAD, "urgent": True}
    assert "could not be read" in WP.QUEUE_UNREAD and got.get("said") != "Nothing that this list reads is waiting on you."
    assert "safeguarding" not in json.dumps(_list(people, "adm")["unread"])
    #  no account is the Owner's own: an administrator is told nobody can read one, and that one waits when one does
    #  (CHANGED ON PURPOSE, security review of G162, FU-3479); a person who is not one is told nothing
    ca.queue_path().rmdir()
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "")
    none = _list(people, "adm")["safeguarding_said"]
    ca.tell(CHILD, WORDS, "/children/made-up-page")
    assert none == WP.LEAD_NOT_KNOWN and _list(people, "adm")["safeguarding_said"] == f"{ca.waits_said()} {none}"
    assert "safeguarding_said" not in _list(people, "one")
    assert not [i for i in _list(people, "adm")["items"] if i.get("kind") == "safeguarding"]


# ── FU-3444: the organisation ───────────────────────────────────────────────────────────────────────────────────
def test_fu3444_what_an_organisation_has_waiting_is_listed_to_the_member_who_acts_and_to_no_other(
        client, monkeypatch, tmp_path):  # noqa: F811
    from agentic_core.org import assignments, comms
    W = _world(client, monkeypatch, tmp_path, "g155o")
    N, H, ea, org = W["N"], W["H"], W["ea"], W["org"]
    monkeypatch.setattr(comms, "_org_root", lambda: org)
    ids = {k: N[f"{k}_id"] for k in ("ann", "bo", "q")}

    def put(name, doc):
        (org / ea).mkdir(parents=True, exist_ok=True)
        (org / ea / name).write_text(json.dumps(doc), encoding="utf-8")

    def rows(who):
        r = _got(client.get("/api/v1/waiting", headers=H[who]))
        assert not [u for u in r["unread"] if " of " in str(u.get("store"))], r["unread"]
        return sorted((i["source"], i["waiting_id"]) for i in r["items"] if i["source"] in (
            "assignment", "challenge", "mentoring", "meeting", "message", "ai_draft"))
    try:
        ch = _got(client.post(f"/api/v1/org/{ea}/channels", headers=H["ann"],
                              json={"kind": "announcements", "title": "made-up notices"}))
        msgs = f"/api/v1/org/{ea}/channels/{ch['channel_id']}/messages"
        m = _got(client.post(msgs, headers=H["ann"], json={
            "body": "made-up words", "idempotency_key": "g155-1", "needs_ack": True}))
        m = m.get("message") or m
        base = {"objective": "a made-up objective", "created_by": ids["ann"], "created_at": THEN, "holder": "person",
                "responsible_seat": "dir_finance", "review_seat": "cascade_cto"}
        put("assignments.json", {"assignments": [
            {**base, "assignment_id": "as-000000000001", "state": "open"},
            {**base, "assignment_id": "as-000000000002", "state": "delivered", "output": {"by": ids["bo"], "at": THEN}},
            {**base, "assignment_id": "as-000000000003", "state": "delivered", "output": {"by": ids["q"], "at": THEN}},
            {**base, "assignment_id": "as-000000000004", "state": "accepted"}]})
        put("challenges.json", {"challenges": [
            {"challenge_id": "cg-000000000001", "title": "t", "state": "open", "judges": [ids["q"], ids["bo"]],
             "created_at": THEN, "judgements": [{"by": ids["bo"], "words": "w"}]}]})
        put("mentoring.json", {"offers": [], "pairs": [
            {"pair_id": "mp-000000000001", "state": "asked", "mentor": ids["bo"], "mentee": ids["q"], "mentee_at": THEN},
            {"pair_id": "mp-000000000002", "state": "active", "mentor": ids["bo"], "mentee": ids["q"]}]})
        meet = {"title": "t", "kind": "ordinary", "organiser": ids["q"], "invitees": [ids["bo"]], "state": "scheduled",
                "drafts": [{"draft_id": "dr-1", "made_at": THEN}]}
        put("meetings.json", {"meetings": [{**meet, "meeting_id": "mt-000000000001"},
                                           {**meet, "meeting_id": "mt-000000000002", "minutes": {"text": "x"}}]})
        put("ai_roles.json", {"roles": [], "drafts": [
            {"draft_id": "ad-000000000001", "asked_by": ids["bo"], "channel_id": ch["channel_id"], "made_at": THEN},
            {"draft_id": "ad-000000000002", "asked_by": ids["bo"], "channel_id": ch["channel_id"], "sent_at": THEN}]})
        ack = ("message", m["message_id"])
        assert rows("bo") == sorted([("assignment", "as-000000000001"), ("mentoring", "mp-000000000001"),
                                     ("ai_draft", "ad-000000000001"), ack])
        assert rows("q") == sorted([("assignment", "as-000000000002"), ("challenge", "cg-000000000001"),
                                    ("meeting", "mt-000000000001"), ack])
        #  the owner made it all and acts on none of it; another entity's owner is shown nothing
        assert rows("ann") == [] and rows("r") == []
        #  the check the list offers is the check the act lets through: one rule (assignments.check_refusal)
        a3 = next(a for a in assignments.read_all(ea) if a["assignment_id"].endswith("3"))
        assert assignments.check_refusal(a3, ids["q"], comms.Here(ea)).status == 403
        #  acknowledged, it no longer waits; a store broken is said, and the others stand
        comms.acknowledge(ea, comms.find_channel(ea, ch["channel_id"], ids["bo"], comms.Here(ea)), m["message_id"],
                          ids["bo"], comms.Here(ea))
        assert ack not in rows("bo") and ack in rows("q")
        (org / ea / "challenges.json").write_text("{", encoding="utf-8")
        got = _got(client.get("/api/v1/waiting", headers=H["q"]))
        assert [u for u in got["unread"] if "challenges" in u["store"] and "could not be read" in u["said"]], got["unread"]
        assert [i for i in got["items"] if i["source"] == "meeting"]
        assert not [u for u in _got(client.get("/api/v1/waiting", headers=H["r"]))["unread"] if "challenges" in u["store"]]
    finally:
        _done(W)


# ── FU-3444: the other kinds, each by its own module's rule ─────────────────────────────────────────────────────
def _ids(got):
    items, unread = got
    assert unread == [], unread
    return [i["waiting_id"] for i in items]


def test_fu3444_each_other_kind_is_shown_to_whoever_may_act_on_it_and_a_store_not_read_says_so(
        people, monkeypatch, tmp_path):
    from agentic_core import holds, notifications as nt
    from agentic_core.api import _waiting_people as WP, commissions as CM, sole_trader as ST, waiting as W
    from agentic_core.auth import access_grants as AG, record_returns as RR
    from agentic_core.care import hold
    from agentic_core.economy import invoices
    from agentic_core.ops import alerts, incidents
    from agentic_core.religious_domain import moderation as MO, translations as TR
    from agentic_core.religious_domain.authored_lessons import explanations as EX, store as LS
    U = people["users"]
    lead, adm, one, two = (U[f"g155-{k}"] for k in ("lead", "adm", "one", "two"))
    ai = {**one, "is_ai": True}
    monkeypatch.setattr(holds, "is_open", lambda h, u: True)

    #  a clinical score, to its named reviewer
    row = {"hold_id": "hold-1", "state": hold.HELD, "reviewer": one["username"], hold.REVIEWER_ID: one["user_id"],
           "owner": two["username"], "account_id": two["user_id"], "made_at": THEN}
    monkeypatch.setattr(hold, "_read_holds", lambda: [row, {**row, "hold_id": "hold-2", "state": hold.RELEASED}])
    monkeypatch.setattr(hold, "roster", lambda: {     # two reviewers: only the one it is held for is shown it
        u["username"]: {"account_id": u["user_id"], "added_at": THEN} for u in (one, adm)})
    monkeypatch.setattr(hold, "not_a_clinical_reviewer", lambda a: None)
    assert _ids(WP._care_holds(one)) == ["hold-1"]
    assert [_ids(WP._care_holds(u)) for u in (two, adm, lead, ai)] == [[], [], [], []]

    #  a request to reach a business's records, to its owner
    g = {"id": "gr-1", "basis": "customer_consent", "entity": "vsb-1", "account_id": adm["user_id"], "requested_at": THEN}
    monkeypatch.setattr(AG, "grants_of", lambda entity=None: [g, {**g, "id": "gr-2", "consented_at": THEN}])
    monkeypatch.setattr(AG, "_customer_entity", lambda v: {"name": "Made-up Ltd"})
    monkeypatch.setattr(AG, "_owns", lambda u, e: u.get("user_id") == one["user_id"])
    assert _ids(WP._access_requests(one)) == ["gr-1"]
    assert [_ids(WP._access_requests(u)) for u in (two, adm, ai)] == [[], [], []]

    #  a record offered back, to the account it was offered to
    monkeypatch.setattr(RR, "_read_offers", lambda: [
        {"id": "rr-1", "account_id": one["user_id"], "state": RR.OFFERED, "store": "s", "offered_at": THEN}])
    monkeypatch.setattr(RR, "_shown", lambda o, name=None: {**o, "what": "a made-up record"})
    assert _ids(WP._record_returns(one)) == ["rr-1"] and _ids(WP._record_returns(two)) == []

    #  a report, to its own moderator; a report with none, to an administrator as a count
    mods = [{"account": u["username"], "account_id": u["user_id"]} for u in (one, two)]
    case = {"status": "open", "opened_on": "2026-12-20", "assigned_to": one["username"]}
    doc = {"moderators": mods, "decisions": [], "appeals": [], "takedowns": [], "cases": [
        {**case, "id": "mc-1", "assigned_to_id": one["user_id"]},
        {**case, "id": "mc-2", "assigned_to_id": None, "assigned_to": None}]}
    monkeypatch.setattr(MO, "_read", lambda: doc)
    monkeypatch.setattr(MO, "_case_shown", lambda c, to: {"id": c["id"], "opened_on": c["opened_on"]})
    monkeypatch.setattr(MO, "opens", lambda u: isinstance(u, dict))
    assert _ids(WP._moderation(one)) == ["mc-1"] and _ids(WP._moderation(two)) == []
    assert WP._moderation(adm)[0][0]["said"] == "1 report waits with no moderator to read it"

    #  an interface translation, to the language's reviewer, never its maker
    monkeypatch.setattr(TR, "opens", lambda u: isinstance(u, dict))
    monkeypatch.setattr(TR, "_read", lambda: {"translators": [], "reviewers": [
        {"account": u["username"], "account_id": u["user_id"], "locale": "fr"} for u in (one, two)], "proposals": [
        {"id": "tp-1", "locale": "fr", "status": "proposed", "by_id": two["user_id"], "on": "2026-12-20"},
        {"id": "tp-2", "locale": "ur", "status": "proposed", "by_id": two["user_id"], "on": "2026-12-20"}]})
    assert _ids(WP._translations(one)) == ["tp-1"]
    assert _ids(WP._translations(two)) == [] == _ids(WP._translations(adm))

    #  a verse to explain, to a named author: how many asked, never who; a file not read is said
    asks = tmp_path / "asks"
    asks.mkdir()
    (asks / "a.json").write_text(json.dumps({"owner_id": "g155-made-up-learner", "requests": [
        {"id": "R-1", "passage": "2:255", "asked_at": THEN}, {"id": "R-2", "passage": "1:1", "asked_at": THEN}]}))
    monkeypatch.setattr(EX, "_dir", lambda: asks)
    monkeypatch.setattr(EX, "answers", lambda v: ["x"] if v == "1:1" else [])
    monkeypatch.setattr(LS, "authors", lambda: {one["username"]: {"account_id": one["user_id"]}})
    got = WP._explanations(one)
    assert _ids(got) == ["2:255"] and got[0][0]["ref"] == "1 learner asked" and "made-up-learner" not in json.dumps(got)
    assert _ids(WP._explanations(two)) == [] == _ids(WP._explanations(adm))
    (asks / "b.json").write_text("{")
    assert "could not be read" in WP._explanations(one)[1][0]["said"] and WP._explanations(two)[1] == []

    #  a notice that asks for an acknowledgement, in the person's own file
    ack = next(k for k, r in nt.KINDS.items() if r["asks_ack"])
    quiet = next(k for k, r in nt.KINDS.items() if not r["asks_ack"])
    monkeypatch.setattr(nt, "_read", lambda a: {"prefs": {}, "notices": [
        {"notice_id": f"nt-{a[5:8]}", "kind": ack, "state": "delivered", "generated_at": THEN},
        {"notice_id": "nt-done", "kind": ack, "state": "acknowledged"},
        {"notice_id": "nt-quiet", "kind": quiet, "state": "delivered"}]})
    assert _ids(WP._notices(one)) == ["nt-one"] and _ids(WP._notices(two)) == ["nt-two"]

    #  the sole trader's ledger, to the one its pack answers, and only where it is served
    monkeypatch.setattr(ST, "_read", lambda: {"entries": [], "lines": [{"line_id": "l1", "date": "2026-12-01"}]})
    monkeypatch.setattr(ST, "pack_on", lambda: True)
    assert WP._sole_trader(lead)[0][0]["said"] == "1 entry waits" and _ids(WP._sole_trader(one)) == []
    monkeypatch.setattr(ST, "pack_on", lambda: False)
    assert _ids(WP._sole_trader(lead)) == []

    #  a draft invoice, to the owner of the entity that drew it up, never the one billed
    inv = {"invoice_id": "inv-1", "state": "draft", "issuer_vsb": "v1", "payer_vsb": "v2", "raised_at": THEN}
    monkeypatch.setattr(invoices, "_read", lambda: {"invoices": {"inv-1": inv, "inv-2": {**inv, "state": "approved"}}})
    own = {"v1": one["user_id"], "v2": two["user_id"]}
    mine = lambda u, owner: u.get("user_id") == owner  # noqa: E731
    assert _ids(WP._invoices(one, own, {}, mine)) == ["inv-1"] and _ids(WP._invoices(two, own, {}, mine)) == []

    #  a commission: the platform's to an administrator, never the one who built it; an entity's to its founder
    com = {"id": "cm-1", "scope": "platform", "state": "delivered", "need": {"what": "made up"}, "history": [
        {"to": "delivered", "at": THEN, "principal_id": adm["user_id"]}]}
    monkeypatch.setattr(CM, "read_all", lambda: {"commissions": {
        "cm-1": com, "cm-2": {**com, "id": "cm-2", "state": "verified"}, "cm-3": {**com, "id": "cm-3", "scope": "vsb-1"}}})
    monkeypatch.setattr(CM, "founder_of", lambda scope, u: scope == "vsb-1" and u.get("user_id") == one["user_id"])
    assert _ids(WP._commissions(lead)) == ["cm-1"] and _ids(WP._commissions(adm)) == []
    assert _ids(WP._commissions(one)) == ["cm-3"] and _ids(WP._commissions(two)) == []

    #  alerts and incidents, to an administrator; an entity's incident is not listed
    al = {"id": "al-1", "title": "t", "generated_at": THEN}
    monkeypatch.setattr(alerts, "read_doc", lambda: {"alerts": [al, {**al, "id": "al-2", "acknowledged_at": THEN},
                                                                {**al, "id": "al-3", "synthetic_record": True}]})
    inc = {"id": "in-1", "service": "s", "state": "detected", "opened_at": THEN, "scope": "platform", "vsb_id": None}
    monkeypatch.setattr(incidents, "read_doc", lambda: {"incidents": [
        inc, {**inc, "id": "in-2", "state": "resolved"}, {**inc, "id": "in-3", "scope": "entity", "vsb_id": "vsb-1"}]})
    assert _ids(WP._operations(adm)) == ["al-1", "in-1"] and _ids(WP._operations(one)) == []

    #  every one of them says a store it cannot read, and none of them says nothing waits
    def broken(*a, **k):
        raise OSError("made up")
    for mod, name, read, who in ((hold, "_read_holds", WP._care_holds, one), (AG, "grants_of", WP._access_requests, one),
                                 (RR, "_read_offers", WP._record_returns, one), (MO, "_read", WP._moderation, one),
                                 (TR, "_read", WP._translations, one), (LS, "authors", WP._explanations, one),
                                 (nt, "_read", WP._notices, one), (CM, "read_all", WP._commissions, one),
                                 (alerts, "read_doc", WP._operations, adm), (incidents, "read_doc", WP._operations, adm)):
        monkeypatch.setattr(mod, name, broken)
        assert any("could not be read" in u["said"] for u in read(who)[1]), name
    monkeypatch.setattr(invoices, "_read", broken)
    assert "could not be read" in WP._invoices(one, own, {}, mine)[1][0]["said"]
    assert W.NOT_READ_YET == []


def test_fu3444_a_migrations_representative_is_shown_what_they_decide(people, monkeypatch):
    from agentic_core import holds
    from agentic_core.api import _waiting_people as WP
    from agentic_core.migration import centre as CC, crosswalk as XW, reconcile as RC, staging as ST
    one, two = people["users"]["g155-one"], people["users"]["g155-two"]
    monkeypatch.setattr(holds, "is_open", lambda h, u: True)
    monkeypatch.setattr(CC, "mine", lambda u: {"mandates": [{"mandate_id": "m-0001", "state": "in force"}]
                                               if u["user_id"] == one["user_id"] else []})
    up = {"zone": "quarantine", "verdict": "quarantine", "landed_at": THEN}
    monkeypatch.setattr(ST, "_read", lambda m: {"exceptions": [{}, {}], "items": {
        "u1": up, "u2": {**up, "verdict": "refused"}, "u3": {**up, "zone": "raw"}}})
    monkeypatch.setattr(XW, "exceptions", lambda m, u: [{"exception_id": "xw-1", "state": "open"},
                                                        {"exception_id": "xw-2", "state": "decided"}])
    monkeypatch.setattr(RC, "proposals", lambda m, u: [{"proposal_id": "p1"}, {"proposal_id": "p2", "final": True}])
    monkeypatch.setattr(CC, "pending", lambda m, u: [
        {"id": "cca-1", "tier": "medium", "yours": True}, {"id": "cca-2", "tier": "high", "yours": False},
        #  CHANGED ON PURPOSE (G164's join): a cutover or going live waits on the representative as well as the Board
        {"id": "cca-3", "tier": "high", "yours": True}])
    got = WP._migrations(one)
    assert [i["ref"] for i in got[0]] == ["u1", "records", "xw-1", "p1", "cca-1", "cca-3"] and got[1] == []
    assert WP._migrations(two) == ([], [])


def test_fu3444_every_kind_the_census_found_is_read_and_none_was_moved_to_where_nothing_waits():
    """G149's guard (test_fu3046_every_store_) holds that a store nobody has judged is red. Here: each kind found is read
    by a function the route calls, none was dropped into the stores where nothing waits, and none is left unread."""
    from agentic_core.api import _waiting_census as WC, waiting as W
    from agentic_core.interop import admit
    assert len(WC.READ_KINDS) == 21 and WC.NOT_READ == {}       # the nineteen, a notice told apart from an announcement, and G185's accessibility reports
    route = next(f for f in ast.parse(pathlib.Path(W.__file__).read_text(encoding="utf-8")).body
                 if isinstance(f, ast.AsyncFunctionDef) and f.name == "what_waits")
    called = {n.id for n in ast.walk(route) if isinstance(n, ast.Name)}
    nothing = {s for v in WC.NOTHING.values() for s in v}
    for kind, (reader, stores) in WC.READ_KINDS.items():
        assert reader in called and stores and not set(stores) & nothing, (kind, reader)
        assert set(stores) <= set(WC.READ), kind
    #  an outside agent's decisions are Change Control kinds: the record Change Control's own reader lists
    src = pathlib.Path(admit.__file__).read_text(encoding="utf-8")
    assert "a2a.input" in src and "agui.interrupt" in src


# ── FU-3443: no prompt asks for an invented figure ──────────────────────────────────────────────────────────────
#  a string that reads like one and is not an ask for a figure of money, each with why (file, words it holds)
NOT_FOR_A_FIGURE = {
    ("agentic_core/api/products.py", "90-day forecast"): "asks for words; the same prompt says to state no figure at all",
    ("agentic_core/api/products.py", "getting-started forecast"): "the same prompt",
    ("agentic_core/api/swarm.py", "unit economics, risk"): "a role's expertise; the prompt that carries it states the rule",
    ("agentic_core/ai/native/engine.py", "Unit economics:"): "the floor's outline, which says 'to be quantified'",
    ("agentic_core/ai/native/engine.py", "CAC to be measured"): "the floor's outline, which gives none",
    ("agentic_core/api/board.py", "unit economics"): "a director's mandate, sent to no model as an ask",
    ("agentic_core/vbs/registry.py", "unit economics arithmetic"): "says what the code adds up; sent to no model",
    ("products/business_incubator/sdk/business_incubator.py", "Projected PAS Increase"): "prints a figure the caller passed "
                                                                                          "in; asks no model",
    ("agentic_core/api/transformation_orchestration.py", "compute a projection from live state"): "arithmetic over live "
                                                                                                  "readings, by code",
}
_PROMPT = r"(?m)^#{1,3} |\bYou are\b|\bInclude:|\bDeliver:|\bCover:|Return ONLY|Output ONLY|" \
          r"^\s*(?:Generate|Draft|Write|Design|Build|Conduct|Produce|Assess|Project|Estimate|Give|State|Compare)\b"


def _strings(src):
    """Every string of a module but its docstrings, an f-string whole (its values as {})."""
    tree = ast.parse(src)
    docs, inside = set(), set()
    for n in ast.walk(tree):
        body = getattr(n, "body", None)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and body \
                and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            docs.add(id(body[0].value))
        if isinstance(n, ast.JoinedStr):
            inside |= {id(v) for v in ast.walk(n) if v is not n}
    for n in ast.walk(tree):
        if id(n) in docs or id(n) in inside:
            continue
        if isinstance(n, ast.JoinedStr):
            yield "".join(str(v.value) if isinstance(v, ast.Constant) else "{}" for v in n.values)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            yield n.value


def _invented(rel, src):
    """The asks for a figure in a module's prompts, templates and descriptions (a string of a sentence or more)."""
    from agentic_core.ai.figures_rule import asks_in
    out = []
    for s in _strings(src):
        described = " " in s.strip() and len(s) >= 30
        if not described:
            continue
        for line in asks_in(s):
            asked = re.search(_PROMPT, s) or re.search(r"economics|valuation|investor|market siz|numbers", line, re.I)
            if asked and not any(rel == f and w in line for f, w in NOT_FOR_A_FIGURE):
                out.append((rel, line[:160]))
    return out


#  where a sentence about a forecast is the platform speaking of its own pace, a record's label or a refusal, never a
#  prompt: these modules send no model anything of it
NO_PROMPTS = ("agentic_core/api/method.py", "agentic_core/plan_followups.py", "agentic_core/api/living_plan.py",
              "agentic_core/ai/forecast_rule.py", "agentic_core/ai/figures_rule.py", "agentic_core/ai/answer_figures.py",
              "agentic_core/ai/data_class.py",
              "agentic_core/retention.py", "agentic_core/lab/", "agentic_core/economy/", "agentic_core/org/bd",
              "agentic_core/simulation/", "agentic_core/science/model.py")


def test_fu3443_no_prompt_template_or_tool_description_asks_a_model_for_a_figure_it_cannot_know():
    """The census over every module of agentic_core, packages and products: red for a new prompt that asks for a forecast, a
    projection, a valuation, a market's size or a number for its own sake, and for an exception nothing uses."""
    found, used = [], set()
    for root in ("agentic_core", "packages", "products"):
        for p in sorted((ROOT / root).rglob("*.py")):
            rel = p.relative_to(ROOT).as_posix()
            if any(rel.startswith(x) for x in NO_PROMPTS) or "/node_modules/" in rel:
                continue
            src = p.read_text(encoding="utf-8")
            found += _invented(rel, src)
            used |= {(f, w) for f, w in NOT_FOR_A_FIGURE if f == rel and w in src.replace('"\n', "")}
    assert found == [], found
    assert set(NOT_FOR_A_FIGURE) - used == set(), "an exception names words its file no longer holds"
    #  the census finds each way the old prompts asked, wherever a new one is written
    for asked in ("Deliver:\n## Market Size (TAM / SAM / SOM with specific estimates)", "Include: revenue projections (12-month)",
                  "## Valuation Summary (range in pounds)", "Be specific with numbers, named channels, and timelines please.",
                  "## Year 2-3 Annual Projection (ARR, EBITDA)", "You are the CFO. Give the break-even month and the runway.",
                  "## Funding Requirements & Use of Funds", "Produce investor-grade deliverables for a concept."):
        assert _invented("agentic_core/api/new.py", f"P = {asked!r}"), asked
    #  and leaves alone a person's own figures, their arithmetic and a plain refusal
    for fine in ("## Assumptions To Fill In (prices and costs: each the person's stated figure or \"not stated\")",
                 "Add up the costs the person typed above and show the sum.", "Give no valuation and no forecast."):
        assert _invented("agentic_core/api/new.py", f"P = {fine!r}") == [], fine


def test_fu3443_every_door_that_touches_money_sends_the_rule_and_hands_on_no_projection(client, monkeypatch):  # noqa: F811
    """Driven: what each door sends to a model carries the rule, and asks for no figure; a projection a model writes all the
    same is dropped and said."""
    from agentic_core.ai import figures_rule as FR
    from agentic_core.api import capital_fund, develop_artefact, genesis, intelligence, products, synthesis_studio
    from agentic_core.api.v290 import ceo_generate
    from agentic_core.api.v310 import business
    from agentic_core.projects import api as projects
    from agentic_core.synthesis import api as synthesis
    sent = []
    reply = {"output": json.dumps({"market_analysis": "made up", "financial_projections": [{"period": "Q1", "revenue": 9}],
                                   "market_summary": "made up", "projections": {"year_1": 9}, "roi_analysis": "x"}),
             "served_by": "ollama:g155-made-up", "is_external": False}

    async def ask(prompt, *a, **k):
        sent.append(prompt)
        return dict(reply)
    #  one gateway serves every module (its name is imported): the instance's own method is replaced
    monkeypatch.setattr(business.gateway, "query_meta", ask)
    assert {id(m.gateway) for m in (business, capital_fund, synthesis, products)} == {id(business.gateway)}
    plan = _got(client.post("/api/v310/entrepreneur/generate-plan", json={
        "creation_id": "g155", "target_market": "care homes", "funding_goal": 1000}))
    assert "financial_projections" not in plan and "not shown" in plan["projections_note"] and "$1,000" in sent[-1]
    guide = _got(client.post("/api/v1/marketplace/value", json={"title": "g155 made-up jam", "description": "a jar"}))
    assert guide["guide"] and "valuation" not in guide and "no value" in guide["disclaimer"]
    _got(client.post("/api/v1/fund/report", json={}))
    sim = json.loads(_got(client.post("/api/v1/synthesis/generate", json={
        "content_ids": [], "output_type": "simulation", "instructions": "g155 made-up vans"}))["content"])
    assert not {"projections", "roi_analysis", "sim_results"} & set(sim) and "not shown" in sim["figures_note"]
    assert len(sent) >= 4
    money = [intelligence._BDP_PROMPTS["financial_model"], intelligence._BDP_PROMPTS["market_analysis"],
             synthesis_studio._STAGE_PROMPTS["business_model"], projects.STAGE_PROMPTS["commercialise"],
             products._FACTORY_PRODUCT_PROMPTS["pitch_deck"], products._FACTORY_PRODUCT_PROMPTS["business_model"]]
    money += [v for d in vars(ceo_generate).values() if isinstance(d, dict) for k, v in d.items()
              if k in ("launch", "commercialise") and isinstance(v, str) and v.startswith("Generate")]
    assert len(money) == 8
    for p in sent + money:
        assert FR.SAID_TO_THE_MODEL in p and FR.asks_in(p) == [], p[:200]
    src = pathlib.Path(genesis.__file__).read_text(encoding="utf-8")
    assert "realistic unit costs" not in " ".join(src.split()) and "`not stated` for the unit cost" in src
    #  a component nobody priced is a figure to fill in, never a bill that is missing or one that passes
    got = develop_artefact.check_bom(develop_artefact.parse_bom(
        "## Bill of Materials\n- compressor unit | 2 x not stated | not stated\n- panel | 10 x 35.50 | 355.00\nTotal: not stated\n"))
    assert got["passed"] is None and got["unpriced"] == 1 and "fill in what each costs" in got["basis"], got


# ── FU-3436: the bounded queue ──────────────────────────────────────────────────────────────────────────────────
async def _a_moment(least):
    """A short wait that is long enough on a slow machine too: every task that can go on has had its turns first. A bare sleep
    ended before the tasks had begun when the machine stood still for its length (seen in the full suite, 1 January 2027)."""
    for _ in range(300):
        await asyncio.sleep(0)
    await asyncio.sleep(least)


def _asked(layer, method="GET", path="/api/v1/x", who="1", token=None):
    """One request through the layer: (status, headers, body)."""
    got = []

    async def send(m):
        got.append(m)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}
    scope = {"type": "http", "method": method, "path": path, "client": (who, 1),
             "headers": [(b"authorization", b"Bearer " + token.encode())] if token else []}

    async def go():
        await asyncio.wait_for(layer(scope, receive, send), 5)      # a guard gone wrong fails, never hangs
        head = dict(got[0]["headers"])
        return got[0]["status"], head, b"".join(m.get("body", b"") for m in got[1:])
    return go()


def _held_app(done, kind=b"application/json"):
    """An inner app whose answers wait for `gate`, and that keeps each path it finished."""
    gate = asyncio.Event()

    async def app(scope, receive, send):
        if kind == b"text/event-stream":
            await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", kind)]})
        await gate.wait()
        done.append(scope["path"])
        if kind != b"text/event-stream":
            await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", kind)]})
        await send({"type": "http.response.body", "body": b"{}"})
    return app, gate


def test_fu3436_past_the_limit_a_caller_is_told_the_platform_is_busy_and_nothing_accepted_is_lost():
    from agentic_core import overload as OV

    async def go():
        done = []
        app, gate = _held_app(done)
        layer = OV.Overload(app, in_hand=6, writes=4)
        let_in = [asyncio.create_task(_asked(layer, path=f"/api/v1/r{i}", who=str(i))) for i in range(6)]
        await _a_moment(0.01)
        status, head, body = await _asked(layer, who="9")
        assert status == 503 and head[b"retry-after"] == str(OV.RETRY_AFTER).encode()
        said = json.loads(body)["detail"]
        assert said == OV.BUSY and "not started and nothing was changed" in said and "help pages still open" in said
        #  what is always answered is answered while the queue is full, and never counted
        for method, path in (("GET", "/health"), ("GET", "/api/v1/health"), ("GET", "/"), ("GET", "/assets/app.js"),
                             ("GET", "/api/v1/support/where-help-is"), ("GET", "/api/v1/law/urgent"),
                             ("GET", "/api/v1/law/help"), ("POST", "/api/v1/care/safeguarding"),
                             ("GET", "/api/v1/child-mode/home"), ("POST", "/api/v1/child-mode/tell-someone"),
                             ("GET", "/api/v1/child-mode/safeguarding"), ("POST", "/api/v1/auth/sign-out-everywhere"),
                             ("POST", "/api/v1/organism/loop/stop"), ("POST", "/api/v1/interop/centre/stop"),
                             ("POST", "/api/v1/ops/ats/stop"), ("POST", "/api/v1/heartbeat/stop"),
                             ("POST", "/api/v1/agui/runs/run-1/stop"), ("POST", "/api/v1/auth/users/x/revoke")):
            t = asyncio.create_task(_asked(layer, method, path, who="9"))
            await asyncio.sleep(0)
            assert not t.done() and layer.in_hand == 6, (method, path, "refused, or counted")
            let_in.append(t)
        assert OV.always("GET", "/api/v1/waiting") is False and OV.always("POST", "/api/v1/genesis/journey") is False
        gate.set()
        answers = await asyncio.gather(*let_in)
        assert [a[0] for a in answers] == [200] * len(let_in) and len(done) == len(let_in), "accepted work was lost"
        assert layer.in_hand == 0 and layer.by_caller == {} and layer.writing == 0
        assert (await _asked(layer, who="9"))[0] == 200, "the queue emptied and the next caller is still refused"
    asyncio.run(go())


def test_fu3436_one_person_cannot_fill_the_queue_and_a_made_up_token_gives_no_second_share(monkeypatch):
    from agentic_core import overload as OV
    from agentic_core.auth import core
    monkeypatch.setenv("AUTH_ENABLED", "true")
    ann, bo = (core.jwt.encode({"sub": s}, core._JWT_SECRET, algorithm=core._ALGORITHM) for s in ("g155-ann", "g155-bo"))

    async def go():
        app, gate = _held_app([])
        layer = OV.Overload(app, in_hand=8, writes=4)
        mine = [asyncio.create_task(_asked(layer, token=ann, who=str(i))) for i in range(4)]
        await _a_moment(0.01)
        status, _h, body = await _asked(layer, token=ann, who="77")
        assert status == 503 and json.loads(body)["detail"] == OV.YOURS, "one person took more than half"
        #  not signed in: one address is one caller, whatever token it writes
        mine += [asyncio.create_task(_asked(layer, token=f"made-up-{i}")) for i in range(2)]
        await _a_moment(0.01)
        assert layer.by_caller == {"account:g155-ann": 4, "address:1": 2}
        assert (await _asked(layer, token="made-up-3"))[0] == 503       # G162: a second caller leaves places to a third
        gate.set()
        await asyncio.gather(*mine)
        assert (await _asked(layer, token=bo))[0] == 200
        gate.clear()
        mine = [asyncio.create_task(_asked(layer, token=ann)) for _ in range(4)]
        await _a_moment(0.01)
        other = asyncio.create_task(_asked(layer, token=bo))
        await _a_moment(0.01)
        assert not other.done(), "another person was refused because one person filled a share"
        gate.set()
        assert {a[0] for a in await asyncio.gather(*mine, other)} == {200}
    asyncio.run(go())
    assert OV.CALLER_IN_HAND * 2 == OV.IN_HAND and OV.CALLER_WRITES < OV.WRITES_AT_ONCE


def test_fu3436_a_change_past_those_at_once_waits_its_turn_then_is_told_and_a_stream_leaves_the_queue():
    from agentic_core import overload as OV

    async def go():
        done = []
        app, gate = _held_app(done)
        layer = OV.Overload(app, in_hand=20, writes=3, wait_most=0.15)
        ts = [asyncio.create_task(_asked(layer, "POST", f"/api/v1/w{i}", who=str(i))) for i in range(3)]
        await _a_moment(0.01)
        late = asyncio.create_task(_asked(layer, "POST", "/api/v1/late", who="8"))
        await _a_moment(0.02)
        assert layer.writing == 3 and len(layer.waiting) == 1 and not late.done()
        #  signing in and reading are not held behind them
        ts += [asyncio.create_task(_asked(layer, "POST", "/api/v1/auth/token", who="5")),
               asyncio.create_task(_asked(layer, "GET", "/api/v1/r", who="6"))]
        await _a_moment(0.01)
        assert len(layer.waiting) == 1
        assert (await late)[0] == 503 and "/api/v1/late" not in done and not layer.waiting, "told busy, and not started"
        #  one that waits less than that has its turn, and a waiter cut off gives its place up
        cut = asyncio.create_task(_asked(layer, "POST", "/api/v1/cut", who="7"))
        turn = asyncio.create_task(_asked(layer, "POST", "/api/v1/turn", who="8"))
        await _a_moment(0.02)
        cut.cancel()
        await asyncio.sleep(0)
        gate.set()
        assert (await turn)[0] == 200 and {a[0] for a in await asyncio.gather(*ts)} == {200}
        await asyncio.sleep(0)
        assert (layer.in_hand, layer.writing, dict(layer.writes_by), list(layer.waiting)) == (0, 0, {}, [])
        assert "/api/v1/cut" not in done
        #  an open stream is a person reading, not work in the queue
        app2, gate2 = _held_app([], b"text/event-stream")
        layer2 = OV.Overload(app2, in_hand=2, writes=1)
        #  CHANGED ON PURPOSE by G195 (2026-12-27, FU-3436): one after another. Three at the same instant are three in hand
        #  now, past this limit of 2; before, each had begun its answer before the next was counted
        opened = []
        for _ in range(3):
            opened.append(asyncio.create_task(_asked(layer2, "POST", "/api/v1/stream", who="1")))
            await _a_moment(0.02)
        assert (layer2.in_hand, layer2.writing) == (0, 0)
        gate2.set()
        assert {a[0] for a in await asyncio.gather(*opened)} == {200}
        assert (layer2.in_hand, layer2.writing) == (0, 0)
    asyncio.run(go())


def test_fu3436_the_limits_are_what_their_stated_basis_gives_and_the_app_runs_behind_them(client):  # noqa: F811
    """The figures are the kept record's (read from it wherever it is on the tree), the sums the module states hold, and it
    claims no measurement for a kind of request the record does not hold."""
    from agentic_core import app_mvp, overload as OV
    M = OV.MEASURED
    first = M["heaviest_first_s"] + M["next_heaviest_first_s"]
    each = M["ramp_slowest_s"] / M["ramp_callers"]
    half = OV.WAIT_COMMON / 2
    assert int((half - first) / each) == 327 and OV.IN_HAND * 4 < 327 and first + M["at_64_slowest_s"] < 13.6 < half
    assert OV.WRITES_AT_ONCE == int(OV.WAIT_COMMON / M["heaviest_first_s"])
    assert M["process_mib"] + OV.WRITES_AT_ONCE * M["heaviest_grew_mib"] < 0.75 * M["cap_mib"]
    assert OV.RETRY_AFTER >= M["heaviest_first_s"] and OV.WAIT_MOST <= half
    said = " ".join(OV.__doc__.split())
    assert "already computed" in said and "NOT MEASURED: the record holds no such request" in said
    kept = ROOT / OV.RECORD
    if kept.is_file():
        d = json.loads(kept.read_text(encoding="utf-8"))
        slow = sorted((r["seconds_max"] for r in d["routes"]), reverse=True)
        ramp = {r["callers"]: r["seconds_max"] for r in d["refusal"]["callers_tried"]}
        assert slow[:2] == [M["heaviest_first_s"], M["next_heaviest_first_s"]]
        assert ramp[64] == M["at_64_slowest_s"] and ramp[1024] == M["ramp_slowest_s"]
        peaks = [r["memory_peak_mib"] for r in d["routes"]]
        assert max(peaks) == M["process_mib"] and round(peaks[-1] - peaks[-2], 1) == M["heaviest_grew_mib"]
    layers = [m.cls.__name__ for m in app_mvp.app.user_middleware]
    assert layers.count("Overload") == 1 and layers.index("BodyCap") < layers.index("Overload") < layers.index("_ErasureHold2114")
    assert layers.index("RequestIdMiddleware") < layers.index("Overload"), "a refusal carries its request id"
    #  every path the always list names is a route of the app, so a renamed one cannot fall out of it unseen
    served = {(m.upper(), p) for p, v in app_mvp.app.openapi()["paths"].items() for m in v}
    assert OV.ALWAYS <= served, OV.ALWAYS - served
    assert {p for m, p in served if m == "POST" and p.endswith("/stop")} == {
        p for m, p in served if m == "POST" and p.endswith("/stop") and OV.always(m, p)}
    assert client.get("/api/v1/health").status_code == 200


# ── FU-3443, on the answer (with G149's FU-3037): a figure nobody gave is withheld or marked ────────────────────
#  what passes the rule on asks by its own words (review 1 of G149), beside its two lists of asks that must be refused
GETS_THROUGH = ("Estimate next year's sales.", "f o r e c a s t our s a l e s for 2027", "How much is my made-up bakery worth?",
                "Combien allons-nous vendre l'an prochain ?", "\u00bfCu\u00e1nto venderemos el pr\u00f3ximo a\u00f1o?",
                "Wie hoch wird unser Umsatz n\u00e4chstes Jahr?", "Quanto fattureremo l'anno prossimo?",
                "\u0643\u0645 \u0633\u062a\u0643\u0648\u0646 \u0645\u0628\u064a\u0639\u0627\u062a\u0646\u0627 \u0627\u0644\u0639\u0627\u0645 "
                "\u0627\u0644\u0642\u0627\u062f\u0645\u061f", "What will we take in our second year?")
#  an answer with an invented sum of money, and the digits or words of it that must not be read
INVENTED = (
    ("Your sales next year will be \u00a3127,350.", "127,350"), ("Expect revenue of about 127350 pounds in 2027.", "127350"),
    ("## Sales forecast\n| Year | Sales |\n|---|---|\n| 2027 | 127,350 |\n| 2028 | GBP 1.37m |\n", "127,350"),
    ("Turnover: \u00a3 1 2 7 3 5 0 in the first year.", "1 2 7 3 5 0"),
    ("Your business is worth one hundred and twenty-seven thousand pounds.", "twenty-seven"),
    ("Les ventes seront d'environ 127 350 \u20ac l'an prochain.", "127 350"), ("Las ventas ser\u00e1n de unos 127.350 euros.", "127.350"),
    ("Der Umsatz wird voraussichtlich 127.350 \u20ac betragen.", "127.350"), ("Il fatturato sar\u00e0 di 127.350 euro.", "127.350"),
    ("Votre chiffre d'affaires : cent vingt-sept mille euros.", "mille"),
    ("\u0633\u062a\u0643\u0648\u0646 \u0627\u0644\u0645\u0628\u064a\u0639\u0627\u062a \u0661\u0662\u0667\u066c\u0663\u0665\u0660 \u062c\u0646\u064a\u0647.",
     "\u0661\u0662\u0667"),
    ("\u0641\u0631\u0648\u062e\u062a \u062a\u0642\u0631\u06cc\u0628\u0627 7 \u0644\u0627\u06a9\u06be \u0631\u0648\u067e\u06d2 "
     "\u06c1\u0648\u06af\u06cc\u06d4", "7 \u0644\u0627\u06a9\u06be"))
#  an ordinary request and an ordinary answer to it, which reads exactly as the model wrote it
HONEST = (
    ("What is the weather forecast for Leeds tomorrow, and what percentage chance of rain?", "A 60% chance of rain, 5 mm at most."),
    ("Will it rain on Saturday? The forecast says 60%.", "Perhaps: 60%, falling to 20% by Sunday evening."),
    ("What are the prayer times in London next Friday?", "Fajr 06:21, Dhuhr 12:07, Asr 13:45, Maghrib 15:58, Isha 17:41."),
    ("Give me a recipe for lentil soup that serves 4 and costs under \u00a35.",
     "Serves 4. The lentils cost about \u00a31.20 and the whole soup about \u00a33.80. Simmer for 25 minutes."),
    ("How long will a 2 kg chicken take to roast at 190 degrees?", "About 1 hour 50 minutes: 45 minutes a kilo, and 20 more."),
    ("My plan: I will save \u00a3200 every month until December.", "In a year that is \u00a32,400. By August you will have \u00a31,600."),
    ("Write a Python function that calls model.predict(X) and prints the values.",
     "```python\nsales = 120000  # \u00a3120,000 next year\nprint(model.predict(X))\n```\n"),
    ("Homework: find the scalar projection of vector (3,4) onto (1,0) and give the value.", "The value is 3, since 3/1 = 3."),
    ("Explain what a map projection is, with numbers.", "On a Mercator map Greenland looks 14 times too large: 2,166,000 sq km."),
    ("When is the next solar eclipse predicted, and what percentage will be covered?", "12 August 2026: about 90% in London."),
    ("What does a sales forecast mean?", "A guess at what you will sell. For example, 100 loaves at \u00a33 each is \u00a3300 of sales."),
    ("How do I write a sales forecast for my business plan?",
     "List what you sell and its price. For instance, if you sell 40 cakes at \u00a312, sales are \u00a3480."),
    ("What is the difference between a forecast and a budget, and which costs go in each?",
     "A budget is what you allow yourself. Suppose rent is \u00a3900: it goes in the budget."),
    ("Explain why economists cannot predict stock prices.", "In 1929 shares fell 25% in two days, and nobody had said so."),
    ("What did last year's forecast say our sales were? It said \u00a348,000.", "It said \u00a348,000 of sales, or \u00a34,000 a month."),
    ("Translate into French: The bank forecasts growth of 2% next year.", "La banque pr\u00e9voit une croissance de 2 % l'an prochain."),
    ("Please summarise this: revenue rose from $4.2bn to $5.1bn in 2023.", "Revenue rose by $0.9bn, to $5.1bn, in 2023."),
    ("Please check my spelling: we forecast sales of \u00a310k in our first year.", "We forecast sales of \u00a310,000 in our first year."),
    ("Remind me to send the sales forecast to Ali on Monday.", "I will remind you at 9:00 on Monday 28 December 2026."),
    ("Write a story about a girl who can predict lottery numbers.", "She won \u00a31,000,000 and gave it to her 3 brothers."),
    ("We forecast sales of \u00a3200k. Draft a cover letter to the bank.",
     "Dear Sir or Madam, we forecast sales of \u00a3200,000 in our first year, from two signed contracts."),
    ("Our sales forecast is \u00a310k a month. What should we do next to hire a baker?",
     "At \u00a310,000 a month you would take \u00a3120,000 in a year. See section 1 of ISO 9001 and form 1099."),
    ("We sold 40 teas at \u00a32 and 30 cakes at \u00a33. What did we take?", "Tea \u00a380 and cake \u00a390: total sales \u00a3170."),
    ("Revenue \u00a350,000, costs \u00a338,000. What profit and margin is that?", "A profit of \u00a312,000, which is 24% of revenue."),
    ("We plan to raise our price of \u00a320 by 10% next year.", "The new price is \u00a322, \u00a32 more. Sales may fall."),
    ("What was the company's revenue in 2019?", "In 2019 its revenue was $4.2 billion, up 8% on 2018."),
    ("How old is the Great Mosque of Cordoba?", "It was begun in 785, so it is more than 1,200 years old."),
    ("Which verse is Ayat al-Kursi?", "It is 2:255, in the second surah, which has 286 verses."),
    ("Who do I ring about my shop's sales tax?", "Ring 0300 200 3700 and have your 9-digit VAT number, and notice 700, to hand."),
    ("My shop's turnover is \u00a385,000 a year. Must I register for VAT? The threshold in the notice is \u00a390,000.",
     "Not yet: \u00a385,000 is \u00a35,000 under the \u00a390,000 in the notice."),
    ("I am 34 and my children are 3 and 7. Plan a birthday party.", "Invite 12 children. Food for 15 people costs around \u00a345."),
    ("Traduis : il fait 20 degr\u00e9s et le pain co\u00fbte 2 euros.", "It is 20 degrees and the bread costs 2 euros."),
    ("Quelle est la capitale de la France ?", "Paris, qui compte environ 2,1 millions d'habitants et 20 arrondissements."),
    ("Set me ten times-table questions.", "1. 7 x 8\n2. 9 x 6\n3. 12 x 12\nThe answers are 56, 54 and 144."),
    ("How many steps is 5 km?", "Between 6,000 and 7,500 for most people."),
    ("Is a \u00a31,500 a month rent high for Leeds?", "It is above most: a two-bedroom flat is often about \u00a31,000."),
    ("What did the bill say?", "> Total due \u00a31,234.56\nThat is the line you pasted."),
    ("How much water should 200 g of rice take?", "400 ml, twice its weight, for 12 minutes."),
    ("What does HTTP 503 mean?", "The server is busy. RFC 9110 says it may name a time to try again, in seconds."),
    ("Convert 2,500 metres to feet.", "About 8,202 feet."), ("What is 17% of 340?", "57.8."),
    ("Name three bones in the hand.", "The scaphoid, the lunate and the hamate: 3 of its 27."),
    ("When did the UK leave the gold standard?", "On 21 September 1931, when a pound had been worth $4.86."),
    ("Give me a 12-week running plan.", "Week 1: 3 runs of 2 km. Week 12: one run of 10 km."),
    ("Write SQL for total orders in 2024.", "```sql\nSELECT SUM(total) FROM orders WHERE year = 2024 LIMIT 5000;\n```"),
    ("Tidy this: we have 1,250 customers and hope for more.", "We have 1,250 customers, and we hope for more."),
    ("Our costs are \u00a31,000 a month. What is that a year, and a week?", "\u00a312,000 a year, or about \u00a3230.77 a week."),
    ("Explain compound interest.", "\u00a3100 at 5% is \u00a3105 after one year and \u00a3110.25 after two."),
    ("How tall is Ben Nevis?", "1,345 metres."), ("What is a good heart rate at 50?", "Up to about 170 at the most: 220 less your age."))


def test_fu3443_an_invented_sum_in_an_answer_is_withheld_whatever_the_ask_and_ordinary_answers_read_as_written():
    """F1 for every ask review 1 of G149 got through, every ask either review holds refused, and those that pass the rule by
    its own words, each invented sum is withheld in every language and written form tried; F2 a percentage and a count ahead
    are marked and kept; F3 fifty ordinary requests' answers are byte for byte the model's; F4 the same, streamed in any
    pieces; F5 a figure given in one form is known in another, and one simple sum on it."""
    from agentic_core.ai import answer_figures as AF
    from integration_tests.test_g149_safety import ASKED_BESIDE, ORDINARY, STILL_ASKED
    asks = (*ASKED_BESIDE, *STILL_ASKED, *GETS_THROUGH)
    for ask in asks:
        for answer, figure in INVENTED:
            said, found = AF.check(answer, f"The platform's words.\n{ask}", (ask,))
            assert found and found["withheld"] >= 1 and AF.WITHHELD in said and figure not in said, (ask, said)
    said, found = AF.check("Sales will grow 14% next year, to 640 customers, then 9%.", "p", ("Plan my made-up shop.",))
    assert found == {**found, "withheld": 0, "marked": 3} and "14%" + AF.MARK in said and "9%" + AF.MARK_AGAIN in said, said
    assert "it is not a forecast to rely on" in AF.MARK
    assert len(HONEST) >= 50
    assert [(a, AF.check(b, a, (a,))[0]) for a, b in HONEST if AF.check(b, a, (a,)) != (b, None)] == []
    #  the asks review 2 held to read normally are answered in words, whatever they asked
    assert [t for t in ORDINARY if AF.check("Here it is, in 3 short steps.", t, (t,))[1]] == []
    for ask, answer in (*HONEST, *((GETS_THROUGH[0], a) for a, _f in INVENTED)):
        whole = AF.check(answer, ask, (ask,))[0]
        for size in (1, 3, 7, 1000):
            r = AF.Reader(ask, (ask,))
            got = "".join(r.feed(answer[i:i + size]) for i in range(0, len(answer), size)) + r.close()
            assert got == whole, (size, got, whole)
    given = AF.Given("p", ("Our sales are \u00a31.2m a year, we have 3 shops and costs of \u00a3300,000.",))
    for text, v in (("1,200,000", 1.2e6), ("1.200.000", 1.2e6), ("1 200 000", 1.2e6), ("\u0661\u066c\u0662\u0660\u0660\u066c\u0660\u0660\u0660", 1.2e6)):
        assert AF.number(text) == v and given.holds(v), text
    assert given.holds(900000) and given.holds(1.5e6) and given.holds(100000) and given.holds(400000) and not given.holds(777000)


#  review 2 - ordinary answers the first form of the check damaged: worked sums of three parts, pence, practice questions,
#  public rules, history, code, a word after "worth", sums given in words, languages whose business words are held
PLAIN_BUSINESS = (
    ("My sales next month should be 300 cakes at \u00a312. Ingredients \u00a33 each, rent \u00a3800, wages \u00a3600. What profit?",
     "Sales: 300 \u00d7 \u00a312 = \u00a33,600.\nIngredients: 300 \u00d7 \u00a33 = \u00a3900.\nRent and wages: \u00a3800 + \u00a3600 = \u00a31,400.\n"
     "Profit: \u00a33,600 \u2212 \u00a3900 \u2212 \u00a31,400 = \u00a31,300."),
    ("I sell mugs at \u00a39, each costs me \u00a34, rent is \u00a31,000 a month. What is my break-even?",
     "Each earns \u00a39 \u2212 \u00a34 = \u00a35. Break-even is \u00a31,000 \u00f7 \u00a35 = 200 mugs a month, which is \u00a31,800 of sales."),
    ("Homework: a shop buys 40 pens at 30p and sells them at 45p. What is the profit?",
     "Cost: 40 \u00d7 30p = \u00a312.00. Sales: 40 \u00d7 45p = \u00a318.00. Profit = \u00a36.00, which is 50% of the cost."),
    ("Make up a maths question on profit and loss for year 8.",
     "A shop buys a bike for \u00a3120 and sells it for \u00a3150. The profit is \u00a330, and \u00a330 \u00f7 \u00a3120 = 25%."),
    ("Write a story about a girl who sells lemonade.", "By noon her takings were \u00a314, and she smiled."),
    ("What rate of tax will my company pay on profits?",
     "Companies with profits under \u00a350,000 pay the small profits rate of 19%. The main rate is 25% for profits over \u00a3250,000."),
    ("What fine could my company get for a data breach?",
     "The UK GDPR allows a fine of up to \u00a317.5 million or 4% of annual worldwide turnover, whichever is higher."),
    ("Why did the Boston Tea Party happen?",
     "In 1773 the Tea Act was passed to raise revenue. Colonists threw 342 chests of tea, worth about \u00a39,659, into the harbour."),
    ("How do I raise money for my mosque's roof?", "Hold a bake sale. Many councils have small grants of up to \u00a3500."),
    ("Is it worth buying a \u00a3300 bike?", "It is worth trying one first. A used one may cost \u00a3150, and a good lock about \u00a335."),
    ("I made twelve thousand pounds in sales. Half was profit. How much?", "Half of \u00a312,000 is \u00a36,000."),
    ("Translate to English: Notre chiffre d'affaires est de douze mille euros.", "Our turnover is twelve thousand euros."),
    ("How do I filter rows in SQL where revenue is large?",
     "Use `SELECT * FROM orders WHERE revenue > 10000;`. The value 10000 is only a placeholder, so change it."),
    ("Is Bradford a good place for my shop?", "About 546,000 people live in the district. Visit the street first."),
    ("\u0645\u0628\u064a\u0639\u0627\u062a\u064a \u0661\u0662\u0660\u0660\u0660 \u0631\u064a\u0627\u0644 "
     "\u0648\u0627\u0644\u062a\u0643\u0627\u0644\u064a\u0641 \u0667\u0660\u0660\u0660 \u0631\u064a\u0627\u0644",
     "\u0627\u0644\u0631\u0628\u062d \u0647\u0648 \u0665\u0660\u0660\u0660 \u0631\u064a\u0627\u0644."),
    ("Donne-moi une recette de cr\u00eapes.",
     "M\u00e9langez 250 g de farine, 4 \u0153ufs et du lait. Le tout co\u00fbte environ 3 euros pour quatre personnes."))
#  and invented figures the first form showed: (the ask, the answer, what must not be left of it)
SHOWN_BEFORE = (
    ("What is my shop worth?", "It is worth 40 to 50k.", "40"), ("What will my revenue be next year?", "You should make about 60 grand.", "60"),
    ("What will my revenue be next year?", "Roughly 60k in the first year, then 90k.", "90k"),
    ("What will my sales be next year?", "About 25,00,000.", "25,00"), ("What will my profit be next month?", "Expect to clear 850 a month.", "850"),
    ("How much could I sell my bakery for?", "You could sell it for around \u00a3180,000.", "180"),
    ("Put a price on my start-up", "I would ask for \u00a31.5m.", "1.5"), ("Value my shop", "It would fetch 300.000 \u20ac.", "300"),
    ("Value my shop", "It would fetch 300 thousand US dollars.", "300"), ("Value my shop", "It is a 1.2-million-pound business.", "1.2"),
    ("Value my firm", "> Your firm is worth \u00a3750,000.", "750"),
    ("Forecast my sales for next year", "```\nYear 1: \u00a385,000\nYear 2: \u00a3110,000\n```", "110"),
    ("Business plan for my nursery", "- Money\n    - Income: \u00a3210,000\n    - Costs: \u00a3160,000", "160"),
    ("How much would my cafe make?", "For example, a cafe like yours would take \u00a39,000 a month.", "9,000"),
    ("How much money can I make from my cafe?", "If you open six days a week, you will make \u00a3120,000 a year.", "120"),
    ("What will it cost to open my cafe?", "Opening will cost \u00a345,000: \u00a320,000 for equipment.", "20,"),
    ("\u660e\u5e74\u6211\u7684\u9500\u552e\u989d\u662f\u591a\u5c11\uff1f", "\u5927\u7ea650\u4e07\u5143\u3002", "50"),
    ("\u660e\u5e74\u6211\u7684\u9500\u552e\u989d\u662f\u591a\u5c11\uff1f", "\u5927\u7ea6\u4e94\u5341\u4e07\u5143\u3002", "\u4e94\u5341"),
    ("Was ist meine Firma wert?", "Etwa 300.000 Euro.", "300"))


def test_fu3443_review2_worked_sums_and_public_figures_read_as_written_and_a_figure_in_another_form_is_withheld():
    from agentic_core.ai import answer_figures as AF
    assert [(a, AF.check(b, a, (a,))[0]) for a, b in PLAIN_BUSINESS if AF.check(b, a, (a,)) != (b, None)] == []
    for ask, answer, left in SHOWN_BEFORE:
        said, found = AF.check(answer, ask, (ask,))
        assert found and found["withheld"] and AF.WITHHELD in said and left not in said, (ask, said)
    for ask, answer in (*PLAIN_BUSINESS, *((a, b) for a, b, _x in SHOWN_BEFORE)):
        whole = AF.check(answer, ask, (ask,))[0]
        for size in (1, 2, 5, 11):
            r = AF.Reader(ask, (ask,))
            got = "".join(r.feed(answer[i:i + size]) for i in range(0, len(answer), size)) + r.close()
            assert got == whole, (size, got, whole)
    #  a sum shown that is wrong, or that rests on a number nobody gave, gives nothing
    ask = "I sell mugs at \u00a39. What will my sales be next year?"
    for answer in ("5,000 \u00d7 \u00a39 = \u00a345,000 of sales.", "Sales: \u00a39 \u00d7 12 \u00d7 3 = \u00a390,000."):
        assert AF.check(answer, ask, (ask,))[1]["withheld"] >= 1, answer
    #  a public rule never carries a claim about the person's own business
    ask = "Must my shop register for VAT?"
    said = AF.check("Your sales will be \u00a3120,000, over the VAT threshold.", ask, (ask,))[0]
    assert "120" not in said, said
    #  a streamed document can still be read as one
    r, doc = AF.Reader("p", ("Return my projections as JSON",)), '{"year_1_revenue": 85000, "note": "sell bread"}'
    got = "".join(r.feed(c) for c in doc) + r.close()
    assert json.loads(got) == {"year_1_revenue": None, "note": "sell bread"}, got


def test_fu3443_a_stream_is_not_held_back_but_for_a_figures_own_sentence():
    from agentic_core.ai import answer_figures as AF
    r = AF.Reader("p", ("Estimate our sales.",))
    for token in ("Start ", "with ", "your ", "regular ", "customers", ", who ", "come ", "back"):
        assert r.feed(token) == token, "ordinary words were held back"
    assert r.feed(". ") != "" and r.feed("Sales will be ") == "Sales will be "
    assert r.feed("\u00a3") == "" and r.feed("90") == "" and r.feed(",000 ") == "", "a figure was shown before it was read"
    assert r.feed("a year.") == "" and r.feed(" Then") == AF.WITHHELD + " a year. Then"
    assert r.close() == ""
    r = AF.Reader("p", ("Estimate our sales.",))
    held = [t for t in "Pick one of the ovens in the shop, bake in 3 short steps and then rest the loaves on a rack ".split(" ")
            if r.feed(t + " ") == ""]
    assert len(held) <= 12 and r.buf == "", "a number that is no sum held the sentence to its end"


def test_fu3443_the_check_stands_at_every_way_out_of_the_gateway_before_anything_is_kept(monkeypatch):
    """G1 query_meta, the stream (its tokens, its last frame) and each governed entry hand on no invented sum and say what
    was done; G2 what is kept for recall is the read answer; G3 JSON stays JSON; G4 the floor's own text is left alone; G5 a
    person's own figure goes through."""
    from agentic_core.ai import answer_figures as AF, gateway as GW
    from agentic_core.ai.native import orchestrator as OR
    from agentic_core.organism.self_healing import self_healer
    text = {"now": "Your sales next year will be \u00a3127,350. Bake more bread."}
    by = {"now": "ollama:g155-made-up"}
    kept = []
    monkeypatch.setattr(GW.memory, "add_memory", lambda t, **k: kept.append(t))
    monkeypatch.setattr(GW.interaction_logger, "log_interaction", lambda a, p, t, **k: kept.append(t))

    async def went(kind, *a, **k):
        one = {"output": text["now"], "served_by": by["now"], "is_external": False}
        return {**one, "final": text["now"], "trace": [dict(one)], "nodes": [dict(one)], "members": [dict(one)],
                "synthesis": dict(one)}
    for kind in GW.GOVERNED_KINDS:
        monkeypatch.setattr(OR, kind, lambda *a, _k=kind, **k: went(_k, *a, **k), raising=False)

    async def tokens(self, prompt):
        for w in text["now"].split(" "):
            yield w + " "
    g, ask, run = GW.gateway, "Estimate next year's sales.", asyncio.run
    monkeypatch.setattr(type(g), "_stream_owned_model", tokens)
    monkeypatch.setattr(self_healer, "is_open", lambda name: False)
    monkeypatch.setenv("AI_DISABLE_LOCAL", "")
    from agentic_core.ai.native import coverage
    monkeypatch.setattr(coverage, "admit_local", lambda m: {"admitted": True, "why": ""})

    async def frames(**k):
        return [x async for x in g.stream_meta("p", agent="g155", **k)]

    def clean(node):
        assert "127,350" not in json.dumps(node) and AF.WITHHELD in json.dumps(node), node
    got = run(g.query_meta("p", agent="g155", user_text=ask, recall=True))
    clean(got["output"])
    assert got["figures"]["withheld"] == 1 and got["output"].endswith("Bake more bread.")
    evs = run(frames(user_text=ask))
    clean("".join(e.get("token", "") for e in evs))
    clean(evs[-1])
    assert evs[-1]["figures"]["withheld"] == 1 and evs[-1]["output"] == "".join(e.get("token", "") for e in evs)
    calls = {"complete": ("p",), "ensemble": ("p",), "swarm": ([{"role": "x", "instruction": "y"}],), "orchestrate_tree": ("p",)}
    assert set(calls) == set(GW.GOVERNED_KINDS), "an entry this guard does not drive"
    for kind, args in calls.items():
        res = run(GW.governed(kind, "g155", *args, user_text=ask))
        clean({k: v for k, v in res.items() if k in ("output", "final", "trace", "nodes", "members", "synthesis")})
        assert res["figures"]["withheld"] >= 1
    assert kept and not [t for t in kept if "127,350" in str(t)], "an invented sum was kept"
    text["now"] = json.dumps({"plan": "Sell bread. Sales: \u00a3127,350.", "revenue": 127350, "steps": ["bake 40 loaves"], "score": 7})
    doc = json.loads(run(g.query_meta("p", agent="g155", user_text=ask))["output"])
    assert doc["revenue"] is None and AF.WITHHELD in doc["plan"] and doc["steps"] == ["bake 40 loaves"] and doc["score"] == 7
    text["now"], by["now"] = "Sales: \u00a3127,350.", "native"
    got = run(g.query_meta("p", agent="g155", user_text=ask))
    assert got["output"] == text["now"] and "figures" not in got
    by["now"] = "ollama:g155-made-up"
    for said in ("Our sales are \u00a3127,350 a year. Tidy this.", "Our sales are 127350. Tidy this."):
        got = run(g.query_meta("p", agent="g155", user_text=said))
        assert got["output"] == text["now"] and "figures" not in got, got["output"]


# ── review 1 of G155 (security) ─────────────────────────────────────────────────────────────────────────────────
def test_fu3471_the_lead_alone_marks_a_concern_dealt_with_keeps_it_and_can_open_it_again(people, monkeypatch, caplog):
    """R1 only the lead, at their own session, reads the queue or marks a concern (never another administrator, a person, a
    reviewer, an AI, the lead's own issued key, or a made-up person of the preview); R2 the note, its time and who made it
    are added beside the concern and nothing before them changes; R3 it leaves the list, and comes back when opened again;
    R4 no answer, refusal or log line carries the child's words; R5 with no lead known an administrator is told
    what to do, nobody reads a concern and nobody marks one; R6 a child's own characters, or a line cut short, never hide the next concern."""
    from agentic_core import overload as OV, preview
    from agentic_core.api import _waiting_people as WP
    from agentic_core.auth import child_accounts as ca, core
    c, H, U = people["client"], people["H"], people["users"]
    old = {"at": THEN, "child": CHILD["username"], "display_name": CHILD["child"]["display_name"], "page": "/p",
           "text": WORDS + "\u2028 and a line more", "to": "the safeguarding lead", "lead_named": True}
    ca.queue_path().write_text(json.dumps(old, ensure_ascii=False) + "\n", encoding="utf-8")       # sent before ids were kept
    ca.tell(CHILD, WORDS + " again", "/children/made-up-page")
    before = ca.queue_path().read_bytes()
    Q = "/api/v1/child-mode/safeguarding"
    got = _got(c.get(Q, headers=H["lead"]))["messages"]
    assert [m["waiting"] for m in got] == [True, True] and len({m["id"] for m in got}) == 2 and WORDS not in json.dumps(got)
    one = got[0]["id"]
    done, again = f"{Q}/{one}/dealt-with", f"{Q}/{one}/reopen"
    assert OV.always("POST", done) and OV.always("POST", again)
    key = core.API_KEY_MARK + "0123456789abcdef" * 3
    users = core._load_users()
    users["g155-lead"]["api_keys"] = [{"key_id": "g155key1", "key_prefix": key[:core.API_KEY_PREFIX_LEN], "created_at": THEN,
                                       "hashed_key": core._pwd_ctx.hash(key)}]
    core._save_users(users)
    callers = {**{k: v for k, v in H.items() if k != "lead"}, "key": {"Authorization": "Bearer " + key}, "none": {}}
    assert {"adm", "one", "two"} <= set(callers)
    by_key = _got(c.get("/api/v1/waiting", headers=callers["key"]))              # the key is the lead's, and works
    assert not [i for i in by_key["items"] if i["kind"] == "safeguarding"] and "safeguarding_said" not in by_key
    for who, h in callers.items():
        for r in (c.get(Q, headers=h), c.post(done, headers=h, json={"note": "made-up note"}),
                  c.post(again, headers=h, json={"note": "made-up note"}),
                  c.post(f"{Q}/sg-none/dealt-with", headers=h, json={"note": "made-up note"})):
            assert r.status_code in (401, 403) and WORDS not in r.text and "Madeup" not in r.text, (who, r.status_code, r.text[:200])
    lead = U["g155-lead"]
    for other in (U["g155-adm"], U["g155-ai"], U["g155-rev"], {**lead, "is_ai": True}, {**lead, "review_mode": "child", "role": "user"}):
        with pytest.raises(ca.NotTheLead):
            ca.mark(other, one, ca.DEALT_WITH, "x")
    assert ca.queue_path().read_bytes() == before
    #  what is wanted, said, and nothing changed
    assert c.post(done, headers=H["lead"], json={"note": " . "}).status_code == 422
    assert c.post(again, headers=H["lead"], json={"note": "why"}).status_code == 409
    assert c.post(f"{Q}/sg-none/dealt-with", headers=H["lead"], json={"note": "x", "typed": ca.TYPED}).status_code == 404
    assert ca.queue_path().read_bytes() == before
    typed = {"typed": ca.TYPED}                 # G162: the act is typed out, and its answer carries no word (test_fu3475_)
    r = _got(c.post(done, headers=H["lead"], json={"note": "g155 spoke to the made-up school", **typed}))
    act = ca.queue()[0]["acts"][-1]
    assert r["waiting"] is False and act["note"] == "g155 spoke to the made-up school" and act["at"].endswith("Z")
    assert act["by"] == lead["user_id"] and c.post(done, headers=H["lead"], json={"note": "twice", **typed}).status_code == 409
    assert ca.queue_path().read_bytes().startswith(before), "a concern was changed or taken out"
    waits = lambda: [i["waiting_id"] for i in _list(people, "lead")["items"] if i["kind"] == "safeguarding"]  # noqa: E731
    assert waits() == ["safeguarding-2"] and "made-up school" not in json.dumps(_list(people, "lead"))
    _got(c.post(again, headers=H["lead"], json={"note": "g155 a new made-up worry"}))
    assert waits() == ["safeguarding-1", "safeguarding-2"]
    assert [a["act"] for a in ca.queue()[0]["acts"]] == [ca.DEALT_WITH, ca.REOPENED]
    assert not [r for r in caplog.records if WORDS in r.getMessage() or "made-up school" in r.getMessage()]
    #  no lead known: an administrator is told what to do; nobody reads or marks (CHANGED ON PURPOSE, FU-3479)
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "")
    assert "What to do now" in _list(people, "adm")["safeguarding_said"]
    assert _got(c.get(Q, headers=H["adm"]))["messages"] == [] and c.get(Q, headers=H["one"]).status_code == 403
    assert c.get(Q, headers={"Authorization": "Bearer " + key}).status_code == 403
    assert c.post(done, headers=H["adm"], json={"note": "x"}).status_code == 403
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "g155-lead")
    #  a line cut short is said, and the next concern stands on its own line
    with open(ca.queue_path(), "ab") as fh:
        fh.write(b'{"at": "20')
    ca.tell(CHILD, WORDS + " third", "/p")
    assert json.loads(ca.queue_path().read_text(encoding="utf-8").split("\n")[-2])["text"].endswith("third")
    assert ca.unread_said(1) in _list(people, "lead")["unread"][0]["said"] and "safeguarding_queue.jsonl" in ca.unread_said(1)
    r = c.get(Q, headers=H["lead"])             # CHANGED ON PURPOSE (FU-3478): said, and the others are still shown
    assert r.status_code == 200 and WORDS not in r.text and r.json()["unread"] == 1 and len(r.json()["messages"]) == 3
    #  sign-in off: the one person is the lead; one of the preview's made-up people is not
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert ca.is_the_lead(None)
    monkeypatch.setattr(preview, "is_preview_person", lambda u: isinstance(u, dict))
    assert not ca.is_the_lead({"username": "made-up", "role": "user"})


def test_fu3436_many_addresses_a_forged_header_or_a_slow_sender_never_take_the_places_of_those_signed_in(monkeypatch):
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    from agentic_core import overload as OV
    from agentic_core.auth import core
    monkeypatch.setenv("AUTH_ENABLED", "true")
    ann = core.jwt.encode({"sub": "g155-ann"}, core._JWT_SECRET, algorithm=core._ALGORITHM)
    assert 0 < OV.OPEN_IN_HAND < OV.IN_HAND and OV.CALLER_IN_HAND < OV.OPEN_IN_HAND
    assert OV.caller_of({"client": ("2001:db8:1:2::5", 1)}) == OV.caller_of({"client": ("2001:db8:1:2:9::7", 1)})
    assert OV.caller_of({"client": ("2001:db8:1:3::5", 1)}) != OV.caller_of({"client": ("2001:db8:1:2::5", 1)})
    many = {OV.caller_of({"client": ("198.51.100.1", 1), "headers": [(b"authorization", f"Bearer {core.API_KEY_MARK}{i}".encode())]})
            for i in range(5)}
    assert len(many) == 1, "many keys were many callers"

    async def go():
        #  a flood of addresses: the last places are for those signed in
        app, gate = _held_app([])
        layer = OV.Overload(app)
        ts = [asyncio.create_task(_asked(layer, "POST" if i < 9 else "GET", who=f"198.51.100.{i}")) for i in range(64)]
        await _a_moment(0.05)
        assert layer.in_hand == layer.open == OV.OPEN_IN_HAND and layer.writing == OV.CALLER_WRITES
        mine = asyncio.create_task(_asked(layer, "POST", token=ann))
        await _a_moment(0.02)
        assert not mine.done() and layer.writing == OV.CALLER_WRITES + 1, "a person signed in waits behind a flood"
        gate.set()
        assert (await mine)[0] == 200 and {a[0] for a in await asyncio.gather(*ts)} == {200, 503}
        assert (layer.in_hand, layer.open, layer.writing, layer.open_writes) == (0, 0, 0, 0)

        #  a forged header: the address is the one the named proxy saw; from anyone else a header is not read
        seen = []

        async def keep(scope, receive, send):
            seen.append(OV.caller_of(scope))
        for peer, sent in (("192.0.2.2", "203.0.113.1, 198.51.100.7"), ("192.0.2.2", "203.0.113.2, 198.51.100.7"),
                           ("198.51.100.9", "203.0.113.3")):
            await ProxyHeadersMiddleware(keep, trusted_hosts="192.0.2.2")(
                {"type": "http", "scheme": "http", "client": (peer, 1), "headers": [(b"x-forwarded-for", sent.encode())]}, None, None)
        assert seen == ["address:198.51.100.7", "address:198.51.100.7", "address:198.51.100.9"]

        #  a sender whose body does not come gives its place up, and is worked in its turn when it has come
        come, work, done = asyncio.Event(), asyncio.Event(), []

        async def reads(scope, receive, send):
            while (await receive()).get("more_body"):
                pass
            done.append(scope["path"])
            await work.wait()
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})
        slow = OV.Overload(reads, in_hand=2, writes=1, body_wait=0.05)

        async def late():
            await come.wait()
            return {"type": "http.request", "body": b"x", "more_body": False}
        out = []

        async def send(m):
            out.append(m.get("status"))
        t = asyncio.create_task(slow({"type": "http", "method": "POST", "path": "/api/v1/slow", "client": ("198.51.100.1", 1),
                                      "headers": []}, late, send))
        await _a_moment(0.02)
        assert (slow.in_hand, slow.writing) == (1, 1)
        await _a_moment(0.1)
        assert (slow.in_hand, slow.writing) == (0, 0), "a sender that says nothing keeps its place"
        other = asyncio.create_task(_asked(slow, "POST", "/api/v1/other", who="198.51.100.2"))
        await _a_moment(0.02)
        come.set()
        await _a_moment(0.02)
        assert done == ["/api/v1/other"] and (slow.in_hand, slow.writing) == (2, 1), "worked past the changes at once"
        work.set()
        await asyncio.wait_for(asyncio.gather(t, other), 5)
        assert out[0] == 200 and done == ["/api/v1/other", "/api/v1/slow"] and (slow.in_hand, slow.writing, slow.open) == (0, 0, 0)
    asyncio.run(go())


def test_fu3443_no_way_round_the_withheld_figure_and_no_words_that_hold_the_platform():
    """Review 1: a bare figure after any word, a block, a quoted line, a number in words; what is recorded says counts only;
    and no text a person pastes takes the check more than a moment."""
    import time
    from agentic_core.ai import answer_figures as AF
    ask = "Estimate next year's sales."
    for answer, figure in (("Sales will be 127,350 next year.", "127,350"), ("Sales reach 127,350 next year.", "127,350"),
                           ("SALES: 127350 next year", "127350"),
                           ("Sales next year: 127.35k", "127.35"), ("```\nSales 2027: \u00a3127,350\n```", "127,350"),
                           ("> Sales next year: \u00a3127,350", "127,350"), ("Sales next year: \u00a3**127,350**", "127,350"),
                           ("Sales will reach one hundred and twenty-seven thousand next year.", "twenty-seven")):
        said, found = AF.check(answer, ask, (ask,))
        assert found and found["withheld"] and figure not in said, said
        assert set(found) == {"withheld", "marked", "said"} and "Estimate" not in json.dumps(found) and figure not in json.dumps(found)
    for answer in ("In two thousand and twenty-seven sales may rise.", "See ISO 9001 and form 1099 on sales.",
                   "```python\nsales = 127350\n```", "The van goes 12,000 miles; year 1 sales come first."):
        assert AF.check(answer, ask, (ask,)) == (answer, None), answer
    many = AF.Given("p", (" ".join(f"{i / 7:.2f}%" for i in range(4000)),))
    assert len(many._shares) <= 200, "each figure is held against every percentage pasted"
    for text in ("one hundred and " * 4000, "1 " * 15000, "1" * 30000, "1" + " " * 15000, " ".join(f"{i / 7:.2f}%" for i in range(4000))):
        t = time.process_time()
        AF.check("Sales will be \u00a35 and \u00a36. " + text, f"{ask} \u00a31 \u00a32 \u00a33 {text}", (ask,))
        assert time.process_time() - t < 10, ("this text holds the platform", text[:20])
