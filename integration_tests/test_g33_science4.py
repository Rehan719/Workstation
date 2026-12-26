"""G33 (merged round: SC12 W2322 + W2323, SC14 W2325 + W2326; P10.17, P10.22). Science 4: the second provider set
(held, never fetched), the Observatory, and the Science instrument's increments 1-2 built and held behind Gate 4. One
guard per absorbed brief (test_w<id>_), each driving its ACCEPT clauses, and the round's cross-cutting guards.

Made-up records only (integration_tests/fixtures/scholarly_held_*), recorded by the Owner's own command's writer
(owner_records.record) into this test's own data folders: nothing leaves the machine, and a guard below refuses any
socket while a held provider answers. The hazard screen reads the suite's TEST-ONLY placeholder pattern file
(conftest); each guard that holds it shut sets the product's own state (no pin): it FAILS CLOSED. Sign-in is turned on
by monkeypatch in a test's own process; no switch is written. The instrument is never cleared here: a guard that drives
its increments stands in for the Owner's clearance by monkeypatching the one reader (instruments.cleared), and every
other guard reads the product as shipped, not cleared. No AI approves, decides or edits anything."""
from __future__ import annotations

import copy
import json
import pathlib
import re
import shutil
import socket
import sys
import time
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core import owner_records  # noqa: E402
from agentic_core.science import evidence, hazard, instruments, observatory, review, runs, search  # noqa: E402
from agentic_core.science import cus  # noqa: E402
from agentic_core.science.cus import patterns, scales  # noqa: E402
from agentic_core.science.providers import arxiv, ctgov, held, ncbi, openalex  # noqa: E402

FIX = ROOT / "integration_tests" / "fixtures"
HELD_FIX = {"openalex": "scholarly_held_openalex_works.json", "ncbi": "scholarly_held_ncbi_esummary.json",
            "arxiv": "scholarly_held_arxiv_feed.xml", "ctgov": "scholarly_held_ctgov_studies.json"}
ADAPTERS = {"openalex": openalex, "ncbi": ncbi, "arxiv": arxiv, "ctgov": ctgov}
LICENCE = "made-up licence words for a G33 test copy"
CENSUS_WORDS = ("unified", "match %", "quantum hardware")
_ROWS_AS_SHIPPED = scales._rows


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
def _own_stores(monkeypatch, tmp_path):
    """Each test's own Science store, held folder, Owner's held-source records and Observatory schedule index."""
    store = tmp_path / "g33_science"
    monkeypatch.setattr(evidence, "_path", lambda key: store / f"{key}.json")
    root = tmp_path / "held"
    monkeypatch.setattr(held, "store_path", lambda: tmp_path / "g33_owner_held.json")
    monkeypatch.setattr(held, "held_path",
                        lambda provider, name="": (root / provider / name) if name else root / provider)
    monkeypatch.setattr(observatory, "_due_path", lambda: tmp_path / "g33_due.json")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    yield root


def _closed(mp):
    """The product as shipped: no pin recorded, so the screen is held (fails closed)."""
    def no_pin():
        raise hazard.NotConfigured(hazard.WHY_NO_PIN)
    mp.setattr(hazard, "pinned", no_pin)


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _place(root: pathlib.Path, provider: str, name: str, data: bytes = None) -> pathlib.Path:
    d = root / provider
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_bytes(data if data is not None else (FIX / HELD_FIX[provider]).read_bytes())
    return p


def _record(provider: str, name: str, action: str = "release", licence: str = LICENCE):
    """The Owner's command's own writer (owner_records.record), as their terminal would call it."""
    if action == "withdraw":
        fp = next(r[held.HELD_FP] for r in held.records() if r.get("file") == name and r["provider"] == provider)
        return owner_records.record("science-held-source", "withdraw", None, fields={held.HELD_FP: fp})
    att = {k: {"answer": "yes", "on": _today()} for k in held.HELD_ATTESTATIONS}
    return owner_records.record("science-held-source", "release", att,
                                fields={"provider": provider, "file": name, "licence": licence})


def _hold_all(root):
    for p in ADAPTERS:
        _place(root, p, "copy1" + (".xml" if p == "arxiv" else ".json"))
        _record(p, "copy1" + (".xml" if p == "arxiv" else ".json"))


class _NoSocket:
    """Every connection refused while it is in place, and counted (a held provider must never try one)."""

    def __init__(self, mp):
        self.tried = []
        real = socket.socket.connect

        def connect(sock, addr):
            self.tried.append(addr)
            raise OSError("G33 guard: no connection is made by a held provider")
        mp.setattr(socket.socket, "connect", connect)
        mp.setattr(socket, "create_connection", lambda *a, **k: connect(None, a[0] if a else None))
        self._real = real


