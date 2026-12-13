"""G15 (merged round: SC06 W2310 + W2311, SC07 W2312 + W2313, SC10 W2318 + W2319; P10.11-P10.13, P10.20, FU-2667 and
FU-2246). Science 2: the enquiry assistant, the Science Hub's tabs, review runs, run manifests and envelopes, and
systematic reviews. One guard per absorbed brief (test_w<id>_), each driving its ACCEPT clauses.

Made-up people, made-up records and stand-in adapters only: nothing leaves the machine (every search goes through
search.run with adapters handed in, the one egress gate never reached). The hazard screen reads the suite's TEST-ONLY
placeholder pattern file (conftest), and each guard that holds it shut sets the product's own state (no pin): it FAILS
CLOSED. Sign-in is turned on by monkeypatch in a test's own process; the switches are never written. No AI approves,
screens, extracts or appraises: every decision here is a made-up person's."""
from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import re
import sys
import types
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core.science import appraisal, enquiry, evidence, hazard, review, runs, search, verify  # noqa: E402

A, B, C = "g15-acct-a", "g15-acct-b", "g15-acct-c"


@pytest.fixture(scope="module")
def client():
    """The app with its heartbeat stopped (nothing scheduled runs beside a guard)."""
    import asyncio
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


@pytest.fixture(autouse=True)
def _own_store(monkeypatch, tmp_path):
    """Each test's own Science store (the evidence files), so nothing is left in the shared data root."""
    store = tmp_path / "g15_science"
    monkeypatch.setattr(evidence, "_path", lambda key: store / f"{key}.json")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    yield


def _closed(mp):
    """The product as shipped: no pin recorded, so the screen is held (fails closed). Always given a monkeypatch
    context, so the suite's own placeholder is back the moment the block ends (never left for a later test)."""
    def no_pin():
        raise hazard.NotConfigured(hazard.WHY_NO_PIN)
    mp.setattr(hazard, "pinned", no_pin)


def _adapter(records_for, name="madeup"):
    calls = []

    def search_fn(plan, *, user=None, principal=None, priority="interactive"):
        calls.append(plan["query"])
        recs = records_for(plan["query"])
        return {"state": "searched", "said": f"searched; {len(recs)} found", "records": copy.deepcopy(recs),
                "total_offered": len(recs)}
    return types.SimpleNamespace(search=search_fn, calls=calls, name=name)


def _rec(doi, title, year="2021-03-01", by="madeupprov", abstract=None, status=None):
    src = {"ids": {"doi": doi}, "provider": by, "title": {"value": title, "said_by": by},
           "venue": {"value": "A Made-Up Venue", "said_by": by},
           "dates": {"published_print": {"value": year, "said_by": by}}, "rights": {"said_by": by},
           "status": status or {"state": "none_known", "said_by": by, "checked_at": "2026-12-10"}}
    return {"source": src, "abstract": ({"value": abstract, "said_by": by} if abstract else None)}


def _lookup(table):
    """A stand-in identity lookup (never the network): a DOI in TABLE resolves to its record."""
    def look(ref):
        r = table.get(ref.get("doi"))
        return {"state": "searched", "said": "searched (stand-in)", "records": [r] if r else []}
    return look


def _three():
    recs = [_rec(f"10.5555/made-up.g15.{i}", f"A made-up study number {i}", abstract=f"In {i} made-up cases the "
                 f"rate rose by 12 percent.") for i in range(30)]
    return [_adapter(lambda q, k=k: recs[k::3], name=n) for k, n in enumerate(("crossref", "europepmc", "third"))]


# ══ W2310 (SC06; P10.11 clauses 1-4) ═══════════════════════════════════════════════════════════════════════════════
def test_w2310_the_enquiry_modes_differ_in_what_runs_record_each_stage_and_withhold_what_cites_no_held_span(
        monkeypatch):
    """L1 the three modes on fixture adapters produce different stage records and limits (providers asked, records cut
       to the mode's cap, the levels computed); L2 a quick answer never shows E, a deep one computes C and G too;
    L3 a native synthesis shows only sentences citing a held span; a sentence citing none, or whose number the span
       contradicts (deep: level E), is WITHHELD and listed; L4 on the floor (or with no drafter) there is no synthesis:
       "no synthesis on this machine" and the abstracts' own words; an outside model's draft is not shown;
    L5 review, dossier, monitoring and computational are routed and say so; L6 the screen FAILS CLOSED: held, nothing
       sent, nothing kept; L7 an enquiry is its owner's: another account's id reads as unknown."""
    ads = _three()
    table = {f"10.5555/made-up.g15.{i}": _rec(f"10.5555/made-up.g15.{i}", f"A made-up study number {i}")
             for i in range(30)}
    names = ("crossref", "europepmc", "third")
    got = {}
    for mode in ("quick", "standard", "deep"):
        got[mode] = enquiry.run(None, None, f"made-up g15 question {mode}", mode, terms=[f"made-up g15 {mode}"],
                                adapters=dict(zip(names, ads)), lookup=_lookup(table))
        assert got[mode]["state"] == "answered" and [s["stage"] for s in got[mode]["stages"]] == list(enquiry.STAGES)
        for s in got[mode]["stages"]:
            assert set(s) == {"stage", "started_at", "ended_at", "outcome", "counts"}, s
    plan = {m: next(s for s in got[m]["stages"] if s["stage"] == "plan")["counts"] for m in got}
    assert [plan[m]["providers"] for m in ("quick", "standard", "deep")] == [1, 2, 3], plan
    assert [plan[m]["records_at_most"] for m in ("quick", "standard", "deep")] == [20, 100, 300]
    read = {m: next(s for s in got[m]["stages"] if s["stage"] == "read")["counts"] for m in got}
    assert read["quick"]["records"] == 10 and read["standard"]["records"] == 20 and read["deep"]["records"] == 30
    assert read["quick"]["abstracts_read"] == 0 and read["standard"]["abstracts_read"] == 20, read
    assert "no provider here offers a citation lookup" in read["deep"]["citation_hop"]
    lv = {m: {lev["level"] for r in got[m]["answer"]["verified"] for lev in r["levels"]} for m in got}
    assert lv["quick"] == {"A", "G"} and lv["standard"] == {"A", "B", "G"} and lv["deep"] >= {"A", "B", "C", "G"}, lv
    assert all("E" not in {x["level"] for x in r["levels"]} for r in got["quick"]["answer"]["verified"])
    assert enquiry.limits()["modes"]["quick"]["records"] == 20

    #  L3 - the synthesis: a sentence citing no held span, and one the span's number contradicts, are withheld
    def native(sentences):
        def draft(question, spans):
            sid = spans[0]["span_id"]
            return {"text": sentences.format(sid=sid), "served_by": "native-made-up", "floor": False,
                    "is_external": False}
        return draft
    d = enquiry.run(None, None, "made-up g15 synthesis", "deep", terms=["made-up g15 synth"],
                    adapters=dict(zip(names, ads)), lookup=_lookup(table),
                    drafter=native("The rate rose by 12 percent [{sid}]. A claim with no source at all. "
                                   "The rate rose by 40 percent [{sid}]."))
    syn = d["answer"]["synthesis"]
    assert syn["state"] == "drafted" and [s["sentence"].split(" [")[0] for s in syn["sentences"]] == [
        "The rate rose by 12 percent"], syn
    why = {w["sentence"]: w["why"] for w in syn["withheld"]}
    assert why["A claim with no source at all."] == "it cites no held span", why
    assert any("40 percent" in s for s in why), why
    kept = enquiry.get(None, evidence.ANY, d["id"])
    assert kept["answer"]["synthesis"]["withheld"] == syn["withheld"]

    #  L4 - the floor, no drafter, an outside model
    f = enquiry.run(None, None, "made-up g15 floor", "standard", terms=["made-up g15 floor"],
                    adapters=dict(zip(names, ads)), lookup=_lookup(table),
                    drafter=lambda q, s: {"text": "x [spn-0000000000000000].", "served_by": "native-floor",
                                          "floor": True})
    assert f["answer"]["synthesis"]["said"] == enquiry.NO_SYNTHESIS and not f["answer"]["synthesis"]["sentences"]
    assert any(r["abstract"] and "made-up cases" in r["abstract"] for r in f["answer"]["verified"])
    n = enquiry.run(None, None, "made-up g15 none", "quick", terms=["made-up g15 none"],
                    adapters=dict(zip(names, ads)), lookup=_lookup(table))
    assert n["answer"]["synthesis"]["said"] == enquiry.NO_SYNTHESIS
    ext = enquiry.run(None, None, "made-up g15 ext", "deep", terms=["made-up g15 ext"],
                      adapters=dict(zip(names, ads)), lookup=_lookup(table),
                      drafter=lambda q, s: {"text": "x", "served_by": "an-outside-model", "floor": False,
                                            "is_external": True})
    assert ext["answer"]["synthesis"]["state"] == "not_native" and not ext["answer"]["synthesis"]["sentences"]

    #  L5 - routed
    for m in enquiry.ROUTED:
        r = enquiry.run(None, None, "made-up", m)
        assert r["state"] == "routed" and "not an enquiry mode" in r["said"], r

    #  L6 - fails closed
    before = json.dumps(evidence.read(None), sort_keys=True)
    calls = [len(a.calls) for a in ads]
    with monkeypatch.context() as mp:
        _closed(mp)
        h = enquiry.run(None, None, "made-up g15 held", "deep", terms=["made-up g15 held"],
                        adapters=dict(zip(names, ads)), lookup=_lookup(table))
    assert (h["state"], h["said"], h["sent"], h["kept"]) == ("held", hazard.NOT_CONFIGURED, False, False)
    assert [len(a.calls) for a in ads] == calls and json.dumps(evidence.read(None), sort_keys=True) == before

    #  L7 - its owner's only
    with pytest.raises(evidence.Unknown):
        enquiry.get(A, evidence.ANY, d["id"])



