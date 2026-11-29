"""LANE-L W1803 (P5.9 clauses 3 and 1) - a wrong posting is answered by a second posting that names it, its reason and
who asked, and nothing posted is changed; and each entity has a financial profile whose every field reads "declared by
the Owner, not verified" with its date, or "not declared", beside its status read from the roster.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1803.py -q
The pages' half is components/enterprise/PostingReversal.test.tsx and EntityProfilePanel.test.tsx, run with vitest.
"""
import asyncio
import json
import os
import pathlib
import re
import uuid

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _accounts(client, monkeypatch, tag):
    """Sign-in on (this process only), four made-up accounts and their headers."""
    import agentic_core.auth.core as ac
    monkeypatch.setenv("AUTH_ENABLED", "true")
    names = {"own": f"w1803-own-{tag}", "two": f"w1803-two-{tag}", "adm": f"w1803-adm-{tag}", "rv": f"w1803-rv-{tag}"}
    roles = {"own": "user", "two": "user", "adm": "admin", "rv": ac.REVIEWER_ROLE}
    users = ac._load_users()
    for k, n in names.items():
        users[n] = {"user_id": n, "username": n, "hashed_password": ac._pwd_ctx.hash("pw12345678"), "role": roles[k],
                    "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
    ac._save_users(users)
    H = {}
    for k, n in names.items():
        t = client.post("/api/v1/auth/token", data={"username": n, "password": "pw12345678"})
        assert t.status_code == 200, (k, t.text[:200])
        H[k] = {"Authorization": "Bearer " + t.json()["access_token"]}
    return names, H


def _postings(path):
    return json.loads(path.read_text(encoding="utf-8")).get("postings") or []


def test_w1803_a_wrong_posting_is_answered_by_one_that_names_it_and_the_profile_says_what_was_declared_and_not_verified(
        client, monkeypatch):
    """W1803 (lane L). Held with sign-in on in this process only, made-up accounts and entities:
    L1 a wrong posting's reversal is asked by the entity's owner and held at Change Control (no threshold, nothing
       posted); a second person is answered as for no entity (404) and a reviewer refused (403); asked again after an
       administrator approves, ONE contra posting is made: debit and credit swapped, the same amount, naming the
       posting, the reason and who asked; the posting answered is byte-identical; the trial balance holds; a second
       reversal, a reversal of the reversal, an unknown id and an empty reason are refused, nothing posted;
    L2 a ledger whose postings carry no identifier (made before W760) is read as having none, and cannot be reversed;
    L3 the profile: each field "not declared" until declared, then "declared by the Owner, not verified" with its date;
       the status read from the roster (registered, simulated, and "not known" with the reason when it cannot be read);
       a bank detail, a password, a tax reference or an unknown field refused naming it, nothing written; the template
       said as a template, never as a legal registration; nothing called verified;
    L4 the hold's title is reserved at Change Control; the reverse route is a money act a reviewer is refused; the
       profile store is in the retention register."""
    from agentic_core.api import vsb as _vsb
    from agentic_core.economy import governance as gov
    from agentic_core.economy import living_vsbs as lv
    from agentic_core.economy import profiles as pf
    from agentic_core.economy.ledger import VirtualLedger
    from agentic_core.config import StoreUnavailable
    tag = uuid.uuid4().hex[:6]
    N, H = _accounts(client, monkeypatch, tag)
    ea, eb = f"vsb-w1803-a-{tag}", f"vsb-w1803-b-{tag}"
    _vsb._save_vsb({"vsb_id": ea, "name": f"W1803 made-up A {tag}", "owner_id": N["own"]})
    _vsb._save_vsb({"vsb_id": eb, "name": f"W1803 made-up B {tag}", "owner_id": N["own"]})

    #  L1 - the wrong posting, and its reversal held until an administrator decides
    led = VirtualLedger(ea)
    led.record("revenue", 1000.0, memo="w1803 a made-up intake, entered twice")
    led.record("costs", 200.0, memo="w1803 made-up costs")
    path = led.path
    wrong = next(p for p in _postings(path) if p["debit"] == "cash" and p["credit"] == "revenue")
    wrong_bytes = json.dumps(wrong, sort_keys=True)
    accounts_before = json.loads(path.read_text(encoding="utf-8"))["accounts"]
    n0 = len(_postings(path))
    every_before = [json.dumps(p, sort_keys=True) for p in _postings(path)]
    url = f"/api/v1/economy/{ea}/postings/{wrong['posting_id']}/reverse"
    body = {"reason": "w1803 the intake was entered twice"}
    assert client.post(url, headers=H["two"], json=body).status_code == 404, "a second person reached the entity"
    rv = client.post(url, headers=H["rv"], json=body)
    assert rv.status_code == 403, rv.text[:300]
    assert client.post(url, headers=H["own"], json={"reason": "  "}).status_code == 422
    assert client.post(url, headers=H["own"], json={**body, "amount": 5}).status_code == 422, "a body field beyond reason"
    h1 = client.post(url, headers=H["own"], json=body)
    assert h1.status_code == 200, h1.text[:300]
    h1 = h1.json()
    assert (h1["state"], h1["posted"], h1["posting_id"]) == ("held", False, wrong["posting_id"]), h1
    assert h1["hold"]["materiality_threshold_wst"] is None and h1["cca_id"], h1["hold"]
    assert len(_postings(path)) == n0, "a held reversal posted"
    again = client.post(url, headers=H["own"], json=body).json()
    assert again["state"] == "held" and again["cca_id"] == h1["cca_id"] and len(_postings(path)) == n0, again
    from agentic_core.api import change_control as cca
    rec = cca._load_change(h1["cca_id"])
    assert rec["title"] == gov.POSTING_REVERSAL_HOLD_TITLE_PREFIX + wrong["posting_id"], rec["title"]
    assert rec["posting_reversal_request"]["reason"] == body["reason"] == " ".join(body["reason"].split())
    assert rec["posting_reversal_request"]["requested_by"] == N["own"], rec["posting_reversal_request"]
    d = client.post(f"/api/v1/cca/{h1['cca_id']}/review", headers=H["adm"], json={
        "override_decision": "approved", "admin_decision_for_critical": True, "reviewer_notes": "w1803"})
    assert d.status_code == 200, d.text[:300]
    done = client.post(url, headers=H["own"], json={"reason": "w1803 said again on release"})
    assert done.status_code == 200, done.text[:300]
    done = done.json()
    assert (done["state"], done["posted"]) == ("reversed", True), done
    ps = _postings(path)
    assert len(ps) == n0 + 1, "not exactly one posting was made"
    contra = ps[-1]
    assert (contra["debit"], contra["credit"], contra["amount"]) == (wrong["credit"], wrong["debit"], wrong["amount"])
    assert (contra["reverses"], contra["reason"], contra["requested_by"], contra["source"]) == (
        wrong["posting_id"], body["reason"], N["own"], "reversal"), contra
    assert contra["posting_id"].startswith("pst-") and contra["posting_id"] != wrong["posting_id"]
    assert json.dumps(next(p for p in ps if p.get("posting_id") == wrong["posting_id"]), sort_keys=True) == wrong_bytes
    assert [json.dumps(p, sort_keys=True) for p in ps[:n0]] == every_before, "a posting already made was changed"
    tb = VirtualLedger(ea).trial_balance()
    assert tb["balanced"] and done["trial_balance"]["balanced"], tb
    after = json.loads(path.read_text(encoding="utf-8"))["accounts"]
    assert after["cash"] == round(accounts_before["cash"] - 1000.0, 2) and after["revenue"] == round(
        accounts_before["revenue"] - 1000.0, 2), (accounts_before, after)
    assert done["pots_said"] and "book of record" in done["pots_said"]
    for u2, why in ((url, "already reversed"), (f"/api/v1/economy/{ea}/postings/{contra['posting_id']}/reverse",
                                                "itself the reversal"),
                    (f"/api/v1/economy/{ea}/postings/pst-w1803nosuchone/reverse", "No posting")):
        r = client.post(u2, headers=H["own"], json=body)
        assert r.status_code in (404, 409) and why in r.json()["detail"], (u2, r.status_code, r.text[:300])
    assert len(_postings(path)) == n0 + 1, "a refused reversal posted"
    read = client.get(f"/api/v1/economy/ledger/{ea}", headers=H["own"]).json()["postings"]
    by = {p["posting_id"]: p for p in read["recent"]}
    assert by[wrong["posting_id"]]["reversed_by"] == contra["posting_id"] and not by[wrong["posting_id"]]["reversible"]
    assert by[contra["posting_id"]]["reverses"] == wrong["posting_id"] and not by[contra["posting_id"]]["reversible"]
    assert read["without_id"] == {"count": 0, "said": None}, read["without_id"]

    #  L2 - a ledger from before postings carried an identifier
    old = json.loads(path.read_text(encoding="utf-8"))
    old["vsb_id"] = eb
    old["postings"] = [{k: v for k, v in p.items() if k not in ("posting_id", "reverses", "reason", "requested_by")}
                       for p in old["postings"][:n0]]
    old_path = VirtualLedger(eb).path
    old_path.write_bytes(json.dumps(old, indent=2).encode("utf-8"))
    before = old_path.read_bytes()
    rd = client.get(f"/api/v1/economy/ledger/{eb}", headers=H["own"]).json()["postings"]
    assert rd["without_id"]["count"] == n0 and VirtualLedger.NO_ID_SAID in rd["without_id"]["said"], rd["without_id"]
    assert rd["recent"] == [] and rd["with_id"] == 0
    r = client.post(f"/api/v1/economy/{eb}/postings/{wrong['posting_id']}/reverse", headers=H["own"], json=body)
    assert r.status_code == 404 and "cannot be named" in r.json()["detail"], r.text[:300]
    assert old_path.read_bytes() == before, "a ledger with no identifiers was written"

    #  L3 - the profile
    purl = f"/api/v1/economy/{ea}/profile"
    p0 = client.get(purl, headers=H["own"]).json()
    assert set(p0["fields"]) == set(pf.FIELDS) | {pf.NOTE_FIELD}
    assert all(f == {"value": None, "said": pf.NOT_DECLARED} for f in p0["fields"].values()), p0["fields"]
    assert p0["economic_form"]["said"] == pf.FORM_SAID and "not a legal registration" in pf.FORM_SAID
    assert client.get(purl, headers=H["two"]).status_code == 404, "a second person read the profile"
    for bad in ({"bank_account": "x"}, {"sort_code": "x"}, {"tax_reference": "x"}, {"password": "x"}, {"iban": "x"},
                {"colour": "x"}, {"legal_form": 5}, {"legal_form": "x" * 301}, {}):
        r = client.put(purl, headers=H["own"], json=bad)
        assert r.status_code == 422, (bad, r.status_code, r.text[:200])
        if bad and list(bad)[0] in ("bank_account", "sort_code", "tax_reference", "password", "iban", "colour"):
            assert r.json()["detail"]["field"] == list(bad)[0], r.text[:200]
    assert not pf._path(ea).exists(), "a refused declaration was written"
    p1 = client.put(purl, headers=H["own"], json={"legal_form": "a made-up partnership, as declared (W1803)",
                                                  "declared_note": "a made-up figure of 120 GBP, as typed"})
    assert p1.status_code == 200, p1.text[:300]
    f = p1.json()["fields"]
    assert (f["legal_form"]["said"], f["legal_form"]["declared_by"]) == (pf.DECLARED, N["own"])
    assert STAMP.match(f["legal_form"]["declared_at"]) and f["jurisdiction"] == {"value": None, "said": pf.NOT_DECLARED}
    assert f["declared_note"]["value"] == "a made-up figure of 120 GBP, as typed", "a declared note was not kept as typed"
    back = client.put(purl, headers=H["own"], json={"declared_note": None}).json()["fields"]
    assert back["declared_note"]["said"] == pf.NOT_DECLARED and back["legal_form"]["said"] == pf.DECLARED
    text = json.dumps(client.get(purl, headers=H["own"]).json())
    assert not re.search(r"(?<!not )verified", text), "a profile reads as verified"
    for word in ("incorporated", "a registered company", "compliant"):
        assert word not in text.lower(), word
    with monkeypatch.context() as m:
        m.setattr(lv, "_load", lambda: {ea: {"vsb_id": ea, "entity_type": "cooperative"}})
        s = client.get(purl, headers=H["own"]).json()
        assert s["status"]["status"] == "registered" and s["economic_form"]["entity_type"] == "cooperative", s["status"]
        assert s["economic_form"]["said"] == pf.FORM_SAID and s["economic_form"]["read_from"]
        m.setattr(lv, "_load", lambda: {})
        assert client.get(purl, headers=H["own"]).json()["status"]["status"] == "simulated"

        def _unreadable():
            raise StoreUnavailable("living_vsbs.json", "w1803 a planted unreadable roster")
        m.setattr(lv, "_load", _unreadable)
        s = client.get(purl, headers=H["own"]).json()["status"]
        assert s["status"] == "not known" and "could not be read" in s["basis"] and "StoreUnavailable" in s["basis"], s

    #  L4 - the title reserved, the money act refused to a reviewer, the store in the retention register
    sub = client.post("/api/v1/cca/submit", headers=H["adm"], json={
        "title": gov.POSTING_REVERSAL_HOLD_TITLE_PREFIX + "pst-w1803", "description": "w1803", "change_type": "config_minor"})
    assert sub.status_code == 422 and "[economy] posting reversal" in sub.json()["detail"], sub.text[:300]
    from agentic_core.auth import core as ac
    assert ("POST", "/api/v1/economy/{vsb_id}/postings/{posting_id}/reverse") in ac._REVIEWER_REFUSED_AT
    from agentic_core import retention as rt
    assert "computed:agentic_core/economy/profiles.py:_path" in {e["store"] for e in rt.load_register()["stores"]}
    assert gov._source_class(gov.POSTING_REVERSAL_SOURCE_PREFIX + "x") == "posting_reversal"