# ══ W2322 (SC12; P10.17 clause 1): the second provider set, held ══════════════════════════════════════════════════
def test_w2322_the_second_providers_answer_only_from_the_owners_recorded_held_copy_with_its_licence(
        monkeypatch, _own_stores):
    """L1 each adapter keeps P10.6's contract (DECLARED whole) and no adapter imports or names a way to send (no
       egress, httpx, socket, urllib or http client; no host); L2 with no Owner record every provider is NOT admitted
       and searches nothing (a file placed but not recorded is not read); L3 recorded by the Owner's command, each
       answers its fixture's records, each carrying the licence the Owner recorded and the held copy it came from,
       and says "held copy recorded <time>", never current; OpenAlex's and PubMed's retractions are read, arXiv's DOI is
       the preprint's link to its publication (never its own DOI), a trial's registry status is kept; L4 a copy changed
       after its record, a link in its place, or a withdrawal is not read; L5 nothing connects while they answer;
       L6 a held record's abstract is shown to the asker and NOT kept while the provider's terms row is not read."""
    root = _own_stores
    from agentic_core.science.providers import declared_ok
    for name, mod in ADAPTERS.items():
        assert declared_ok(mod.DECLARED) == [], name
        src = pathlib.Path(mod.__file__).read_text(encoding="utf-8")
        for bad in ("egress.", "import egress", "httpx", "import socket", "urllib", "http.client", "requests"):
            assert bad not in src, (name, bad)
        assert not re.search(r"https?://(?!www\.w3\.org/2005/Atom|arxiv\.org/schemas/atom)", src), name
    hsrc = pathlib.Path(held.__file__).read_text(encoding="utf-8")
    assert not re.search(r"^\s*(?:import|from)\s+(?:httpx|socket|urllib|http)\b", hsrc, re.M)
    assert "egress." not in hsrc and "import egress" not in hsrc

    #  L2 - nothing recorded: nothing admitted, nothing read (a file placed is not enough)
    _place(root, "openalex", "works.json")
    for name, mod in ADAPTERS.items():
        got = mod.search({"query": "lattice vibration damping", "rows": 20})
        assert got["state"] == "not_searched" and got["records"] == [], (name, got)
        assert held.NO_COPY in got["said"], got["said"]

    #  L3 - recorded by the Owner's command: each answers its fixture, the licence on every record
    for name in ADAPTERS:
        f = "works" + (".xml" if name == "arxiv" else ".json")
        _place(root, name, f)
        rec = _record(name, f)
        assert rec["licence"] == LICENCE and rec[held.HELD_FP] == held.digest_of((root / name / f).read_bytes())
    ns = _NoSocket(monkeypatch)
    from agentic_core.science import egress
    sent = []
    monkeypatch.setattr(egress, "request", lambda *a, **k: sent.append(a) or {"ok": False})
    got = {n: m.search({"query": "lattice vibration damping", "rows": 20}) for n, m in ADAPTERS.items()}
    assert ns.tried == [] and sent == []
    for n, g in got.items():
        assert g["state"] == "searched" and g["records"], (n, g)
        assert g["held"].startswith("answered from the Owner's held copy recorded ") and "current" not in g["held"]
        for r in g["records"]:
            assert r["licence"] == {"value": LICENCE, "said_by": ADAPTERS[n].BY}
            assert r["held"]["digest"] == held.digest_of((root / n / ("works" + (".xml" if n == "arxiv"
                                                                                 else ".json"))).read_bytes())
    oa = {r["source"]["ids"]["provider_ids"]["openalex"]: r for r in got["openalex"]["records"]}
    assert set(oa) == {"W9000000001", "W9000000003"}                        # the two whose words match
    assert oa["W9000000003"]["source"]["status"]["state"] == "retracted"
    assert oa["W9000000001"]["abstract"]["value"].startswith("We measured lattice vibration damping")
    nb = {r["source"]["ids"]["pmid"]: r for r in got["ncbi"]["records"]}
    assert nb["99000002"]["source"]["status"]["state"] == "retracted" and nb["99000001"]["source"]["ids"]["doi"] == \
        "10.5555/madeup.g33.oa1"
    ax = got["arxiv"]["records"]
    assert [r["source"]["ids"]["arxiv"] for r in ax] == ["2401.99001"]
    assert ax[0]["source"]["ids"].get("doi") is None
    assert ax[0]["relations"] == [{"kind": "is_preprint_of", "doi": "10.5555/madeup.g33.oa1", "said_by": "arxiv",
                                   "journal_ref": "A Made-Up Journal of Vibration 1 (2024)"}]
    assert "p<0.05" in ax[0]["abstract"]["value"]                            # text survives, markup does not
    ct = got["ctgov"]["records"][0]
    assert ct["registration"] == {"value": "RECRUITING", "said_by": "clinicaltrials.gov"}

    #  L6 - search.run joins OpenAlex's and PubMed's record of one work by DOI; the abstract shown is not kept
    p = search.plan("made-up g33 held question", ["lattice vibration damping"],
                    providers=["openalex", "ncbi", "arxiv", "ctgov"])
    man = search.run(None, None, p)
    assert man["state"] == "searched" and [e["state"] for e in man["providers"]] == ["succeeded"] * 4, man["said"]
    assert any(d["decision"] == "merged" for d in man["dedup"])
    doc = evidence.read(None)
    joined = [s for s in doc["sources"].values() if (s.get("ids") or {}).get("doi") == "10.5555/madeup.g33.oa1"]
    assert len(joined) == 1 and joined[0]["rights"]["abstract_may_be_stored"] is False
    assert all(sp.get("text") is None for sp in doc["spans"].values()), "an abstract was kept while its row is unread"
    assert ns.tried == [] and sent == []

    #  L4 - a copy changed after its record is not read; a withdrawal undoes it; a link in its place is not read
    (root / "ncbi" / "works.json").write_bytes((root / "ncbi" / "works.json").read_bytes() + b" ")
    g = ncbi.search({"query": "lattice", "rows": 20})
    assert g["state"] == "not_searched" and held.NO_COPY in g["said"]
    assert held.state("ncbi")["files"][0]["said"] == held.CHANGED
    _record("ctgov", "works.json", action="withdraw")
    assert ctgov.search({"query": "lattice", "rows": 20})["state"] == "not_searched"
    target = root / "arxiv" / "works.xml"
    real = root / "arxiv_real.xml"
    shutil.move(str(target), str(real))
    target.symlink_to(real)
    assert arxiv.search({"query": "lattice", "rows": 20})["state"] == "not_searched"
    #  a copy that declares an entity is refused whole, never expanded
    bomb = b'<?xml version="1.0"?><!DOCTYPE f [<!ENTITY a "x">]><feed xmlns="http://www.w3.org/2005/Atom"></feed>'
    with pytest.raises(held.Refused):
        held.xml_root(bomb)


def test_w2322_the_owners_command_records_a_held_copy_and_refuses_anything_not_one(monkeypatch, _own_stores):
    """The kind science-held-source of owner_records: a file not in the provider's held folder, a provider not of
    the set, a licence on two lines, or a missing attestation writes nothing; the record binds the bytes' sha256."""
    root = _own_stores
    att = {k: {"answer": "yes", "on": _today()} for k in held.HELD_ATTESTATIONS}
    with pytest.raises(owner_records.Refused, match="not a plain file"):
        owner_records.record("science-held-source", "release", att,
                             fields={"provider": "openalex", "file": "absent.json", "licence": LICENCE})
    _place(root, "openalex", "works.json")
    for bad in ({"provider": "nowhere", "file": "works.json", "licence": LICENCE},
                {"provider": "openalex", "file": "../works.json", "licence": LICENCE},
                {"provider": "openalex", "file": "works.json", "licence": "two\nlines"}):
        with pytest.raises(owner_records.Refused):
            owner_records.record("science-held-source", "release", att, fields=bad)
    with pytest.raises(owner_records.Refused, match="not attested"):
        owner_records.record("science-held-source", "release", {"licence_read": att["licence_read"]},
                             fields={"provider": "openalex", "file": "works.json", "licence": LICENCE})
    assert held.records() == []
    _record("openalex", "works.json")
    assert held.state("openalex")["admitted"] is True
    assert "science-held-source" in owner_records.KINDS