def test_w2310_review1_an_uncited_sentence_on_its_own_line_or_run_on_is_withheld():
    """review 1 (G15): a sentence citing no held span is withheld however it is separated from a cited one: by a line
    break, or run on after a full stop with no space (before, both were shown inside the cited sentence)."""
    table = {f"10.5555/made-up.g15.{i}": _rec(f"10.5555/made-up.g15.{i}", f"A made-up study number {i}")
             for i in range(30)}
    names = ("crossref", "europepmc", "third")
    for k, joint in enumerate(("\n", ".", "\r\n- ")):
        ads = _three()
        def draft(question, spans, joint=joint):
            return {"text": f"Bleach is a made-up cure{joint}The rate rose by 12 percent [{spans[0]['span_id']}].",
                    "served_by": "native-made-up", "floor": False, "is_external": False}
        d = enquiry.run(None, None, f"made-up g15 run-on {k}", "deep", terms=[f"made-up g15 runon {k}"],
                        adapters=dict(zip(names, ads)), lookup=_lookup(table), drafter=draft)
        syn = d["answer"]["synthesis"]
        assert syn["state"] == "drafted", syn
        assert [x["sentence"].split(" [")[0].lstrip("- ") for x in syn["sentences"]] == ["The rate rose by 12 percent"], \
            (joint, syn)
        assert all("Bleach" not in x["sentence"] for x in syn["sentences"])
        assert [w["why"] for w in syn["withheld"] if "Bleach" in w["sentence"]] == ["it cites no held span"], syn


def test_w2310_review1_the_synthesis_call_is_kept_on_the_platform(monkeypatch):
    """review 1 (G15): only a native draft is shown, so the API's drafter keeps its model call on the platform: inside
    it, the data-class preflight sends nothing to any outside provider (the question and the held spans never leave
    only to be discarded)."""
    import asyncio
    from agentic_core.ai import data_class
    from agentic_core.api import science as api
    seen = []

    async def fake_ai_text(prompt, agent, **kw):
        seen.append(data_class.preflight("an-outside-provider"))
        return "The rate rose [spn-0123456789abcdef].", {"served_by": "native-made-up", "is_external": False}
    monkeypatch.setattr(api, "ai_text", fake_ai_text)

    async def go():
        loop = asyncio.get_running_loop()
        draft = api._g15_drafter(loop, None)
        return await asyncio.to_thread(draft, "a made-up question", [{"span_id": "spn-0123456789abcdef",
                                                                      "text": "the rate rose"}])
    got = asyncio.run(go())
    assert got["served_by"] == "native-made-up" and seen and seen[0]["send"] is False, seen
    assert api.G15_SYNTHESIS_KEPT in seen[0]["why"], seen

# ══ W2311 (SC06; P10.11 clauses 5-6, FU-2667, FU-2246) ═════════════════════════════════════════════════════════════
def test_w2311_the_hub_has_six_tabs_held_where_held_verify_withholds_and_explore_shows_the_instrument_page(
        client, monkeypatch):
    """L1 ScienceHub.tsx keeps CRLF, offers Discover, Review, Investigate, Explore, Manage and Verify, and the four tools
       under Investigate; no Science page or card calls a draft "rigorous" (FU-2246);
    L2 Discover and Verify are behind H46, Review behind H48 (the register's rows, and the routes' literal checks);
    L3 Verify (P10.9 on what is pasted): a planted invented DOI is withheld from the text and listed, a planted wrong
       year reads "mismatch: year"; the screen FAILS CLOSED first (503, nothing looked up);
    L4 FU-2667: the Explore page reads explore_view through a read-only route whose path names no instrument; it shows
       the not-cleared sentence and the rejected and refused rows, never a refused figure."""
    from agentic_core.science import instruments as I
    hub = (ROOT / "apps/workstation-superapp/src/pages/domains/ScienceHub.tsx").read_bytes()
    assert b"\r\n" in hub and hub.count(b"\r\n") == hub.count(b"\n"), "ScienceHub.tsx lost its CRLF"
    text = hub.decode("utf-8")
    for tab in ("'Discover'", "'Review'", "'Investigate'", "'Explore'", "'Manage'", "'Verify'"):
        assert tab in text, tab
    for comp in ("ScienceDiscover", "ScienceReview", "ScienceExplore", "ScienceVerify", "ScienceRuns"):
        assert f"<{comp} />" in text and (ROOT / f"apps/workstation-superapp/src/components/science/{comp}.tsx").exists()
    reg = (ROOT / "apps/workstation-superapp/src/lib/toolRegistry.ts").read_text(encoding="utf-8")
    assert "rigorous" not in text and "rigorous" not in reg.split("'/science'", 1)[-1].split("route:", 1)[0]
    assert "No study is run or checked" in text and "No study is run or checked" in reg

    #  L2 - the holds
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]}
    h48 = next(r for r in rows.values() if r["what"].startswith("Science review runs"))
    assert h48["built"] is True and h48["opens_for_review_accounts"] is True and h48["released_on"] is None
    api = (ROOT / "agentic_core/api/science.py").read_text(encoding="utf-8")
    assert 'holds.is_open("H46", u)' in api and f'holds.is_open("{h48["id"]}", u)' in api
    for route in ("@router.get(\"/enquiry/modes\")", "@router.post(\"/enquiry\")", "@router.post(\"/verify\")"):
        body = api.split(route, 1)[1].split("@router.", 1)[0]
        assert '_g15_hold("H46", user)' in body, route
    for route in ("@router.get(\"/reviews\")", "@router.post(\"/reviews\")", "@router.get(\"/reviews/{review_id}\")",
                  "@router.post(\"/reviews/{review_id}/actions\")",
                  "@router.get(\"/reviews/{review_id}/deliverables/{number}\")"):
        body = api.split(route, 1)[1].split("@router.", 1)[0]
        assert f'_g15_hold("{h48["id"]}", user)' in body, route

    #  L3 - Verify
    good = _rec("10.5555/made-up.g15.real", "A made-up real title", year="2020-01-01")
    monkeypatch.setattr(verify, "_crossref_lookup", _lookup({"10.5555/made-up.g15.real": good}))
    pasted = ("As shown (doi:10.5555/made-up.g15.invented) and again 10.5555/made-up.g15.invented. "
              "See 10.5555/made-up.g15.real.")
    r = client.post("/api/v1/science/verify", json={"text": pasted, "references": [
        {"doi": "10.5555/made-up.g15.real", "title": "A made-up real title", "year": "2019"}]})
    assert r.status_code == 200, r.text
    v = r.json()
    words = {x["reference"].get("doi"): x["words"] for x in v["references"]}
    assert any(w.startswith("identity did not resolve") for w in words["10.5555/made-up.g15.invented"])
    assert any("mismatch: year" in w for w in words["10.5555/made-up.g15.real"]), words
    assert "10.5555/made-up.g15.invented" not in v["text"]["text"] and v["text"]["withheld"][0]["times"] == 2
    assert "verified" not in json.dumps(words).lower().replace("unverified", "")
    calls = []
    monkeypatch.setattr(verify, "_crossref_lookup", lambda ref: calls.append(ref) or {"state": "searched",
                                                                                      "records": []})
    with monkeypatch.context() as mp:
        _closed(mp)
        r = client.post("/api/v1/science/verify", json={"text": pasted})
    assert r.status_code == 503 and r.json()["detail"] == hazard.NOT_CONFIGURED and calls == []

    #  L4 - FU-2667
    e = client.get("/api/v1/science/instruments/explore")
    assert e.status_code == 200
    cus = next(x for x in e.json()["instruments"] if x["instrument"] == "CUS")
    #  G33 (W2325, W2326; on purpose): the increments are built and held behind Gate 4, and the record says so
    assert cus["status"] == I.STATUS_BUILT_HELD and cus["cleared"] is False
    assert cus["rejected_and_refused"] == I.explore_view("CUS")["rejected_and_refused"] and cus["rejected_and_refused"]
    for fig in I.figures_refused("CUS"):
        assert fig not in e.text and fig.lower() not in e.text.lower()
    assert I.routes_naming("CUS") == [] and I.surface_census("CUS") == []
    page = (ROOT / "apps/workstation-superapp/src/components/science/ScienceExplore.tsx").read_text(encoding="utf-8")
    assert "/api/v1/science/instruments/explore" in page and "rejected_and_refused" in page