def test_w2322_the_deep_enquiry_makes_its_one_citation_hop_through_a_held_provider(monkeypatch, _own_stores):
    """FU-2728: OpenAlex's held copy offers citations, so the deep mode's read stage MAKES its one hop (the cited works
    the held copies hold, kept like any record) and says how many; a provider without citations still says none."""
    from agentic_core.science import enquiry
    root = _own_stores
    _place(root, "openalex", "works.json")
    _record("openalex", "works.json")
    got = enquiry.run(None, None, "made-up g33 citation question", "deep", terms=["lattice vibration damping"],
                      adapters={"openalex": openalex}, lookup=lambda ref: {"state": "searched", "records": []})
    read = next(s for s in got["stages"] if s["stage"] == "read")["counts"]
    assert read["citation_hop"].startswith("openalex: made, one hop from 2 records read: 1 cited works found and kept")
    held_ids = {(s.get("ids") or {}).get("provider_ids", {}).get("openalex") for s in
                evidence.read(None)["sources"].values()}
    assert "W9000000002" in held_ids                                          # the cited work, kept
    quick = enquiry.run(None, None, "made-up g33 quick", "quick", terms=["lattice"], adapters={"openalex": openalex},
                        lookup=lambda ref: {"state": "searched", "records": []})
    assert next(s for s in quick["stages"] if s["stage"] == "read")["counts"]["citation_hop"] == "not in this mode"


# ══ W2323 (SC12; P10.17 clauses 2-6): the Observatory ══════════════════════════════════════════════════════════════
def _oa_copy(works):
    return json.dumps({"results": works}).encode("utf-8")


def _work(n, title, retracted=False, doi=True):
    return {"id": f"https://openalex.org/W90000001{n:02d}", "doi": f"https://doi.org/10.5555/madeup.g33.obs{n}" if doi
            else None, "display_name": title, "publication_date": "2024-01-01", "type": "article",
            "is_retracted": retracted}