def test_w2311_review_access_opens_discover_and_review_and_a_plain_account_reads_the_held_sentence(
        client, monkeypatch, tmp_path):
    """HS-1 and HS-2 (P10.11 cl 6, P10.12 cl 8): with sign-in on, a plain account is answered 423 with the hold's
    sentence on Discover's, Verify's and Review's routes and nothing runs; the Owner's review account reaches them."""
    from agentic_core import holds
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    users = tmp_path / "g15_users.json"
    monkeypatch.setattr(core, "_USER_STORE", users)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"g15 a made-up password {run}"
    who = {"plain": f"g15-plain-{run}", "rev": f"g15-rev-{run}", "rev2": f"g15-revtwo-{run}"}
    doc = {"admin": {"user_id": f"g15-admin-{run}", "username": "admin", "role": "admin",
                     "hashed_password": core._pwd_ctx.hash(f"g15 the admin's {run}"),
                     "created_at": "2026-12-01T00:00:00Z", "api_keys": []}}
    for k, n in who.items():
        u = {"user_id": f"{n}-id", "username": n, "role": "user", "hashed_password": core._pwd_ctx.hash(pw),
             "created_at": "2026-12-01T00:00:00Z", "api_keys": []}
        if k in ("rev", "rev2"):
            u.update(account_kind="owner-review", review_made_by=core.REVIEW_MADE_BY, review_mode="adult")
        doc[n] = u
    users.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    H = {}
    for k, n in who.items():
        t = client.post("/api/v1/auth/token", data={"username": n, "password": pw})
        assert t.status_code == 200, t.text[:200]
        H[k] = {"Authorization": f"Bearer {t.json()['access_token']}"}
    from agentic_core.auth import review_accounts
    monkeypatch.setattr(review_accounts, "record_use", lambda *a, **k: None)
    ads = _three()
    monkeypatch.setattr(search, "_adapters", lambda: dict(zip(("crossref", "europepmc", "third"), ads)))
    for method, url, body in (("get", "/api/v1/science/enquiry/modes", None),
                              ("post", "/api/v1/science/enquiry", {"question": "made-up g15", "mode": "quick"}),
                              ("post", "/api/v1/science/verify", {"text": "10.5555/made-up.g15.x"}),
                              ("get", "/api/v1/science/reviews", None),
                              ("post", "/api/v1/science/reviews", {"protocol": {}})):
        r = getattr(client, method)(url, headers=H["plain"], **({"json": body} if body is not None else {}))
        assert r.status_code == 423 and r.json()["detail"] == holds.HELD_TEXT, (url, r.status_code, r.text[:200])
    assert all(a.calls == [] for a in ads)
    assert client.get("/api/v1/science/enquiry/modes", headers=H["rev"]).status_code == 200
    r = client.get("/api/v1/science/reviews", headers=H["rev"])
    assert r.status_code == 200 and r.json()["reviews"] == [], r.text[:300]
    q = client.post("/api/v1/science/enquiry", headers=H["rev"], json={"question": "made-up g15 rev", "mode": "quick",
                                                                      "terms": ["made-up g15 rev"]})
    assert q.status_code == 200 and q.json()["state"] == "answered", q.text[:300]
    #  another account's enquiry id reads exactly as one that names nothing
    assert client.get(f"/api/v1/science/enquiry/{q.json()['id']}", headers=H["rev"]).status_code == 200
    other = client.get(f"/api/v1/science/enquiry/{q.json()['id']}", headers=H["rev2"])
    none = client.get("/api/v1/science/enquiry/enq-0000000000000000", headers=H["rev2"])
    assert other.status_code == none.status_code == 404 and other.json() == none.json(), (other.text, none.text)
    made = client.post("/api/v1/science/reviews", headers=H["rev"], json={"protocol": _protocol()})
    assert made.status_code == 200, made.text[:300]
    mine = client.get(f"/api/v1/science/reviews/{made.json()['id']}", headers=H["rev"])
    assert mine.status_code == 200 and mine.json()["label"] == "narrative review"
    theirs = client.get(f"/api/v1/science/reviews/{made.json()['id']}", headers=H["rev2"])
    nobody = client.get("/api/v1/science/reviews/rev-0000000000000000", headers=H["rev2"])
    assert theirs.status_code == nobody.status_code == 404 and theirs.json() == nobody.json()
    act = client.post(f"/api/v1/science/reviews/{made.json()['id']}/actions", headers=H["rev2"],
                      json={"action": "start"})
    assert act.status_code == 404


# ══ W2312 (SC07; P10.12 clauses 1-3, 8) ════════════════════════════════════════════════════════════════════════════
def _protocol(methodology="narrative", **over):
    p = {"question": "Does a made-up g15 intervention change a made-up outcome?", "frame": "PICO",
         "frame_fields": {"population": "made-up adults", "intervention": "a made-up course"},
         "criteria": {"include": ["made-up adults"], "exclude": ["made-up children"]},
         "providers": ["madeup"], "methodology": methodology, "terms": ["made-up g15 review"],
         "extraction_template": [{"name": "effect", "type": "number"}, {"name": "variance", "type": "number"},
                                 {"name": "setting", "type": "text"}],
         "reason_codes": ["wrong_population", "wrong_design"]}
    p.update(over)
    return p


def _started(owner=None, methodology="narrative", n=4, screeners=()):
    recs = [_rec(f"10.5555/made-up.g15.rev{i}", f"A made-up reviewed study {i}") for i in range(n)]
    ad = _adapter(lambda q: recs)
    r = review.create(owner, None, _protocol(methodology), review.person(owner))
    for s in screeners:
        review.name_screener(owner, r["id"], s, review.person(owner))
    review.start(owner, r["id"], review.person(owner))
    review.run_search({"user_id": owner} if owner else None, owner, r["id"], review.person(owner),
                      adapters={"madeup": ad})
    v = review._latest(review._find(evidence.read(owner), r["id"], owner))
    return r["id"], sorted(v["records"]), ad