def test_w2323_a_second_run_reports_only_the_new_record_and_the_planted_retraction(monkeypatch, _own_stores):
    """P10.17 ACCEPT: on fixtures a second run reports only the new record and the planted retraction (and a preprint's
    new link to its publication, and a trial's changed registry status); the first run is the baseline; a watched
    living review gets an UPDATE PROPOSAL the person accepts or dismisses, nothing edited in place; the screen FAILS
    CLOSED on every text a topic carries; another person's topic reads as unknown."""
    root = _own_stores
    _place(root, "openalex", "a.json", _oa_copy([_work(1, "Made-up rod damping one"),
                                                 _work(2, "Made-up rod damping two")]))
    _record("openalex", "a.json")
    _place(root, "arxiv", "a.xml", (FIX / HELD_FIX["arxiv"]).read_bytes().replace(
        b"<arxiv:doi>10.5555/madeup.g33.oa1</arxiv:doi>", b""))
    _record("arxiv", "a.xml")
    _place(root, "ctgov", "a.json")
    _record("ctgov", "a.json")

    #  the screen first, on every text: held (fails closed) keeps nothing
    with monkeypatch.context() as mp:
        _closed(mp)
        with pytest.raises(observatory.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            observatory.create_topic(None, None, question="made-up g33 obs", terms=["rod damping"],
                                     providers=["openalex"])
    assert observatory.list_topics(None, None) == []
    seen = []
    real_screen = hazard.screen
    monkeypatch.setattr(hazard, "screen", lambda texts, surface: seen.append(list(texts)) or real_screen(texts, surface))
    t = observatory.create_topic(None, None, question="made-up g33 obs question", terms=["rod damping", "lattice"],
                                 title="made-up g33 topic title", providers=["openalex", "arxiv", "ctgov"])
    assert seen[-1] == ["made-up g33 topic title", "made-up g33 obs question", "rod damping", "lattice"]
    assert t["cadence"] == "manual"
    #  terms: "rod damping" OR'd nowhere: each term is its own group, so the trial and the arXiv entries match on
    #  their words only where both appear; the topic uses the person's terms as given
    t = observatory.create_topic(None, None, question="made-up g33 obs question", terms=["damping"],
                                 providers=["openalex", "arxiv", "ctgov"])
    first = observatory.run_topic(None, None, None, t["id"])
    assert first["first"] is True and first["new"] == [] and first["said"] == observatory.FIRST_RUN
    held_before = {s["id"]: s for s in evidence.read(None)["sources"].values()}
    two = next(s for s in held_before.values() if (s.get("ids") or {}).get("doi") == "10.5555/madeup.g33.obs2")
    assert two["status"]["state"] == "none_known"

    #  the Owner records a later copy: work 2 now retracted, work 3 new; the preprint now names its publication; the
    #  trial's registry status changed. The earlier copies are withdrawn.
    _record("openalex", "a.json", action="withdraw")
    _place(root, "openalex", "b.json", _oa_copy([_work(1, "Made-up rod damping one"),
                                                 _work(2, "Made-up rod damping two", retracted=True),
                                                 _work(3, "Made-up rod damping three")]))
    _record("openalex", "b.json")
    _record("arxiv", "a.xml", action="withdraw")
    _place(root, "arxiv", "b.xml")
    _record("arxiv", "b.xml")
    _record("ctgov", "a.json", action="withdraw")
    _place(root, "ctgov", "b.json", (FIX / HELD_FIX["ctgov"]).read_bytes().replace(b"RECRUITING", b"TERMINATED"))
    _record("ctgov", "b.json")
    second = observatory.run_topic(None, None, None, t["id"])
    assert [n["key"] for n in second["new"]] == ["doi:10.5555/madeup.g33.obs3"], second["new"]
    assert [(c["source_id"], c["from"], c["to"]) for c in second["status_changes"]] == \
        [(two["id"], "none_known", "retracted")], second["status_changes"]
    assert [(x["preprint"], x["publication_doi"]) for x in second["preprint_links"]] == \
        [("arxiv:2401.99001", "10.5555/madeup.g33.oa1")]
    assert [(x["from"], x["to"]) for x in second["registration_changes"]] == [("RECRUITING", "TERMINATED")]
    assert second["notice"].startswith("not stored: sign-in is off")
    third = observatory.run_topic(None, None, None, t["id"])
    assert third["new"] == [] and third["status_changes"] == [] and third["preprint_links"] == [] and \
        third["registration_changes"] == []
    assert len(observatory.get_topic(None, None, t["id"])["runs"]) == 3

    #  a watched living review: the run makes an UPDATE PROPOSAL; the person dismisses or accepts; nothing edited
    proto = {"question": "Does a made-up g33 rod damp?", "frame": "PICO",
             "frame_fields": {"population": "made-up rods", "intervention": "a made-up damper"},
             "criteria": {"include": ["made-up rods"], "exclude": ["none"]}, "providers": ["openalex"],
             "methodology": "narrative", "terms": ["damping"],
             "extraction_template": [{"name": "effect", "type": "number"}], "reason_codes": ["wrong_population"]}
    rv = review.create(None, None, proto, review.person(None), "made-up g33 living review")
    review.start(None, rv["id"], review.person(None))
    before = copy.deepcopy(evidence.read(None)["reviews"][rv["id"]]["versions"])
    w = observatory.create_topic(None, None, question="made-up g33 watched", terms=["damping"],
                                 providers=["openalex"], watch={"review": rv["id"]})
    observatory.run_topic(None, None, None, w["id"])
    _record("openalex", "b.json", action="withdraw")
    _place(root, "openalex", "c.json", _oa_copy([_work(4, "Made-up rod damping four")]))
    _record("openalex", "c.json")
    r2 = observatory.run_topic(None, None, None, w["id"])
    assert r2["proposal"]["proposal_id"] and r2["proposal"]["nothing_edited"] == observatory.NOT_EDITED
    assert evidence.read(None)["reviews"][rv["id"]]["versions"] == before       # nothing edited in place
    with pytest.raises(observatory.Refused):
        observatory.decide(None, None, w["id"], r2["proposal"]["proposal_id"], "approve")
    d = observatory.decide(None, None, w["id"], r2["proposal"]["proposal_id"], "dismiss")
    assert d["state"] == "dismissed" and evidence.read(None)["reviews"][rv["id"]]["versions"] == before
    with pytest.raises(review.Refused, match="no open proposal"):
        observatory.decide(None, None, w["id"], r2["proposal"]["proposal_id"], "accept")
    #  CHANGED ON PURPOSE (G63, FU-2765): a topic may watch a dossier now (test_g63_backend's guard drives it); an id
    #  that names none of the person's dossiers is answered as unknown
    with pytest.raises(evidence.Unknown):
        observatory.create_topic(None, None, question="q", terms=["x"], watch={"dossier": "dos-1"})

    #  a run whose screen is held runs nothing and keeps nothing
    with monkeypatch.context() as mp:
        _closed(mp)
        n = len(evidence.read(None)["retrievals"])
        with pytest.raises(observatory.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            observatory.run_topic(None, None, None, t["id"])
        assert len(evidence.read(None)["retrievals"]) == n
    #  an unknown id (and so another person's) is answered as unknown
    with pytest.raises(evidence.Unknown):
        observatory.get_topic(None, None, "obs-0000000000000000")


def test_w2323_a_scheduled_run_is_refused_with_the_job_switch_off_and_runs_as_N04s_kind_when_on(monkeypatch,
                                                                                                _own_stores):
    """P10.17 ACCEPT: a scheduled run is refused with the job switch off (a schedule cannot be set, the kind is not
    due, a scheduled run_topic is refused, the job claims nothing); with the Owner's switch on the topic is due on
    N04's periodic kind science_observe, whose runner runs it at the scheduled priority."""
    from agentic_core.organism import jobs
    from agentic_core.organism.heartbeat import heartbeat
    k = jobs.JOB_KINDS["science_observe"]
    assert k["switch"] == "auto_science_observe" and k["default_on"] is False and k["periodic"] is True
    assert k["limits"]["tokens"] is None and jobs.RUNNERS["science_observe"] and "science_observe" in jobs.DUE
    assert heartbeat.job_switch("auto_science_observe") is False
    root = _own_stores
    _place(root, "openalex", "a.json", _oa_copy([_work(1, "Made-up rod damping one")]))
    _record("openalex", "a.json")
    t = observatory.create_topic(None, None, question="made-up g33 sched", terms=["damping"], providers=["openalex"])
    with pytest.raises(observatory.Refused, match=re.escape(observatory.SWITCH_OFF)):
        observatory.schedule(None, None, t["id"], "daily")
    with pytest.raises(observatory.Refused, match=re.escape(observatory.SWITCH_OFF)):
        observatory.run_topic(None, None, None, t["id"], scheduled=True)
    assert observatory.due() is False and observatory.get_topic(None, None, t["id"])["cadence"] == "manual"
    assert jobs._due("science_observe") is False

    monkeypatch.setattr(observatory, "_switch_on", lambda: True)
    got = observatory.schedule(None, None, t["id"], "daily")
    assert got["cadence"] == "daily" and got["next_due_at"]
    assert observatory.due_entries() and observatory.due() is True
    asked = []
    real = openalex.search
    monkeypatch.setattr(openalex, "search", lambda plan, **kw: asked.append(kw) or real(plan, **kw))
    import asyncio
    said = asyncio.run(observatory.run_job({"kind": "science_observe"}, lambda: None))
    assert said.startswith("science_observe: 1 topics run"), said
    assert asked and asked[-1].get("priority") == "scheduled"
    r = observatory.get_topic(None, None, t["id"])
    assert r["runs"][-1]["by"] == "the schedule" and r["next_due_at"] > r["last_run_at"]
    assert observatory.due() is False                                       # tomorrow, not now
    #  back to manual: dropped from the schedule
    observatory.schedule(None, None, t["id"], "manual")
    assert observatory.due_entries(now=__import__("datetime").datetime(2999, 1, 1,
                                                                       tzinfo=__import__("datetime").timezone.utc)) == []


def test_w2323_routes_are_held_isolated_and_a_notice_reaches_the_person_in_app_only(client, monkeypatch, tmp_path,
                                                                                    _own_stores):
    """HS-4 (H49) and HS-1 (H46): with sign-in on a plain account reads the held sentence on every Observatory route
    and the held providers' status; the Owner's review account reaches them; another account's topic reads exactly
    as an unknown id; a run's notice is stored in the person's own in-app notices (the only channel) once they switch
    the kind on, carrying ids and counts only."""
    from agentic_core import holds, notifications
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    users = tmp_path / "g33_users.json"
    monkeypatch.setattr(core, "_USER_STORE", users)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"g33 a made-up password {run}"
    who = {"plain": f"g33-plain-{run}", "rev": f"g33-rev-{run}", "rev2": f"g33-revtwo-{run}"}
    doc = {"admin": {"user_id": f"g33-admin-{run}", "username": "admin", "role": "admin",
                     "hashed_password": core._pwd_ctx.hash(f"g33 the admin's {run}"),
                     "created_at": "2026-12-01T00:00:00Z", "api_keys": []}}
    ids = {}
    for k, n in who.items():
        ids[k] = uuid.uuid4().hex
        u = {"user_id": ids[k], "username": n, "role": "user", "hashed_password": core._pwd_ctx.hash(pw),
             "created_at": "2026-12-01T00:00:00Z", "api_keys": []}
        if k in ("rev", "rev2"):
            u.update(account_kind="owner-review", review_made_by=core.REVIEW_MADE_BY, review_mode="adult")
        doc[n] = u
    users.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setattr(notifications, "_path", lambda a: tmp_path / "g33_notices" / f"{a}.json")
    H = {}
    for k, n in who.items():
        t = client.post("/api/v1/auth/token", data={"username": n, "password": pw})
        assert t.status_code == 200, t.text[:200]
        H[k] = {"Authorization": f"Bearer {t.json()['access_token']}"}
    from agentic_core.auth import review_accounts
    monkeypatch.setattr(review_accounts, "record_use", lambda *a, **k: None)
    root = _own_stores
    _place(root, "openalex", "a.json", _oa_copy([_work(1, "Made-up rod damping one")]))
    _record("openalex", "a.json")
    body = {"question": "made-up g33 route topic", "terms": ["damping"], "providers": ["openalex"]}
    for method, url, b in (("get", "/api/v1/science/observatory/topics", None),
                           ("post", "/api/v1/science/observatory/topics", body),
                           ("get", "/api/v1/science/observatory/topics/obs-0000000000000000", None),
                           ("post", "/api/v1/science/observatory/topics/obs-0000000000000000/run", None),
                           ("get", "/api/v1/science/providers/held", None)):
        r = getattr(client, method)(url, headers=H["plain"], **({"json": b} if b is not None else {}))
        assert r.status_code == 423 and r.json()["detail"] == holds.HELD_TEXT, (url, r.status_code, r.text[:200])
    assert observatory.list_topics(ids["plain"], None) == []
    st = client.get("/api/v1/science/providers/held", headers=H["rev"])
    assert st.status_code == 200 and st.json()["providers"]["openalex"]["admitted"] is True
    made = client.post("/api/v1/science/observatory/topics", headers=H["rev"], json=body)
    assert made.status_code == 200, made.text[:300]
    tid = made.json()["id"]
    notifications.set_preferences(ids["rev"], {"kinds": {observatory.NOTICE_KIND: True}})
    ran = client.post(f"/api/v1/science/observatory/topics/{tid}/run", headers=H["rev"])
    assert ran.status_code == 200 and ran.json()["notice"].startswith("stored in-app"), ran.text[:400]
    notes = json.loads((tmp_path / "g33_notices" / f"{ids['rev']}.json").read_text(encoding="utf-8"))["notices"]
    n = [x for x in notes if x["kind"] == observatory.NOTICE_KIND]
    assert len(n) == 1 and n[0]["channel"] == "in_app" and n[0]["facts"] == {"topic": tid, "new": 0, "changes": 0}
    assert "made-up g33 route topic" not in json.dumps(n[0])
    sched = client.post(f"/api/v1/science/observatory/topics/{tid}/schedule", headers=H["rev"],
                        json={"cadence": "weekly"})
    assert sched.status_code == 409 and sched.json()["detail"] == observatory.SWITCH_OFF
    theirs = client.get(f"/api/v1/science/observatory/topics/{tid}", headers=H["rev2"])
    nobody = client.get("/api/v1/science/observatory/topics/obs-0000000000000000", headers=H["rev2"])
    assert theirs.status_code == nobody.status_code == 404 and theirs.json() == nobody.json()
    assert client.post(f"/api/v1/science/observatory/topics/{tid}/run", headers=H["rev2"]).status_code == 404
    assert client.get("/api/v1/science/observatory/topics", headers=H["rev2"]).json()["topics"] == []


# ══ W2325 (SC14; P10.22 clauses 1, 5): increment 1, the Scale Navigator, behind Gate 4 ═════════════════════════════
def _rows_current(monkeypatch, which=None):
    """The source rows read as current with a licence, as the Owner's reading would enter them (test only)."""
    def rows():
        out = _all_unread()
        for rid in which or SCALE_ROWS:
            out[rid].update(status="current", read_on="2026-12-12", licence_says="made-up licence words (test)",
                            permission=MADE_UP_PERMISSION)
        return out
    monkeypatch.setattr(scales, "_rows", rows)
    #  CHANGED ON PURPOSE (G174 review 2, FU-3515): licence words alone open nothing, so the publisher's permission and
    #  its pin are stood in for too (test_g174_s2 holds that each is needed)
    monkeypatch.setattr(scales, "PERMITTED", {rid: scales.pin(r) for rid, r in rows().items() if rid in SCALE_ROWS})


MADE_UP_PERMISSION = {"kind": "words", "words": "made-up words of permission (test)", "on": "2026-12-12",
                      "notice": "a made-up notice (test)"}


SCALE_ROWS = ("bipm-si-brochure-9", "iau-2012-resolution-b2", "iau-2015-resolution-b3")


def _all_unread():
    out = copy.deepcopy(_ROWS_AS_SHIPPED())
    for rid in SCALE_ROWS:
        out[rid].update(status="named_not_read", read_on=None)
    return out


def _rows_unread(monkeypatch):
    monkeypatch.setattr(scales, "_rows", _all_unread)


def test_w2325_nothing_of_the_instrument_is_shown_before_the_owners_clearance(client, monkeypatch):
    """P10.22 ACCEPT 1 and the Owner's ruling of 12 Dec: as shipped the instrument is NOT cleared, and every surface
    of its increments answers the not-cleared sentence with no value, case or result: the navigator, the cases and a
    case's run (none runs: no child starts, nothing is kept); the gate reads the one reader of the Owner's clearance
    record (instruments.cleared("CUS")); no route path names the instrument; HS-6 (H47) is built and held."""
    assert instruments.cleared("CUS") is False
    asked = []
    real = instruments.cleared
    monkeypatch.setattr(instruments, "cleared", lambda name: asked.append(name) or real(name))
    for fn in (scales.navigator, patterns.cases, lambda: patterns.run_case(None, None, "undamped-oscillator")):
        with pytest.raises(cus.NotCleared) as e:
            fn()
        assert e.value.said == cus.NOT_CLEARED
    assert asked == ["CUS"] * 3
    started = []
    monkeypatch.setattr(runs, "start", lambda *a, **k: started.append(a))
    for method, url in (("get", "/api/v1/science/instruments/navigator"), ("get", "/api/v1/science/instruments/patterns"),
                        ("post", "/api/v1/science/instruments/patterns/undamped-oscillator/run")):
        r = getattr(client, method)(url)
        assert r.status_code == 423 and r.json()["detail"] == cus.NOT_CLEARED, (url, r.status_code, r.text[:200])
        assert "value" not in r.text and "log10" not in r.text
    assert started == [] and not evidence.read(None).get("runs")
    assert instruments.routes_naming("CUS") == [] and instruments.surface_census("CUS") == []
    from agentic_core import holds
    h47 = holds.rows()["H47"]
    assert h47["built"] is True and h47["released_on"] is None and h47["site"]["check"] == 'holds.is_open("H47", u)'
    assert 'holds.is_open("H47", u)' in (ROOT / "agentic_core/api/science.py").read_text(encoding="utf-8")
    ex = client.get("/api/v1/science/instruments/explore").json()
    assert next(i for i in ex["instruments"] if i["instrument"] == "CUS")["cleared"] is False


def test_w2325_the_scale_navigator_shows_each_value_only_with_its_source_row_and_licence(monkeypatch):
    """P10.22 cl 1 and ACCEPT: (with the Owner's clearance stood in for) every scale value resolves to a source row of
    docs/SOURCES.json that is read, current and names a licence, else it is WITHHELD with the reason (with every row
    made unread: all withheld); a computed value is computed here from the values it names and is withheld
    with them; values are grouped by dimension on a log axis, each alone, with the ledger's no-continuity wording."""
    monkeypatch.setattr(cus, "cleared", lambda: True)
    #  CHANGED ON PURPOSE (G174, 2026-12-26, the Owner's sitting I): the three rows are read as shipped, so they are
    #  made unread here to drive the withholding
    _rows_unread(monkeypatch)
    shipped = scales.navigator()
    assert all(v == [] for v in shipped["groups"].values()) and len(shipped["withheld"]) == 8
    assert all(w["why"].startswith("withheld:") for w in shipped["withheld"])
    _rows_current(monkeypatch)
    nav = scales.navigator()
    assert nav["withheld"] == [] and nav["no_continuity"] == scales.NO_CONTINUITY
    ledger = instruments.load_ledger("CUS")
    assert any(c["wording"] == scales.NO_CONTINUITY for c in ledger["claims"])
    doc = json.loads((ROOT / "docs/instruments/cus/scales.json").read_text(encoding="utf-8"))
    src = {r["id"] for r in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]}
    for item in doc["scales"] + doc["constants"]:
        assert item["source_row"] in src, item["id"]
    by = {r["id"]: r for g in nav["groups"].values() for r in g}
    assert set(by) == {s["id"] for s in doc["scales"]}
    for r in by.values():
        assert r["source"]["shown"] is True and r["source"]["licence"] and r["source"]["row"] in src
        assert r["source"]["notice"] == MADE_UP_PERMISSION["notice"], r["id"]
        assert abs(r["log10"] - __import__("math").log10(r["value"])) < 1e-12
    assert abs(by["caesium-wavelength"]["value"] - 299792458 / 9192631770) < 1e-15
    assert abs(by["light-time-one-au"]["value"] - 149597870700 / 299792458) < 1e-9
    assert [r["value"] for r in nav["groups"]["length"]] == sorted(r["value"] for r in nav["groups"]["length"])
    #  one source row unread: its values withheld, and a value computed from them withheld too
    _rows_current(monkeypatch, ("iau-2015-resolution-b3",))
    part = scales.navigator()
    wid = {w["id"] for w in part["withheld"]}
    assert {"caesium-wavelength", "caesium-period", "day", "astronomical-unit", "light-time-one-au"} <= wid
    assert "solar-radius" not in wid
    #  a computed value whose own row is read is still withheld while a value it is computed from is not shown
    _rows_current(monkeypatch, ("iau-2012-resolution-b2",))
    part = scales.navigator()
    assert [r["id"] for r in part["groups"]["length"]] == ["astronomical-unit"]
    assert "light-time-one-au" in {w["id"] for w in part["withheld"]}


def test_w2325_no_surface_says_the_refused_words_or_shows_a_refused_figure():
    """P10.22 ACCEPT: no surface of the increments (their modules, their data files, the page's components) says
    "unified", "match %" or "quantum hardware", and the ledger's refused figure is on none (surface_census)."""
    files = list((ROOT / "agentic_core/science/cus").glob("*.py")) + \
        list((ROOT / "docs/instruments/cus").glob("*.json")) + \
        [ROOT / "apps/workstation-superapp/src/components/science/ScienceIncrements.tsx",
         ROOT / "apps/workstation-superapp/src/components/science/ScienceObservatory.tsx"]
    for f in files:
        low = f.read_text(encoding="utf-8").lower()
        for w in CENSUS_WORDS:
            assert w not in low, (f.name, w)
        for fig in instruments.figures_refused("CUS"):
            assert fig.lower() not in low, (f.name, fig)
    assert instruments.surface_census("CUS") == []


# ══ W2326 (SC14; P10.22 clauses 2-4): increment 2, the Pattern Explorer and the classical cases ════════════════════
def test_w2326_each_classical_case_matches_its_benchmark_at_two_step_sizes_in_the_contained_child(monkeypatch):
    """P10.22 cl 2-3 and ACCEPT (the Owner's clearance stood in for): each case is a declared model with its
    assumptions, domain of validity, boundary conditions, references and limits; each is run through runs.start (the
    screen, the work budget, the contained child under the sandbox block with the network none) at two step sizes,
    each within its recorded benchmark's tolerance, validated by the engine, the error not larger at the smaller step
    (the observed order said), with its stability statement; each run is kept with its manifest in the person's store;
    the later increments are listed and not built."""
    monkeypatch.setattr(cus, "cleared", lambda: True)
    c = patterns.cases()
    ids = [x["id"] for x in c["cases"]]
    assert ids == ["undamped-oscillator", "damped-oscillator", "kepler-orbit", "heat-diffusion", "wave-1d"]
    for x in c["cases"]:
        for k in ("relationship", "assumptions", "domain_of_validity", "boundary_conditions", "references", "stability",
                  "limits"):
            assert x[k], (x["id"], k)
        assert len(x["steps"]) == 2 and all(s["derivation"] and s["tolerance"] > 0 for s in x["steps"])
    assert len(c["later_increments_not_built"]) == 5
    for later in ("sonif", "tensor", "anomal", "quantum"):
        assert not list((ROOT / "agentic_core/science/cus").glob(f"*{later}*"))
    launched = []
    real_spec = runs.launch_spec
    monkeypatch.setattr(runs, "launch_spec", lambda work: launched.append(real_spec(work)) or launched[-1])
    orders = {}
    for cid in ids:
        r = patterns.run_case(None, None, cid)
        assert r["outcome"] == "within its benchmark's tolerance at both steps", (cid, r)
        assert [s["outcome"] for s in r["steps"]] == ["completed", "completed"]
        assert all(s["within"] and s["classification"] == "validated" and s["max_abs_error"] <= s["tolerance"]
                   for s in r["steps"]), r["steps"]
        assert r["convergence"]["converged"] is True and r["stability"] and r["limits"]
        orders[cid] = r["convergence"]["observed_order"]
        for s in r["steps"]:
            kept = runs.get(None, evidence.ANY, s["run_id"])
            assert kept["outcome"] == "completed" and kept["screen"]["outcome"] == "not_refused"
            assert kept["validation_reference"].startswith("cus-")
    assert all(2.7 < orders[c] < 3.3 for c in ids[:3]), orders               # explicit RK23: third order
    assert all(1.8 < orders[c] < 2.2 for c in ids[3:]), orders               # the spatial step: second order
    assert len(launched) == 10
    for spec in launched:
        assert spec["env"]["WS_SANDBOX_NET"] == "none" and spec["env"].get("WS_SANDBOX_BLOCK")


def test_w2326_a_case_outside_its_tolerance_is_said_failed_and_the_screen_fails_closed(monkeypatch):
    """A case whose benchmark tolerance is not met is said FAILED with both numbers (never hidden or retried); with the
    screen held nothing runs and nothing is kept; a case of no id is refused; the route runs a case for the caller."""
    monkeypatch.setattr(cus, "cleared", lambda: True)
    real = patterns._benchmarks

    def tight():
        b = copy.deepcopy(real())
        b["cus-kepler-circular-orbit"]["tolerance"] = 1e-9
        return b
    monkeypatch.setattr(patterns, "_benchmarks", tight)
    r = patterns.run_case(None, None, "kepler-orbit")
    assert r["outcome"].startswith("FAILED") and [s["within"] for s in r["steps"]] == [False, False]
    assert all(s["max_abs_error"] > s["tolerance"] for s in r["steps"])
    monkeypatch.setattr(patterns, "_benchmarks", real)
    with pytest.raises(cus.Refused, match="no case of that id"):
        patterns.run_case(None, None, "a-made-up-case")
    with monkeypatch.context() as mp:
        _closed(mp)
        n = len(evidence.read(None).get("runs") or {})
        with pytest.raises(runs.Refused, match=re.escape(hazard.NOT_CONFIGURED)):
            patterns.run_case(None, None, "undamped-oscillator")
        assert len(evidence.read(None).get("runs") or {}) == n


def test_w2326_the_routes_answer_the_increments_for_the_caller_once_cleared(client, monkeypatch):
    """With the Owner's clearance stood in for: the navigator, the cases and one case's run answer through their
    routes (no route path names the instrument), the run kept in the caller's own store."""
    monkeypatch.setattr(cus, "cleared", lambda: True)
    _rows_current(monkeypatch)
    nav = client.get("/api/v1/science/instruments/navigator")
    assert nav.status_code == 200 and nav.json()["groups"]["length"], nav.text[:300]
    cs = client.get("/api/v1/science/instruments/patterns")
    assert cs.status_code == 200 and len(cs.json()["cases"]) == 5
    r = client.post("/api/v1/science/instruments/patterns/damped-oscillator/run")
    assert r.status_code == 200 and r.json()["convergence"]["converged"] is True, r.text[:400]
    assert client.post("/api/v1/science/instruments/patterns/nothing-here/run").status_code == 409
    for s in r.json()["steps"]:
        assert runs.get(None, evidence.ANY, s["run_id"])["outcome"] == "completed"
    assert instruments.routes_naming("CUS") == []
    #  M-CORR-07 (fix of int-base, 2026-12-12): over each whole answer, no unified-theory, match-percentage or quantum-
    #  hardware claim (the words the Hub's rendered test refuses on the page)
    for whole in (json.dumps(nav.json()), json.dumps(cs.json()), json.dumps(r.json())):
        assert not re.search(r"unified|match\s*%|quantum hardware|\d+\s*%\s*match", whole, re.I), whole[:300]



# ══ G33 review 1 ═════════════════════════════════════════════════════════════════════════════════════════════════
def test_w2322_review1_a_held_xml_copy_in_utf16_declaring_an_entity_is_refused_never_expanded():
    """G33 review 1 (defect 1): xml_root's byte test read only an ASCII-compatible copy, so a copy in UTF-16 (with or
    without a byte-order mark) declared a document type and entities and the parser expanded them. Refused now in
    every encoding the parser reads; a plain UTF-16 feed with no declaration is still read."""
    x = ('<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE f [<!ENTITY a "AAAA"><!ENTITY b "&a;&a;&a;&a;">]>'
         '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>&b;</title></entry></feed>')
    for enc in ("utf-16", "utf-16-le", "utf-16-be"):
        with pytest.raises(held.Refused, match="declares a document type or an entity"):
            held.xml_root(x.encode(enc))
    ok = '<?xml version="1.0" encoding="UTF-16"?><feed xmlns="http://www.w3.org/2005/Atom"><entry/></feed>'
    assert held.xml_root(ok.encode("utf-16")).tag.endswith("feed")


def test_w2322_review1_a_held_item_not_of_the_providers_shape_refuses_the_copy_never_a_crash(monkeypatch, _own_stores):
    """G33 review 1 (defect 2): a held copy is untrusted. An item whose fields are not of the provider's shape (ids a
    list, open_access a string, authorships a number, referenced_works a number) raised out of the adapter (a 500 on
    the route, a scheduled Observatory job stopped on every beat); now the copy is refused as malformed."""
    root = _own_stores
    for n, bad in enumerate(({"ids": [1]}, {"open_access": "y"}, {"authorships": 5}, {"referenced_works": 5})):
        name = f"bad{n}.json"
        _place(root, "openalex", name, _oa_copy([{**_work(1, "Made-up rod damping one"), **bad}]))
        _record("openalex", name)
        g = openalex.search({"query": "damping", "rows": 20})
        assert g["state"] == "not_searched" and "not of the provider's shape" in json.dumps(g), (bad, g)
        c = openalex.citations(["W9000000101"])
        assert c["state"] in ("searched", "not_searched") and "records" in c
        _record("openalex", name, action="withdraw")
    _place(root, "openalex", "cites.json", _oa_copy([{**_work(1, "one"), "referenced_works": 5}]))
    _record("openalex", "cites.json")
    c = openalex.citations(["W9000000101"])
    assert c["state"] == "not_searched" and "not of the provider's shape" in c["said"]


def test_w2323_review1_a_scheduled_runs_update_proposal_asks_at_the_scheduled_priority(monkeypatch, _own_stores):
    """G33 review 1 (defect 3): a scheduled run of a topic watching a living review made its update proposal's search
    at the interactive priority (review.propose_update called search.run without it), so a fetched provider's
    request from the schedule drew ahead of people's own. The proposal now asks at the run's priority."""
    root = _own_stores
    _place(root, "openalex", "a.json", _oa_copy([_work(1, "Made-up rod damping one")]))
    _record("openalex", "a.json")
    proto = {"question": "Does a made-up g33 rod damp?", "frame": "PICO",
             "frame_fields": {"population": "made-up rods", "intervention": "a made-up damper"},
             "criteria": {"include": ["made-up rods"], "exclude": ["none"]}, "providers": ["openalex"],
             "methodology": "narrative", "terms": ["damping"],
             "extraction_template": [{"name": "effect", "type": "number"}], "reason_codes": ["wrong_population"]}
    rv = review.create(None, None, proto, review.person(None), "made-up g33 r1 living review")
    review.start(None, rv["id"], review.person(None))
    w = observatory.create_topic(None, None, question="made-up g33 r1 watched", terms=["damping"],
                                 providers=["openalex"], watch={"review": rv["id"]})
    monkeypatch.setattr(observatory, "_switch_on", lambda: True)
    observatory.run_topic(None, None, None, w["id"], scheduled=False)
    _record("openalex", "a.json", action="withdraw")
    _place(root, "openalex", "b.json", _oa_copy([_work(2, "Made-up rod damping two")]))
    _record("openalex", "b.json")
    observatory.schedule(None, None, w["id"], "daily")
    asked = []
    real = openalex.search
    monkeypatch.setattr(openalex, "search", lambda plan, **kw: asked.append(kw.get("priority")) or real(plan, **kw))
    r = observatory.run_topic(None, None, None, w["id"], scheduled=True)
    assert r["proposal"]["proposal_id"], r["proposal"]
    assert len(asked) == 2 and asked == ["scheduled", "scheduled"], asked

# ══ the round's cross-cutting guards ═════════════════════════════════════════════════════════════════════════════
def test_g33_registers_name_the_rounds_holds_rows_and_protected_paths():
    """H49 (HS-4) is the Observatory's row, built and held; H47 (HS-6) built and held; the held providers and the
    instrument's data each have their SOURCES row; the round's modules are protected paths."""
    from agentic_core import holds
    rows = holds.rows()
    assert rows["H49"]["built"] is True and rows["H49"]["released_on"] is None
    assert 'holds.is_open("H49", u)' in (ROOT / "agentic_core/api/science.py").read_text(encoding="utf-8")
    src = {r["id"]: r for r in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]}
    for p, spec in held.PROVIDERS.items():
        assert src[spec["row"]]["licence_named"] and src[spec["row"]]["hosts"] == [], p
    prot = json.dumps(json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8")))
    for f in ("agentic_core/science/observatory.py", "agentic_core/science/providers/held.py",
              "agentic_core/science/cus/**", "docs/instruments/**"):
        assert f in prot, f