def test_w2312_a_review_protocol_is_frozen_by_digest_and_screening_is_a_persons_decision_bound_to_it(monkeypatch):
    """L1 the protocol (the person's frame, criteria, providers, window, methodology) is frozen by its digest when the run
       starts; a change after that is a NEW version and the frozen one stays byte for byte;
    L2 the search is P10.7's, attached whole (its retrieval record), through stand-in adapters only;
    L3 a screening decision is a person's: include / exclude / unsure, an exclusion with the protocol's reason code,
       bound to the protocol digest; a decision bound to another digest does not count;
    L4 a model's suggestion is kept as one, never counts as a screening, and is applied only by a person (refused for a
       model or for nobody); L5 the protocol's words pass the screen first: held (fails closed), nothing kept;
    L6 another account reaches none of it, unless the owner names it a screener."""
    monkeypatch.setenv("AUTH_ENABLED", "true")
    rid, recs, ad = _started(A)
    doc = evidence.read(A)
    r = doc["reviews"][rid]
    v1 = r["versions"][0]
    assert v1["protocol_digest"] == review.digest(v1["protocol"]) and v1["started_at"]
    assert v1["protocol"]["frame"] == "PICO" and v1["protocol"]["methodology"] == "narrative"
    assert len(v1["retrievals"]) == 1 and v1["retrievals"][0]["id"].startswith("ret-") and len(recs) == 4
    assert ad.calls == ["made-up g15 review"]
    frozen = json.dumps(v1, sort_keys=True)
    review.revise_protocol(A, rid, _protocol(terms=["made-up g15 changed"]), review.person(A))
    r = evidence.read(A)["reviews"][rid]
    assert len(r["versions"]) == 2 and json.dumps(r["versions"][0], sort_keys=True) == frozen
    assert r["versions"][1]["protocol_digest"] is None and r["versions"][1]["made_from"]["version"] == 1
    with pytest.raises(review.Refused):
        review.screen(A, rid, recs[0], "include", review.person(A))            # v2 not started

    rid, recs, _ = _started(A)
    with pytest.raises(review.Refused, match="reason codes"):
        review.screen(A, rid, recs[0], "exclude", review.person(A))
    e = review.screen(A, rid, recs[0], "exclude", review.person(A), "wrong_population")["recorded"]
    v = review._latest(evidence.read(A)["reviews"][rid])
    assert e["protocol_digest"] == v["protocol_digest"] and e["kind"] == "person" and e["account"] == A
    assert review.final(v, recs[0]) == {"decision": "exclude", "reason_code": "wrong_population", "how": "one screener"}

    def planted(d):                                       # a decision bound to another digest does not count
        d["reviews"][rid]["versions"][-1]["screening"][recs[1]] = [dict(e, protocol_digest="0" * 64,
                                                                         decision="include")]
    evidence.mutate(A, planted)
    assert review.final(review._latest(evidence.read(A)["reviews"][rid]), recs[1])["decision"] is None

    #  L4 - a model's suggestion
    s = review.suggest(A, rid, recs[2], "include", review.model("made-up-model"))
    assert s["by"] == "model" and "not a screening" in s["said"]
    assert review.final(review._latest(evidence.read(A)["reviews"][rid]), recs[2])["decision"] is None
    for by in (review.model("made-up-model"), None, {"kind": "agent"}):
        with pytest.raises(review.Refused, match="person"):
            review.apply_suggestion(A, rid, s["id"], by)
    with pytest.raises(review.Refused):
        review.suggest(A, rid, recs[2], "include", review.person(A))
    got = review.apply_suggestion(A, rid, s["id"], review.person(A))["recorded"]
    assert got["from_suggestion"] == s["id"] and got["account"] == A
    #  a model asked twice is never two reviewers
    review.suggest(A, rid, recs[3], "include", review.model("made-up-model"))
    review.suggest(A, rid, recs[3], "include", review.model("made-up-model"))
    assert review._latest_by_account(review._latest(evidence.read(A)["reviews"][rid]), recs[3]) == {}

    #  L5 - fails closed
    before = json.dumps(evidence.read(A), sort_keys=True)
    with monkeypatch.context() as mp:
        _closed(mp)
        with pytest.raises(review.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            review.create(A, None, _protocol(), review.person(A))
    assert json.dumps(evidence.read(A), sort_keys=True) == before

    #  L6 - isolation
    with pytest.raises(evidence.Unknown):
        review.locate(B, rid)
    with pytest.raises(evidence.Unknown):
        review.view(B, rid, review.person(B))


def test_w2312_isolation_holds_across_owners_and_a_named_screener_reaches_only_the_review_it_was_named_on(
        monkeypatch, tmp_path):
    """Isolation per owner and entity: B reaches A's review only once A names B a screener, and then that review only;
    C, never named, is answered as for an id that names nothing; a review made in an entity's scope is read in it."""
    store = tmp_path / "g15_iso"
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setattr(evidence, "_path", lambda key: store / f"{key}.json")
    r1, recs1, _ = _started(A)
    r2, _recs2, _ = _started(A)
    with pytest.raises(evidence.Unknown):
        review.locate(B, r1)
    with pytest.raises(evidence.Unknown):
        review.screen(A, r1, recs1[0], "include", review.person(B))
    review.name_screener(A, r1, B, review.person(A))
    assert review.locate(B, r1) == A
    review.screen(A, r1, recs1[0], "include", review.person(B))
    with pytest.raises(evidence.Unknown):
        review.locate(B, r2)
    with pytest.raises(evidence.Unknown):
        review.locate(C, r1)
    with pytest.raises(evidence.Unknown):
        review.revise_protocol(A, r1, _protocol(), review.person(B))       # a screener does not own the protocol
    assert [x["id"] for x in review.list_reviews(A, None)] and review.list_reviews(B, None) == []
    #  erasure (the hook table's row): B's account id leaves A's review, B's decision is kept
    n_before = len(review._latest(evidence.read(A)["reviews"][r1])["screening"][recs1[0]])
    assert review.erase_hook("b", {"user_id": B}) >= 2
    after = json.dumps(evidence.read(A)["reviews"][r1])
    assert B not in after and review.ERASED in after
    assert len(review._latest(evidence.read(A)["reviews"][r1])["screening"][recs1[0]]) == n_before
    from agentic_core.auth import erase_person
    assert erase_person.HOOKS["science_reviews"][2] == "agentic_core.science.review:erase_hook"


# ══ W2313 (SC07; P10.12 clauses 4-7) ═══════════════════════════════════════════════════════════════════════════════
def _span(owner, sid, text):
    def keep(d):
        d["sources"][sid]["rights"]["full_text_may_be_stored"] = True
    evidence.mutate(owner, keep)
    return evidence.add_span(owner, None, sid, {"kind": "full_text", "section": "results"}, text,
                             "entered_by_person")["id"]


def test_w2313_extraction_carries_spans_or_not_reported_flow_counts_equal_the_records_and_the_deliverable_says_what_it_is(
        client, monkeypatch):
    """L1 an extracted value carries its span and the quoted words (checked in the span's held text; a number must be
       in the quote), or is null with "not reported"; a value with no span is refused;
    L2 the flow counts are computed only from the persisted records, in the PRISMA 2020 structure, labelled "counts
       from this run's records"; a planted count edit in a kept deliverable is refused when it is read;
    L3 the deliverable's sections are the 22 items, one not applicable to the methodology said so; its label is the
       methodology's (narrative, scoping, rapid), never "systematic"; export says P10.23 is not built;
    L4 the synthesis: each statement linked to claims, agreement and contradiction as their links say;
    L5 the deliverables route never composes a review: the type is refused there."""
    from agentic_core.science import claims
    monkeypatch.setenv("AUTH_ENABLED", "true")
    rid, recs, _ = _started(A, "scoping", n=5)
    by = review.person(A)
    sp = _span(A, recs[0], "In the made-up trial the mean difference was 0.42 with a variance of 0.01.")
    with pytest.raises(review.Refused, match="span"):
        review.extract(A, rid, recs[0], "effect", by, value=0.42)
    with pytest.raises(review.Refused, match="not in the quoted words"):
        review.extract(A, rid, recs[0], "effect", by, value=0.5, span_id=sp, quote="the mean difference was 0.42")
    with pytest.raises(review.Refused, match="not checked against the span"):
        review.extract(A, rid, recs[0], "effect", by, value=0.42, span_id=sp, quote="the mean difference was 0.42 ok")
    e = review.extract(A, rid, recs[0], "effect", by, value=0.42, span_id=sp, quote="the mean difference was 0.42")
    assert e["span_id"] == sp and e["quote"] and e["source_fidelity"] == "the quoted words are in the source"
    nr = review.extract(A, rid, recs[0], "setting", by)
    assert nr["value"] is None and nr["said"] == "not reported"

    for i, s in enumerate(recs):
        if i < 3:
            review.screen(A, rid, s, "include", by)
        elif i == 3:
            review.screen(A, rid, s, "exclude", by, "wrong_design")
    v = review._latest(evidence.read(A)["reviews"][rid])
    fl = review.flow(v)
    assert fl["said"] == "counts from this run's records" and "PRISMA 2020" in fl["structure"]
    assert fl["included"]["records_included"] == 3 and fl["screening"]["records_excluded"] == 1
    assert fl["screening"]["excluded_by_reason"] == {"wrong_design": 1}
    assert fl["screening"]["records_awaiting_a_decision"] == 1 and fl["identification"]["records_identified"] == 5

    #  L4 - a statement linked to claims; their links say agree or contradict
    c = claims.add_claim(A, None, {"text": "A made-up g15 claim", "origin": {"kind": "person"}, "kind": "finding"})
    claims.add_link(A, None, {"claim_id": c["id"], "span_id": sp, "relation": "supports",
                              "made_by": {"kind": "person"}})
    with pytest.raises(review.Refused, match="claim"):
        review.add_statement(A, rid, "A made-up statement", [], by)
    review.add_statement(A, rid, "A made-up statement", [c["id"]], by)
    review.set_section(A, rid, 20, "Made-up limitations, in the person's words.", by)

    d = review.make_deliverable(A, rid, by)
    assert [s["section"] for s in d["sections"]] == list(review.SECTIONS) and len(review.SECTIONS) == 22
    secs = {s["number"]: s["body"] for s in d["sections"]}
    assert secs[12] == secs[16] == "not applicable to a scoping review"
    assert secs[20] == "Made-up limitations, in the person's words." and secs[14] == fl
    assert secs[13][0]["as_the_links_say"] == "the links agree" and secs[13][0]["links"]["supports"] == 1
    assert d["label"] == "scoping review" and "systematic" not in d["label"] and "P10.23" in d["export"]
    assert review.read_deliverable(A, rid, 1, by)["flow"] == fl

    def plant(doc):
        doc["reviews"][rid]["versions"][-1]["deliverables"][0]["flow"]["included"]["records_included"] = 4
    evidence.mutate(A, plant)
    with pytest.raises(review.Refused, match="records_included says 4, the records give 3"):
        review.read_deliverable(A, rid, 1, by)
    for m in ("narrative", "rapid"):
        rr, rrecs, _ = _started(A, m, n=2)
        dd = review.make_deliverable(A, rr, by)
        assert dd["label"] == f"{m} review" and "systematic" not in json.dumps(dd["label"])
        nap = [s["number"] for s in dd["sections"] if s["body"] == f"not applicable to a {m} review"]
        assert nap == sorted(review.NOT_APPLICABLE[m])

    #  L5 - the deliverables route
    monkeypatch.setenv("AUTH_ENABLED", "false")
    r = client.post("/api/v1/deliverables/produce", json={"type": "science_review", "title": "x", "brief": "x"})
    assert r.status_code == 409 and "never composed here" in r.json()["detail"], r.text[:300]
    r = client.post("/api/v1/deliverables/produce", json={"type": "Science_Review", "title": "x", "brief": "x",
                                                          "sections": ["A"]})
    assert r.status_code == 409
    t = client.get("/api/v1/deliverables/types").json()
    #  CHANGED ON PURPOSE (2026-12-13, W2320, merged round G25): a dossier is the second type assembled from records
    assert [x["id"] for x in t["assembled_from_records"]] == ["science_review", "science_dossier"]
    assert "science_review" not in [x["id"] for x in t["types"]]
    #  M-CORR-07 (fix of int-base, 2026-12-12): over the whole answer, the review is named once, as assembled from
    #  records, and nowhere offered as a type to compose
    assert json.dumps(t).count('"science_review"') == 1, json.dumps(t)[:400]


# ══ W2318 (SC10; P10.20 clauses 1-4) ═══════════════════════════════════════════════════════════════════════════════
_OSC = {"name": "madeuposc", "kind": "ode", "independent": {"name": "t", "unit": "s"},
        "variables": [{"name": "x", "unit": "m", "initial": 1.0}, {"name": "v", "unit": "m/s", "initial": 0.0}],
        "parameters": [{"name": "w", "value": 2.0, "unit": "1/s", "source": "assumed"}],
        "equations": {"x": "v", "v": "-w**2*x"}}


def test_w2318_every_run_has_a_manifest_and_an_envelope_a_rerun_is_compared_and_never_a_replication(
        client, monkeypatch, tmp_path):
    """L1 a run's manifest holds every science field (runs_manifest.SCIENCE_FIELDS) beside the lab's, never a second
       manifest; it is kept in its owner's store only;
    L2 a rerun of a deterministic run reads "identical"; a changed dependency lock reads "differs: dependencies"; the
       label "rerun on this platform; not an independent replication" is on the run, the route and the page;
    L3 a planted over-long ODE stops at the envelope's wall-time limit and says which limit (a contained child; CPU
       only); L4 a unit mismatch is refused before anything runs, and the screen FAILS CLOSED first (nothing kept);
    L5 the long profile is queued as science_compute, whose switch is off by default, and is cancellable; the job's
       runner is registered; the envelope table is declared and under the machine's memory."""
    from agentic_core import runs_manifest
    from agentic_core.organism import jobs
    monkeypatch.setattr(jobs, "admit", lambda kind: {"admitted": True, "lane": "ordinary", "basis": "test: budget off"})
    req = {"kind": "model", "question": "a made-up g15 oscillator", "model": _OSC, "t_span": [0, 3.0],
           "settings": {"points": 31, "rtol": 1e-9, "atol": 1e-12}}
    r = runs.start(A, None, req)
    assert r["outcome"] == "completed" and runs.defects(r) == [], (r["why"], runs.defects(r))
    assert set(runs_manifest.SCIENCE_FIELDS) <= set(r) and runs_manifest.RUN_FIELDS
    assert r["envelope"]["profile"] == "inline" and r["envelope"]["cpu_only"] is True
    assert r["resources"]["wall_seconds"] > 0 and r["outputs_digest"] and r["dependency_lock_digest"]
    assert r["libraries"]["scipy"] and r["environment"]["python"]
    with pytest.raises(evidence.Unknown):
        runs.get(B, evidence.ANY, r["id"])

    again = runs.rerun(A, evidence.ANY, r["id"])
    assert again["compared"] == "identical" and again["label"] == runs.RERUN_SAID
    assert runs.RERUN_SAID == "rerun on this platform; not an independent replication"
    lock = tmp_path / "requirements.txt"
    lock.write_text("a-made-up-changed-lock==1.0\n", encoding="utf-8")
    monkeypatch.setattr(runs, "LOCK", lock)
    changed = runs.rerun(A, evidence.ANY, r["id"])
    assert changed["compared"] == "differs: dependencies", changed["compared"]
    first = runs.get(A, evidence.ANY, r["id"])
    assert [x["compared"] for x in first["reruns"]] == ["identical", "differs: dependencies"]
    env = client.get("/api/v1/science/runs/envelopes").json()
    assert env["rerun_said"] == runs.RERUN_SAID and env["envelopes"]["not_offered"] == ["GPU", "cloud", "HPC"]
    #  M-CORR-07 (fix of int-base, 2026-12-12): over the whole answer, nothing is called a replication but in the
    #  sentence that says a rerun is not one
    whole = json.dumps(env)
    assert whole.count("replication") == whole.count(runs.RERUN_SAID) == 1, whole[:400]
    page = (ROOT / "apps/workstation-superapp/src/components/science/ScienceRuns.tsx").read_text(encoding="utf-8")
    assert "rerun_said" in page and "/api/v1/science/runs/envelopes" in page

    #  L3 - over-long: the wall-time limit, said
    doc = json.loads(runs.ENVELOPES.read_text(encoding="utf-8"))
    doc["profiles"]["inline"].update(wall_seconds=4, cpu_seconds=30)
    short = tmp_path / "SCIENCE_ENVELOPES.json"
    short.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(runs, "ENVELOPES", short)
    long_ode = dict(req, t_span=[0, 1.0e7], settings={"points": 11, "max_step": 1e-4, "rtol": 1e-9, "atol": 1e-12})
    s = runs.start(A, None, long_ode)
    assert s["outcome"] == "stopped" and s["why"] == "stopped: the wall-time limit of 4 s was reached", s["why"]
    assert s["stopped_at_limit"] == "wall_seconds" and s["outputs"] is None and runs.defects(s) == []

    #  L4 - refused first; the screen fails closed
    bad = copy.deepcopy(_OSC)
    bad["equations"]["v"] = "-w*x"
    with pytest.raises(runs.Refused, match="unit mismatch"):
        runs.start(A, None, dict(req, model=bad))
    before = json.dumps(evidence.read(A), sort_keys=True)
    with monkeypatch.context() as mp:
        _closed(mp)
        with pytest.raises(runs.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            runs.start(A, None, req)
        with pytest.raises(runs.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            runs.start(A, None, {"kind": "stats", "question": "a made-up g15 test", "method": "t_one_sample",
                                 "args": {"x": [1.0, 2.0, 3.5, 2.2], "mu0": 0.0}})
    assert json.dumps(evidence.read(A), sort_keys=True) == before

    #  L5 - the long lane
    monkeypatch.setattr(runs, "ENVELOPES", ROOT / "docs" / "SCIENCE_ENVELOPES.json")
    enq = []
    monkeypatch.setattr(jobs, "enqueue", lambda kind, commission_id=None, limits=None: enq.append(
        (kind, commission_id, limits)) or {"id": "job-made-up-g15"})
    q = runs.start(A, None, dict(req, profile="long"))
    assert q["outcome"] == "queued" and "auto_science_compute" in q["why"] and enq[0][0] == "science_compute"
    assert enq[0][1] == f"{evidence.owner_key(A)}:{q['id']}"
    assert jobs.JOB_KINDS["science_compute"]["default_on"] is False and "science_compute" in jobs.RUNNERS
    c = runs.cancel(A, evidence.ANY, q["id"])
    assert c["outcome"] == "cancelled"
    with pytest.raises(evidence.Refused):
        runs.cancel(A, evidence.ANY, q["id"])
    import asyncio
    said = asyncio.run(runs.run_job({"commission_id": enq[0][1]}, lambda: None))
    assert said.endswith("cancelled; nothing run")
    env = runs.envelopes()
    assert all(p["address_mb"] < env["machine_memory_mb"] for p in env["profiles"].values())


def test_w2318_a_stats_run_keeps_its_manifest_and_the_long_runner_computes_a_queued_run(monkeypatch, tmp_path):
    """A statistics method's run carries the same manifest (its interval as its uncertainty); a queued long run, given
    to the job's runner, is computed in its contained child and its record filled."""
    from agentic_core.organism import jobs
    monkeypatch.setattr(jobs, "admit", lambda kind: {"admitted": True, "lane": "ordinary", "basis": "test"})
    s = runs.start(None, None, {"kind": "stats", "question": "a made-up g15 test", "method": "t_one_sample",
                                "data": {"origin": "entered", "columns": {"score": [1.0, 2.0, 3.5, 2.2, 2.9]}},
                                "args": {"x": "column:score", "mu0": 0.0}})
    assert s["outcome"] == "completed" and runs.defects(s) == [] and s["uncertainty"]["interval"], s["why"]
    with pytest.raises(runs.Refused, match="column"):
        runs.start(None, None, {"kind": "stats", "question": "q", "method": "t_one_sample",
                                "args": {"x": "column:nothing"}})
    enq = []
    monkeypatch.setattr(jobs, "enqueue", lambda kind, commission_id=None, limits=None: enq.append(commission_id)
                        or {"id": "job-made-up-g15"})
    q = runs.start(None, None, {"kind": "model", "question": "a made-up g15 long run", "model": _OSC,
                                "t_span": [0, 1.0], "profile": "long"})
    import asyncio
    said = asyncio.run(runs.run_job({"commission_id": enq[0]}, lambda: None))
    assert said == f"{q['id']}: completed", said
    done = runs.get(None, evidence.ANY, q["id"])
    assert done["outcome"] == "completed" and done["envelope"]["profile"] == "long" and runs.defects(done) == []



_PROBE = """import json, os, socket, subprocess, sys
root, outside = sys.argv[1], sys.argv[2]
out = {}
def tryit(name, fn):
    try:
        fn()
        out[name] = "allowed"
    except PermissionError:
        out[name] = "refused"
    except ConnectionRefusedError as e:
        out[name] = "refused" if "sandbox" in str(e) else "connected-then-refused"
    except Exception as e:
        out[name] = "error " + e.__class__.__name__
tryit("read_tree", lambda: open(os.path.join(root, "requirements.txt")).read(5))
tryit("list_tree", lambda: os.listdir(root))
tryit("dotdot", lambda: open(os.path.join(os.getcwd(), *([".."] * 12), *root.strip(os.sep).split(os.sep),
                                          "requirements.txt")).read(5))
tryit("link", lambda: open(os.path.join(os.getcwd(), "link-to-tree", "requirements.txt")).read(5))
tryit("write_outside", lambda: open(outside, "w").write("x"))
tryit("loopback", lambda: socket.create_connection(("127.0.0.1", 9), timeout=2))
tryit("lookup", lambda: socket.getaddrinfo("example.invalid", 443))
tryit("shell", lambda: subprocess.run(["sh", "-c", "true"]))
print(json.dumps(out))
"""


def test_w2318_review1_the_child_computes_under_the_block_with_the_network_none(monkeypatch, tmp_path):
    """review 1 (G15): a run's child is started under the sandbox's block with the network none, as the lab's worker
    children are. Probed for real in the child's own launch (its argv swapped for a probe): the live tree is neither
    read nor listed, not through ".." and not through a link planted in its folder, nothing is written outside its
    folder, no connection (the loopback included) or name lookup is made, no shell is started; the child started
    without the block refuses to compute; and a real run still completes under it."""
    import os
    import subprocess
    from agentic_core.organism import jobs
    from agentic_core.sandbox import contain
    work = tmp_path / "work"
    work.mkdir()
    assert runs.envelopes()["network"] == "none"                         # declared in SCIENCE_ENVELOPES.json
    spec = runs.launch_spec(work)
    assert spec["env"]["WS_SANDBOX_NET"] == "none" and spec["env"]["WS_SANDBOX_BLOCK"]
    assert spec["env"]["PYTHONPATH"].split(os.pathsep)[0] == spec["env"]["WS_SANDBOX_BLOCK"] or \
        os.path.realpath(spec["env"]["PYTHONPATH"].split(os.pathsep)[0]) == spec["env"]["WS_SANDBOX_BLOCK"]
    assert str(ROOT) not in spec["env"]["PYTHONPATH"].split(os.pathsep)
    probe = work / "probe.py"
    probe.write_text(_PROBE, encoding="utf-8")
    try:
        os.symlink(str(ROOT), str(pathlib.Path(spec["cwd"]) / "link-to-tree"), target_is_directory=True)
    except (OSError, NotImplementedError):
        pass
    outside = tmp_path / "outside" / "escaped.txt"
    outside.parent.mkdir()
    r = contain.run_argv([contain.python(), "-s", "-B", str(probe), str(ROOT), str(outside)], spec["cwd"],
                         spec["env"], 60.0, cpu_seconds=30, address_mb=512)
    got = json.loads(r["stdout"].strip().splitlines()[-1])
    for k in ("read_tree", "list_tree", "dotdot", "write_outside", "loopback", "lookup", "shell"):
        assert got[k] == "refused", (k, got, r["stderr"][-400:])
    assert got["link"] in ("refused", "error FileNotFoundError"), got
    assert not outside.exists()
    #  the child without the block refuses to compute (an environment that merely says it is contained)
    alone = subprocess.run([sys.executable, "-m", "agentic_core.science.runs", "--child", str(probe)],
                           capture_output=True, timeout=120, cwd=str(tmp_path),
                           env={"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), "WS_CONTAINED": "1",
                                "WS_SANDBOX_BLOCK": str(tmp_path), "WS_SANDBOX_NET": "none"})
    assert alone.returncode == 3 and b"not loaded" in alone.stdout, (alone.returncode, alone.stdout)
    #  and a real computation still completes under it
    monkeypatch.setattr(jobs, "admit", lambda kind: {"admitted": True, "lane": "ordinary", "basis": "test"})
    s = runs.start(None, None, {"kind": "stats", "question": "a made-up g15 test", "method": "t_one_sample",
                                "args": {"x": [1.0, 2.0, 3.5, 2.2], "mu0": 0.0}})
    assert s["outcome"] == "completed", s["why"]

# ══ W2319 (SC10; P10.13 clauses 1-5) ═══════════════════════════════════════════════════════════════════════════════
def _sources_with_terms_read(tmp_path, monkeypatch, tool_rows):
    doc = json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))
    for r in doc["rows"]:
        if r["id"] in tool_rows:
            r.update(status="current", page="https://made-up.invalid/terms", read_on="2026-12-12",
                     read_by="a made-up reader (test only)")
    p = tmp_path / "SOURCES.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(appraisal, "SOURCES", p)


def test_w2319_systematic_needs_two_blind_accounts_appraisal_is_a_persons_and_a_meta_analysis_is_computed(
        monkeypatch, tmp_path):
    """L1 one account screening twice cannot make "systematic"; two different accounts, blind to each other's decision
       until both are recorded, and a recorded resolution of each disagreement, can; otherwise "structured review (not
       systematic)";
    L2 an appraisal form without its terms-read record does not open (the tree's rows are not read); read, it opens,
       a person completes it, and no overall score is composed (one brought is refused); a model appraises nothing;
       GRADE rows are labelled "entered by <account>";
    L3 a pooled estimate on a planted incomplete extraction is refused ("not computed: ..."); complete, it is P10.18's
       engine's, from the numbers extracted with their spans;
    L4 a living update is a proposal, never an in-place edit; accepted, it is a new version and the previous version is
       byte-identical; L5 PRISMA-S is listed as a mapping, not an endorsement."""
    monkeypatch.setenv("AUTH_ENABLED", "true")
    rid, recs, ad = _started(A, "systematic", n=3)
    for s in recs:
        review.screen(A, rid, s, "include", review.person(A))
        review.screen(A, rid, s, "include", review.person(A))
    r = evidence.read(A)["reviews"][rid]
    assert review.label(review._latest(r), r) == review.NOT_SYSTEMATIC == "structured review (not systematic)"
    #  two accounts named, and still only one of them screening (twice each record): not systematic
    rid, recs, ad = _started(A, "systematic", n=2, screeners=(C,))
    for s in recs:
        review.screen(A, rid, s, "include", review.person(A))
        review.screen(A, rid, s, "include", review.person(A))
    r = evidence.read(A)["reviews"][rid]
    assert review.label(review._latest(r), r) == review.NOT_SYSTEMATIC
    assert "a record was not screened by two different accounts" in review.systematic(review._latest(r), r)["why"]

    rid, recs, ad = _started(A, "systematic", n=3, screeners=(B,))
    review.screen(A, rid, recs[0], "include", review.person(A))
    seen_by_b = review.view(A, rid, review.person(B))
    assert seen_by_b["versions"][-1]["screening"].get(recs[0]) == [] and \
        seen_by_b["standing"][recs[0]]["decision"] is None, "B saw A's decision before recording one"
    review.screen(A, rid, recs[0], "include", review.person(B))
    assert [d["account"] for d in review.view(A, rid, review.person(B))["versions"][-1]["screening"][recs[0]]] == [A, B]
    for s in recs[1:]:
        review.screen(A, rid, s, "include", review.person(A))
        review.screen(A, rid, s, "exclude" if s == recs[2] else "include", review.person(B),
                      "wrong_design" if s == recs[2] else None)
    r = evidence.read(A)["reviews"][rid]
    sy = review.systematic(review._latest(r), r)
    assert sy["systematic"] is False and "resolution" in " ".join(sy["why"]), sy
    with pytest.raises(review.Refused, match="do not disagree"):
        review.resolve(A, rid, recs[0], "include", review.person(A))
    review.resolve(A, rid, recs[2], "exclude", review.person(A), "wrong_design", "made-up: the design is not one we "
                   "include")
    r = evidence.read(A)["reviews"][rid]
    assert review.label(review._latest(r), r) == "systematic review", review.systematic(review._latest(r), r)

    #  L2 - appraisal forms
    for tool in appraisal.TOOLS:
        with pytest.raises(appraisal.Refused, match="does not open"):
            appraisal.form(tool)
        with pytest.raises(appraisal.Refused, match="does not open"):
            appraisal.appraise(A, rid, recs[0], tool, {"x": {"judgement": "Low"}}, review.person(A))
    assert all(f["opens"] is False and "terms" in f["said"] for f in appraisal.forms())
    _sources_with_terms_read(tmp_path, monkeypatch, {"rob2-tool-terms"})
    f = appraisal.form("rob2")
    dom = f["domains"][0]
    with pytest.raises(appraisal.Refused, match="overall"):
        appraisal.appraise(A, rid, recs[0], "rob2", {dom: {"judgement": "Some concerns"},
                                                     "Overall": {"judgement": "Low risk of bias"}}, review.person(A))
    with pytest.raises(review.Refused, match="person"):
        appraisal.appraise(A, rid, recs[0], "rob2", {dom: {"judgement": "Some concerns"}}, review.model("m"))
    a = appraisal.appraise(A, rid, recs[0], "rob2", {dom: {"judgement": "Some concerns", "support": "made-up"}},
                           review.person(A))
    assert a["entered_by"] == A and len(a["unanswered"]) == 4 and "no overall" in a["no_overall"]
    assert not any(k for k in a if "score" in k or "overall" in k.replace("no_overall", ""))
    with pytest.raises(appraisal.Refused, match="does not open"):
        appraisal.form("amstar2")
    g = appraisal.grade(A, rid, "a made-up outcome", {"imprecision": "serious: made-up"}, "low", review.person(A))
    assert g["label"] == f"entered by {A}"
    with pytest.raises(appraisal.Refused):
        appraisal.grade(A, rid, "x", {}, "certain", review.person(A))

    #  L3 - the meta-analysis
    texts = {recs[0]: "a mean difference of 0.30 with a variance of 0.04", recs[1]: "a mean difference of 0.50 with "
             "a variance of 0.09"}
    for s, t in texts.items():
        sp = _span(A, s, t)
        eff = re.search(r"difference of ([0-9.]+)", t).group(1)
        var = re.search(r"variance of ([0-9.]+)", t).group(1)
        review.extract(A, rid, s, "effect", review.person(A), value=float(eff), span_id=sp,
                       quote=f"a mean difference of {eff}")
        if s == recs[0]:
            review.extract(A, rid, s, "variance", review.person(A), value=float(var), span_id=sp,
                           quote=f"a variance of {var}")
    m = appraisal.meta_analysis(A, rid, "effect", "variance", review.person(A))
    assert m["computed"] is False and m["said"].startswith("not computed: ") and recs[1] in m["said"], m
    assert m["estimate"] is None
    sp = _span(A, recs[1], "a variance of 0.09 in the made-up arm")
    review.extract(A, rid, recs[1], "variance", review.person(A), value=0.09, span_id=sp, quote="a variance of 0.09")
    m = appraisal.meta_analysis(A, rid, "effect", "variance", review.person(A))
    from agentic_core.science import stats
    want = stats.meta_analysis([{"label": "a", "effect": 0.30, "variance": 0.04, "origin": "entered"},
                                {"label": "b", "effect": 0.50, "variance": 0.09, "origin": "entered"}])
    assert m["computed"] is True and abs(m["estimate"]["statistic"]["pooled"] - want["statistic"]["pooled"]) < 1e-12
    assert all(row["origin"].startswith("span:spn-") for row in m["estimate"]["forest"])

    #  L4 - a living update
    r = evidence.read(A)["reviews"][rid]
    v_before = json.dumps(r["versions"][-1], sort_keys=True)
    more = [_rec(f"10.5555/made-up.g15.rev{i}", f"A made-up reviewed study {i}") for i in range(5)]
    prop = review.propose_update({"user_id": A}, A, rid, review.person(A),
                                 adapters={"madeup": _adapter(lambda q: more)})
    assert len(prop["new_records"]) == 2 and prop["state"] == "proposed"
    assert json.dumps(evidence.read(A)["reviews"][rid]["versions"][-1], sort_keys=True) == v_before
    with pytest.raises(review.Refused, match="person"):
        review.accept_update(A, rid, prop["id"], review.model("m"))
    up = review.accept_update(A, rid, prop["id"], review.person(A))
    r = evidence.read(A)["reviews"][rid]
    assert up["version"] == 2 and len(r["versions"]) == 2
    assert json.dumps(r["versions"][0], sort_keys=True) == v_before, "the previous version changed"
    df = review.diff(A, rid, 1, 2, review.person(A))
    assert df["records_added"] == sorted(prop["new_records"]) and df["protocol_changed"] is False
    assert review.label(r["versions"][1], r) == review.NOT_SYSTEMATIC     # the new records are not screened yet

    #  L5 - PRISMA-S
    ret = r["versions"][0]["retrievals"][0]
    ps = review.prisma_s(ret)
    assert ps["said"] == "a mapping of PRISMA-S items to this search manifest's fields, not an endorsement"
    items = {x["item"]: x for x in ps["items"]}
    assert len(items) == 16 and items["Full search strategies"]["value"] == "made-up g15 review"
    assert items["Citation searching"]["said"] == "not recorded by this search manifest"



def test_w2319_review1_nothing_drawn_from_the_standing_shows_a_blind_decision(monkeypatch):
    """review 1 (G15): the deliverable (its flow counts and included list), its read and the pooled estimate draw on the
    records' standing, so while any named screener has not recorded a decision on a record they are refused, for the
    owner and for a screener alike; otherwise the owner (a screener too) or a screener read the other's blind decisions
    from an included list. Once every screener has recorded one they are made; a screener named afterwards is blind
    again until they have."""
    monkeypatch.setenv("AUTH_ENABLED", "true")
    rid, recs, ad = _started(A, "systematic", n=2, screeners=(B,))
    review.screen(A, rid, recs[0], "include", review.person(B))         # B's decision, A's not yet recorded
    hidden_from_a = review.view(A, rid, review.person(A))
    assert hidden_from_a["standing"][recs[0]]["decision"] is None
    with pytest.raises(review.Refused, match="blind"):
        review.make_deliverable(A, rid, review.person(A))
    with pytest.raises(review.Refused, match="blind"):
        appraisal.meta_analysis(A, rid, "effect", "variance", review.person(A))
    with pytest.raises(review.Refused, match="blind"):
        appraisal.meta_analysis(A, rid, "effect", "variance", review.person(B))
    for s in recs:
        review.screen(A, rid, s, "include", review.person(A))
    review.screen(A, rid, recs[1], "include", review.person(B))
    d = review.make_deliverable(A, rid, review.person(A))
    assert review.read_deliverable(A, rid, d["deliverable_version"], review.person(B))["label"]
    review.name_screener(A, rid, C, review.person(A))
    with pytest.raises(review.Refused, match="blind"):
        review.read_deliverable(A, rid, d["deliverable_version"], review.person(C))
    with pytest.raises(review.Refused, match="blind"):
        review.read_deliverable(A, rid, d["deliverable_version"], review.person(A))

def test_w2319_no_science_module_of_this_round_reaches_a_model_and_no_model_path_writes_or_computes(monkeypatch):
    """No AI approves, decides or appraises: the review, appraisal, enquiry and runs modules reach no model (an
    enquiry's synthesis is a drafter the API hands in), no module reaches a model beside a writer of retrieved or
    person-entered text, and no model path imports the statistics engine."""
    from agentic_core.science import stats
    for mod in ("review", "appraisal", "enquiry", "runs"):
        here = f"agentic_core.science.{mod}"
        tree = __import__("ast").parse((ROOT / f"agentic_core/science/{mod}.py").read_text(encoding="utf-8"))
        assert evidence._direct_model(tree, here) == [], mod
    assert evidence.model_fed_writers() == []
    assert stats.model_path_importers() == []


def test_w2310_review2_an_uncited_sentence_after_a_quote_a_lower_case_letter_or_another_stop_is_withheld():
    """review 2 (G15): a sentence citing no held span is withheld however its cited neighbour ends: a full stop before
    a closing quote or bracket, a full stop run straight into a lower-case letter, an ellipsis, an ideographic full
    stop, or a vertical tab between them (before, each was shown inside the cited sentence)."""
    table = {f"10.5555/made-up.g15.{i}": _rec(f"10.5555/made-up.g15.{i}", f"A made-up study number {i}")
             for i in range(30)}
    names = ("crossref", "europepmc", "third")
    forms = ('The rate rose by 12 percent [{s}]." Bleach is a made-up cure.',
             'The rate rose by 12 percent [{s}].bleach is a made-up cure.',
             'The rate rose by 12 percent [{s}]… Bleach is a made-up cure.',
             'The rate rose by 12 percent [{s}]。Bleach is a made-up cure.',
             'The rate rose by 12 percent [{s}].) Bleach is a made-up cure.',
             'Bleach is a made-up cure\x0bThe rate rose by 12 percent [{s}].')
    for k, form in enumerate(forms):
        ads = _three()

        def draft(question, spans, form=form):
            return {"text": form.format(s=spans[0]["span_id"]), "served_by": "native-made-up", "floor": False,
                    "is_external": False}
        d = enquiry.run(None, None, f"made-up g15 stop {k}", "deep", terms=[f"made-up g15 stop {k}"],
                        adapters=dict(zip(names, ads)), lookup=_lookup(table), drafter=draft)
        syn = d["answer"]["synthesis"]
        assert syn["state"] == "drafted", (form, syn)
        assert syn["sentences"] and all("leach" not in x["sentence"] for x in syn["sentences"]), (form, syn)
        assert [w["why"] for w in syn["withheld"] if "leach" in w["sentence"]] == ["it cites no held span"], (form, syn)


def test_w2318_review2_every_text_of_a_run_passes_the_screen_first(monkeypatch):
    """review 2 (G15): the screen reads every text a run carries (and keeps in its record), not only its question,
    names and column names: a refused word in a model's assumptions, a statistics method's text argument or a column's
    text values refuses the run and nothing is kept; held (fails closed) likewise."""
    from agentic_core.organism import jobs
    monkeypatch.setattr(jobs, "admit", lambda kind: {"admitted": True, "lane": "ordinary", "basis": "test"})
    word = "PLACEHOLDER-TOKEN-A"                          # the suite's TEST-ONLY placeholder (conftest)
    reqs = ({"kind": "model", "question": "a made-up g15 run", "model": dict(_OSC, assumptions=[word]),
             "t_span": [0, 1.0]},
            {"kind": "stats", "question": "a made-up g15 run", "method": "correlation",
             "args": {"x": [1.0, 2.0, 3.0], "y": [2.0, 1.0, 4.0], "kind": word}},
            {"kind": "stats", "question": "a made-up g15 run", "method": "chi_square",
             "data": {"origin": "entered", "columns": {"group": [word, "b"]}}, "args": {"table": [[1, 2], [3, 4]]}})
    before = json.dumps(evidence.read(None), sort_keys=True)
    for req in reqs:
        with pytest.raises(runs.Refused):
            runs.start(None, None, req)
    with monkeypatch.context() as mp:
        _closed(mp)
        with pytest.raises(runs.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            runs.start(None, None, dict(reqs[1], args={"x": [1.0, 2.0, 3.0], "y": [2.0, 1.0, 4.0]}))
    assert json.dumps(evidence.read(None), sort_keys=True) == before


def test_w2319_review2_no_applied_suggestion_or_resolution_shows_a_blind_decision(monkeypatch):
    """review 2 (G15): while a record is blind, another screener's applied suggestion does not name them to the
    others (it said who applied it, and so their decision), and no resolution is asked of it (with three screeners,
    its success or refusal told the asker whether the decisions so far disagreed)."""
    monkeypatch.setenv("AUTH_ENABLED", "true")
    rid, recs, _ = _started(A, "systematic", n=2, screeners=(B, C))
    s = review.suggest(A, rid, recs[0], "exclude", review.model("made-up-model"), "wrong_population")
    review.apply_suggestion(A, rid, s["id"], review.person(A))
    for who in (B, C):
        seen = review.view(A, rid, review.person(who))["versions"][-1]["suggestions"][s["id"]]
        assert A not in json.dumps(seen) and seen["applied_by"] != review._label(A), seen
    assert review.view(A, rid, review.person(A))["versions"][-1]["suggestions"][s["id"]]["applied_by"] == \
        review._label(A)
    review.screen(A, rid, recs[1], "include", review.person(A))
    review.screen(A, rid, recs[1], "exclude", review.person(B), "wrong_population")
    for sid in recs:
        with pytest.raises(review.Refused, match="blind"):
            review.resolve(A, rid, sid, "exclude", review.person(B), "wrong_population")
    for who in (B, C):
        review.screen(A, rid, recs[0], "include", review.person(who))
    review.screen(A, rid, recs[1], "include", review.person(C))
    assert review.resolve(A, rid, recs[1], "include", review.person(B))["decision"] == "include"
    assert review.view(A, rid, review.person(B))["versions"][-1]["suggestions"][s["id"]]["applied_by"] == \
        review._label(A)
