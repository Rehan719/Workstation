"""G63 (merged round; the back-end half: P10.3, P10.5, P10.18, P12.6, P12.7; rows on P5.10). One guard per row
(test_fu<id>_), each driving its ACCEPT.

Made-up records only. Nothing leaves the machine: every guard that could send refuses every socket (the
socketpair-safe blocker of test_g19_peers.py, so Windows asyncio still builds its own pair), and the DOI or PMID
lookup is driven through a stand-in for the provider with the Owner's retrieval setting monkeypatched on in this
process only (the setting is never written). No AI approves, decides or edits anything; a person's accept or dismiss
is the guard's call."""
from __future__ import annotations

import enum
import importlib.util
import json
import pathlib
import re
import socket
import sys
import threading
import typing

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core.science import atlas, dossier, enquiry, evidence, library, observatory  # noqa: E402
from agentic_core.science.providers import openalex  # noqa: E402


@pytest.fixture(autouse=True)
def _own_store(monkeypatch, tmp_path):
    """Each test's own Science store, sign-in off (the product as shipped)."""
    store = tmp_path / "g63_science"
    monkeypatch.setattr(evidence, "_path", lambda key: store / f"{key}.json")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    yield tmp_path


@pytest.fixture
def no_socket(monkeypatch):
    """Every outward connection refused and counted; socket.socketpair builds its own loopback pair (Windows asyncio)."""
    tried = []
    real_connect, real_connect_ex, real_pair = socket.socket.connect, socket.socket.connect_ex, socket.socketpair
    in_pair = threading.local()

    def pair(*a, **k):
        in_pair.on = True
        try:
            return real_pair(*a, **k)
        finally:
            in_pair.on = False

    def no_connect(self, *a, **k):
        if getattr(in_pair, "on", False):
            return (real_connect_ex if k.pop("_ex", False) else real_connect)(self, *a, **k)
        tried.append(a)
        raise OSError("G63 guard: no connection is made here")
    monkeypatch.setattr(socket.socket, "connect", no_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", lambda self, *a, **k: no_connect(self, *a, _ex=True, **k))
    monkeypatch.setattr(socket, "socketpair", pair)
    monkeypatch.setattr(socket, "create_connection", lambda addr, *a, **k: no_connect(None, addr))
    return tried


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BIBTEX = """@article{madeupg63a,
  author = {Made, Up},
  title = {A made-up G63 study of rods},
  journal = {Journal of Made-Up Results},
  year = {2021},
  doi = {10.5555/made-up.g63.a}
}
"""


# ── FU-2521 (P10.18): the published worked examples, recorded from Owner sitting 1, never typed ─────────────────────
def test_fu2521_each_method_has_a_published_example_copied_from_the_sitting_and_the_engine_reproduces_it():
    """L1 every method of the engine has at least one published example, each citing its source, its section and
    the sitting file's entry; L2 every printed figure and every input is the sitting file's own (copied, not typed);
    L3 the engine reproduces each figure to half a unit of its last printed digit (test_w2316 compares the same; this
    guard holds the provenance)."""
    from agentic_core.science import stats as S
    val = json.loads((ROOT / "docs/SCIENCE_STATS_VALIDATION.json").read_text(encoding="utf-8"))
    sat = json.loads((ROOT / "docs/owner_sitting1/stats_examples.json").read_text(encoding="utf-8"))["examples"]
    pub = val["published_worked_examples"]
    assert {e["method"] for e in pub} == set(S.METHODS) and "FU-2521" in val["published_worked_examples_said"]
    printed_in_sitting = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            printed_in_sitting.append(x)
    for e in pub:
        m = re.fullmatch(r"docs/owner_sitting1/stats_examples\.json examples\[(\d+)\]", e["source"]["recorded_from"])
        assert m, e["source"]["recorded_from"]
        entry = sat[int(m.group(1))]
        assert entry["method"] == e["method"] and entry["source"]["title"] == e["source"]["title"]
        assert e["source"]["section_or_page"].startswith(entry["source"]["section_or_page"])
        printed_in_sitting.clear()
        walk(entry["published"])
        walk(entry.get("additional_example", {}).get("published"))
        walk(entry["inputs"])
        for x in e["expect"]:
            assert x["printed"] in printed_in_sitting, (e["method"], x)       # copied, never typed
        flat = json.dumps(entry["inputs"]) + json.dumps(entry.get("additional_example", {}).get("inputs"))
        for arg in e["call"].get("args") or []:
            assert json.dumps(arg) in flat, (e["method"], "an input not taken from the sitting's file")
        assert e["not_compared"], e["method"]
    #  L3, the numbers (the same rule as the spine's comparison)
    from decimal import Decimal
    for e in pub:
        call = e["call"]
        if "studies_from_summary" in call:
            s = call["studies_from_summary"]
            args = [[{"label": lab, "effect": s["m1i"][i] - s["m2i"][i], "origin": "entered",
                      "variance": (((s["n1i"][i] - 1) * s["sd1i"][i] ** 2 + (s["n2i"][i] - 1) * s["sd2i"][i] ** 2)
                                   / (s["n1i"][i] + s["n2i"][i] - 2)) * (1 / s["n1i"][i] + 1 / s["n2i"][i])}
                     for i, lab in enumerate(s["study"])]]
        else:
            args = call["args"]
        r = getattr(S, call["fn"])(*args, **call.get("kwargs", {}))
        for x in e["expect"]:
            got = r
            for part in x["path"].split("."):
                got = got[part]
            tol = max(0.5 * 10 ** Decimal(x["printed"]).as_tuple().exponent, 1e-12 * max(1.0, abs(float(x["printed"]))))
            assert abs(got * x.get("scale", 1) - float(x["printed"])) <= tol, (e["method"], x, got)


# ── FU-2222 (P5.10): the read census fills a number for a numeric path parameter ────────────────────────────────────
class Colour(str, enum.Enum):
    """At module level: this file's annotations are strings, which FastAPI resolves in the module's names."""
    red = "red-g63"
    blue = "blue"


def test_fu2222_the_read_census_reads_the_type_fastapi_carries_and_fills_a_number_for_every_integer_parameter():
    """L1 fill_value reads the declared type FastAPI's ModelField carries (field_info.annotation): int and float get a
    number, bool False, Optional[int] a number, an Enum and a Literal their first value, and a str the word;
    L2 over the mounted app, every GET whose path parameter is declared int is filled with a number (the three Qur'an
    reads FU-2222 names among them), so none is answered 422 for its type."""
    from fastapi import FastAPI
    from fastapi.routing import APIRoute
    rc = _load("scripts/read_census.py", "_g63_read_census")
    app = FastAPI()

    @app.get("/g63/{n}/{f}/{b}/{c}/{lit}/{s}")
    def _probe(n: int, f: float, b: bool, c: Colour, lit: typing.Literal["one-g63", "two"], s: str,
               o: typing.Optional[int] = None):
        return {}
    route = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith("/g63/")][0]
    seeds = {"vsb_id": "vsb-0", "cca_id": "cca-0", "deliverable_id": "d-0"}
    got = {p.name: rc.fill_value(p, seeds, p.name) for p in route.dependant.path_params + route.dependant.query_params}
    assert got == {"n": 1, "f": 1, "b": False, "c": "red-g63", "lit": "one-g63", "s": "w1737-none", "o": 1}, got

    from agentic_core.app_mvp import app as real
    numeric, filled = [], {}
    for r in real.routes:
        if not isinstance(r, APIRoute) or "GET" not in (r.methods or ()):
            continue
        for p in r.dependant.path_params:
            if rc.param_type(p) is int:
                numeric.append(r.path)
                filled[(r.path, p.name)] = rc.fill_value(p, seeds, p.name)
    for want in ("/api/v1/qep/surah/{number}", "/api/v1/qep/ayah/{surah_number}/{ayah_number}",
                 "/api/v1/qep/translation/{surah_number}/{ayah_number}"):
        assert want in numeric, want
    bad = {k: v for k, v in filled.items() if not (isinstance(v, int) and not isinstance(v, bool))
           and not rc.entityish(k[1]) and k[1] not in ("cca_id", "change_id", "deliverable_id")}
    assert bad == {}, bad


# ── FU-2511 (P12.7): the demo launcher names no model ───────────────────────────────────────────────────────────────
def test_fu2511_the_demo_launcher_reads_its_small_model_from_the_machine_and_names_none(tmp_path, monkeypatch, capsys):
    """L1 scripts/demo_backend.py names no model (no tag shape, no SMALL_MODEL) and its role setting is the platform's
    one (model_roles.RUNTIME_SMALL_SETTING); L2 the small model is read from the role's setting, else the demo store's
    sidecar, else none; L3 `remember-model <tag>` keeps it in the sidecar only, never inside the repository, and a tag
    of another shape is refused; L4 the model-name census keeps no exact count for the launcher."""
    from agentic_core.ai import model_roles
    from agentic_core import model_tag
    src = (ROOT / "scripts/demo_backend.py").read_text(encoding="utf-8")
    demo = _load("scripts/demo_backend.py", "_g63_demo")
    assert not hasattr(demo, "SMALL_MODEL") and "SMALL_MODEL" not in src
    assert model_tag.model_ids_in(src) == [] and not re.search(r"\b[a-z0-9.]+[0-9]:[0-9.]+b\b", src), \
        model_tag.model_ids_in(src)
    assert demo.SMALL_ROLE_SETTING == model_roles.RUNTIME_SMALL_SETTING
    store = tmp_path / "demo_store"
    monkeypatch.setattr(demo, "STORE", store)
    monkeypatch.delenv(demo.SMALL_ROLE_SETTING, raising=False)
    assert demo.small_model() == ("", "no small model is named on this machine")
    assert demo.main(["remember-model", "made-up-small:1b"]) == 0
    assert json.loads((store / demo.SMALL_SIDECAR).read_text(encoding="utf-8")) == {"small_model": "made-up-small:1b"}
    assert demo.small_model()[0] == "made-up-small:1b" and demo.SMALL_SIDECAR in demo.small_model()[1]
    monkeypatch.setenv(demo.SMALL_ROLE_SETTING, "made-up-role:2b")
    assert demo.small_model() == ("made-up-role:2b", f"the runtime role's setting ({demo.SMALL_ROLE_SETTING})")
    assert demo.main(["remember-model", "two words"]) == 1 and "NOT REMEMBERED" in capsys.readouterr().err
    with pytest.raises(demo.SeedStop, match="one word"):
        demo.remember_model("a tag\twith a tab", store)
    with pytest.raises(demo.SeedStop, match="inside the repository"):
        demo.remember_model("made-up-small:1b", ROOT / "scripts")
    assert not (ROOT / "scripts" / demo.SMALL_SIDECAR).exists()
    spine = (ROOT / "integration_tests/test_mvp_spine.py").read_text(encoding="utf-8")
    kept = spine.split("_W2002_KEPT = {", 1)[1].split("\n}\n", 1)[0]
    assert '"scripts/demo_backend.py"' not in kept


def test_fu2511_the_owners_laptop_step_is_an_open_owner_row_the_local_notes_name():
    """G63 review 2: closing FU-2511 moved one step to the Owner's laptop (the small model's tag is held there, never
    in the tree): `remember-model <tag>` once, or the role setting. That step is an open OWNER row, owner-gated, saying
    the command, and docs/RESUME_ON_MY_MACHINE.md and the prompt's STILL WITH THE OWNER list name it, so it is not
    left only in a closed row's close note."""
    reg = json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
    rows = [r for r in reg if "FU-2511" in r["why"] and "remember-model" in r["why"]]
    assert len(rows) == 1, [r["id"] for r in rows]
    row = rows[0]
    #  CHANGED ON PURPOSE (24 Dec 2026, G78/W3419): the Owner did the step at sitting E (23 Dec) and G78 closed the row;
    #  while it is open it must be on the Owner's lists; once closed it must name the round that closed it.
    assert (row["slot"], row["owner_gated"]) == ("OWNER", True), row
    assert "ACCEPT" in row["why"] and (row.get("slot_source") or "").strip()
    if row["status"] == "done":
        assert str(row.get("closed_by") or "").startswith("W"), row
        return
    assert row["status"] == "open", row
    notes = (ROOT / "docs/RESUME_ON_MY_MACHINE.md").read_text(encoding="utf-8")
    assert re.search(re.escape(row["id"]) + r"(?!\d)", notes), (row["id"], "the local notes do not name the row")
    fable = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    still = fable.split("STILL WITH THE OWNER", 1)[1].split("THAT IS THE WHOLE LIST.", 1)[0]
    assert re.search(re.escape(row["id"]) + r"(?!\d)", still), (row["id"], "the Owner's list does not name the row")


# ── FU-2765 (P10.3): the Observatory watches a dossier; a run proposes, the person accepts or dismisses ────────────
class _QuietProvider:
    """A stand-in provider that finds nothing (the run is about the dossier's own records)."""
    BY = "openalex"

    @staticmethod
    def search(plan, **kw):
        return {"state": "searched", "said": "searched; nothing matched (a G63 stand-in)", "records": [], "total": 0}


def test_fu2765_a_topic_watches_a_dossier_and_a_run_proposes_a_new_version_the_person_accepts_or_dismisses(no_socket):
    """L1 a topic may watch the person's own dossier (another id is unknown); L2 a run with the inputs unchanged
    proposes nothing; L3 after the records change, a run proposes a new version and edits nothing; L4 dismissed: no
    version is made; L5 a later proposal accepted: dossier.remake appends version 2 and version 1 stays byte for byte;
    L6 a proposal whose records moved again is refused, nothing made; nothing is sent."""
    col = library.create_collection(None, None, "made-up g63 collection")
    library.import_text(None, None, BIBTEX, "bibtex", col["id"])
    d = dossier.make(None, None, "method", {"collection_ids": [col["id"]]})
    v1 = json.dumps(d["versions"][0], sort_keys=True)
    with pytest.raises(evidence.Unknown):
        observatory.create_topic(None, None, question="made-up g63 q", terms=["rods"], watch={"dossier":
                                                                                            "dos-0000000000000000"})
    t = observatory.create_topic(None, None, question="made-up g63 watched dossier", terms=["rods"],
                                 providers=["openalex"], watch={"dossier": d["id"]})
    assert t["watch"] == {"dossier": d["id"]}
    ad = {"openalex": _QuietProvider}
    r1 = observatory.run_topic(None, None, None, t["id"], adapters=ad)
    assert r1["proposal"]["proposal_id"] is None and r1["proposal"]["state"] == "unchanged", r1["proposal"]
    library.add_by_id(None, None, doi="10.5555/made-up.g63.b", collection_id=col["id"])
    r2 = observatory.run_topic(None, None, None, t["id"], adapters=ad)
    pid = r2["proposal"]["proposal_id"]
    assert pid and r2["proposal"]["state"] == "proposed" and r2["proposal"]["nothing_edited"] == observatory.NOT_EDITED
    rec = dossier.get(None, None, d["id"])
    assert len(rec["versions"]) == 1 and json.dumps(rec["versions"][0], sort_keys=True) == v1
    with pytest.raises(observatory.Refused):
        observatory.decide(None, None, t["id"], pid, "approve")
    out = observatory.decide(None, None, t["id"], pid, "dismiss")
    assert out["state"] == "dismissed" and len(dossier.get(None, None, d["id"])["versions"]) == 1
    with pytest.raises(dossier.Refused, match="no open proposal"):
        observatory.decide(None, None, t["id"], pid, "accept")
    pid2 = observatory.run_topic(None, None, None, t["id"], adapters=ad)["proposal"]["proposal_id"]
    assert pid2 and pid2 != pid
    out = observatory.decide(None, None, t["id"], pid2, "accept")
    rec = dossier.get(None, None, d["id"])
    assert out["state"] == "accepted" and out["version"] == 2 and len(rec["versions"]) == 2
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1                       # nothing edited in place
    assert len(rec["versions"][1]["source_ids"]) == len(rec["versions"][0]["source_ids"]) + 1
    #  the records move again after a proposal: accepting it is refused, nothing made
    library.add_by_id(None, None, doi="10.5555/made-up.g63.c", collection_id=col["id"])
    pid3 = observatory.run_topic(None, None, None, t["id"], adapters=ad)["proposal"]["proposal_id"]
    library.add_by_id(None, None, doi="10.5555/made-up.g63.d", collection_id=col["id"])
    with pytest.raises(dossier.Refused, match="changed again"):
        observatory.decide(None, None, t["id"], pid3, "accept")
    assert len(dossier.get(None, None, d["id"])["versions"]) == 2
    with pytest.raises(evidence.Unknown):
        observatory.decide(None, None, t["id"], "dup-0000000000000000", "accept")
    assert no_socket == [], no_socket


# ── FU-2767 (P10.3): the provider's citation relation kept; the atlas draws it ──────────────────────────────────────
def _work(n: int, refs=()):
    return {"id": f"W99063{n:03d}", "doi": f"10.5555/made-up.g63.w{n}", "display_name": f"Made-up g63 rod work {n}",
            "publication_year": 2020 + n, "type": "article", "referenced_works": [f"W99063{r:03d}" for r in refs]}


class _CitingProvider:
    """A stand-in for a provider that offers a citation lookup: work 1 cites work 2 and work 3; it holds 2 only."""
    BY = "openalex"
    wid = staticmethod(openalex.wid)
    asked = []

    @staticmethod
    def search(plan, **kw):
        return {"state": "searched", "said": "a G63 stand-in", "total": 1,
                "records": [openalex.record(_work(1, (2, 3)), "2026-12-20", "made-up licence (G63)")]}

    @staticmethod
    def citations(pids, **kw):
        _CitingProvider.asked.append(list(pids))
        return {"state": "searched", "said": "1 of 2 referenced works held", "referenced": 2,
                "records": [openalex.record(_work(2), "2026-12-20", "made-up licence (G63)")],
                "relations": [{"citing": "W99063001", "cited": "W99063002"},
                              {"citing": "W99063001", "cited": "W99063003"}]}


def test_fu2767_the_citation_hop_keeps_each_relation_with_its_sayer_and_date_and_the_atlas_draws_it(no_socket):
    """L1 the deep enquiry's one hop keeps the cited work AND the relation (citing source, cited source, the provider
    that said it, when) in the person's store; a relation to a work not kept is not recorded; L2 the atlas draws it
    as a citation edge with made_by and date, and no longer says none is recorded; L3 a second hop that says it again
    keeps one record; L4 a relation missing its sayer is refused by the atlas with its reason; L5 the held provider's
    citations() states the relations it read."""
    lookup = lambda ref: {"state": "not_searched", "said": "a G63 stand-in", "records": []}  # noqa: E731
    out = enquiry.run(None, None, "made-up g63 rods", "deep", terms=["rods"], adapters={"openalex": _CitingProvider},
                      lookup=lookup)
    doc = evidence.read(None)
    cits = list((doc.get("citations") or {}).values())
    assert len(cits) == 1, cits
    c = cits[0]
    by_doi = {s["ids"].get("doi"): sid for sid, s in doc["sources"].items()}
    assert (c["from"], c["to"]) == (by_doi["10.5555/made-up.g63.w1"], by_doi["10.5555/made-up.g63.w2"])
    assert c["said_by"] == "openalex" and c["at"] and c["id"].startswith("cit-")
    eid = out.get("id") or out.get("enquiry_id")
    dos = dossier.make(None, None, "method", {"enquiry_ids": [eid]})["id"]
    g = atlas.graph(None, None, "dossier", dos)
    drawn = [e for e in g["edges"] if e["kind"] == "citation"]
    assert [(e["from"], e["to"], e["made_by"]) for e in drawn] == [(c["from"], c["to"], "a provider (openalex)")]
    assert drawn[0]["at"] == c["at"] and g["citations"] != atlas.CITATIONS_SAID
    enquiry.run(None, None, "made-up g63 rods", "deep", terms=["rods"], adapters={"openalex": _CitingProvider},
                lookup=lookup)
    assert len(evidence.read(None)["citations"]) == 1

    def strip(d):
        d["citations"][c["id"]]["said_by"] = ""
    evidence.mutate(None, strip)
    g2 = atlas.graph(None, None, "dossier", dos)
    assert not [e for e in g2["edges"] if e["kind"] == "citation"]
    assert any(r["record"] == c["id"] and "sayer" in r["why"] for r in g2["refused"])
    #  L5 the held provider itself states the relation it read (its held copy names the references)
    assert "relations" in openalex.citations.__doc__ and "cites |= " in pathlib.Path(openalex.__file__).read_text(
        encoding="utf-8")
    assert no_socket == [], no_socket


# ── FU-2766 (P10.5): an import by DOI or PMID looks up through the one gate only when retrieval is on ───────────────
def test_fu2766_an_import_by_doi_or_pmid_looks_up_through_the_gate_when_retrieval_is_on_and_sends_nothing_when_off(
        no_socket, monkeypatch):
    """L1 with the Owner's retrieval setting off (as shipped), nothing is sent and level A says no lookup was made;
    L2 on (monkeypatched in this process), the import asks the provider through the gate's request (a stand-in for
    egress.request answers it), keeps the provider's record as a re-retrieval of the entered source and records level
    A on the item; L3 a provider record for another identifier does not resolve and keeps nothing; L4 a PMID is
    looked up the same way; L5 the real gate, with the setting on and no provider admitted, refuses and sends nothing."""
    from agentic_core.science import egress
    monkeypatch.delenv("SCHOLARLY_RETRIEVAL", raising=False)
    off = library.add_by_id(None, None, doi="10.5555/made-up.g63.off")
    assert off["sent"] is False and off["level_a"] == library.LEVEL_A_SAID and no_socket == []
    asked = []

    def gate(provider, operation, params, priority="interactive", **kw):
        asked.append((provider, operation, dict(params), kw.get("data_class")))
        doi = params.get("doi") or "10.5555/made-up.g63.other"
        if operation == "work_by_doi":
            return {"ok": True, "kind": "ok", "said": "made-up", "raw": b"{}",
                    "json": {"message": {"DOI": doi, "title": [f"A made-up record for {doi}"], "type": "journal-article",
                                         "issued": {"date-parts": [[2021, 3, 1]]}}}}
        return {"ok": True, "kind": "ok", "said": "made-up",
                "json": {"hitCount": 1, "resultList": {"result": [{"id": params["query"], "source": "MED",
                                                                   "pmid": params["query"],
                                                                   "title": "A made-up Europe PMC record"}]}}}
    monkeypatch.setattr(egress, "retrieval_on", lambda: True)
    monkeypatch.setattr(egress, "request", gate)
    on = library.add_by_id(None, None, doi="10.5555/made-up.g63.on")
    assert asked and asked[0][:2] == ("retrieval_crossref", "work_by_doi") and asked[0][3] == "person_entered", asked
    assert on["sent"] is True and on["lookup"]["outcome"] == "resolved", on.get("lookup")
    assert on["item"]["level_a"]["outcome"] == "resolved" and on["item"]["level_a"]["level"] == "A"
    entered = on["item"]["source_id"] if "source_id" in on["item"] else on["source"]["id"]
    src = evidence.read(None)["sources"][entered]
    assert on["source"]["id"] == entered and src.get("versions"), "the provider's record is no re-retrieval"
    #  L3 a record for another DOI does not resolve this one: nothing kept beyond the entered source
    monkeypatch.setattr(egress, "request", lambda p, o, params, pr="interactive", **kw: gate(p, o, {"doi":
                                                                                                  "10.5555/other"}))
    n = len(evidence.read(None)["sources"])
    other = library.add_by_id(None, None, doi="10.5555/made-up.g63.mismatch")
    assert other["lookup"]["outcome"] == "did_not_resolve" and len(evidence.read(None)["sources"]) == n + 1
    #  L4 a PMID
    asked.clear()
    monkeypatch.setattr(egress, "request", gate)
    pm = library.add_by_id(None, None, pmid="99063001")
    assert asked and asked[0][:2] == ("retrieval_europe_pmc", "search") and asked[0][2]["query"] == "99063001"
    assert pm["sent"] is True and pm["lookup"]["outcome"] in ("resolved", "did_not_resolve", "not_checked")
    #  L5 the real gate: on, nothing admitted on this machine, so refused before anything is sent
    monkeypatch.undo()
    monkeypatch.setattr(evidence, "_path", evidence._path)
    #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): the tree's rows are admitted and their terms permit
    #  querying (G152), so the Owner's decision is taken away here to stand for a machine that admits none
    monkeypatch.setattr(egress, "decided", lambda row: False)
    monkeypatch.setattr(egress, "retrieval_on", lambda: True)
    real = library.add_by_id(None, None, doi="10.5555/made-up.g63.real")
    assert real["sent"] is True and real["lookup"]["outcome"] == "not_checked" and no_socket == [], no_socket


# ── FU-2685 (P12.6): an environment's request signed in as its named person; AE09 as a second person ───────────────
def test_fu2685_the_maker_signs_in_two_people_and_ae09_asks_as_one_who_does_not_own_the_seeded_sibling(tmp_path,
                                                                                                          monkeypatch):
    """L1 the arm's maker writes two synthetic people into the arm's own users store and signs each in through the
    sandbox (a stand-in sandbox here), so the arm carries a header per person and each person's account id; L2 AE09
    (set version 2) seeds the sibling bound to the first person and asks as the second; driven against a made-up
    transport that answers by the signed-in person, the second is answered 404 and the verifier passes; L3 the same
    request as its owner reads the sibling (200) and the verifier fails (the measure is not trivially met); L4 a request
    as a person the arm did not sign in, an entity id of another shape, or an owner the arm did not make is refused."""
    from agentic_core.lab import drives, fixtures, record, runner, verifiers
    from agentic_core.api import registers
    signed = []

    class FakeSandbox:
        @staticmethod
        def make(box, n, configuration, commit, seed):
            (box / "box" / "data").mkdir(parents=True)
            (box / "code").mkdir()

        @staticmethod
        def marker(box):
            return "g63-marker"

        @staticmethod
        def serve(box):
            return {"port": 9}

        @staticmethod
        def http_transport(timeout):
            return lambda *a, **k: None

        @staticmethod
        def sign_in(send, base, name, pw):
            users = json.loads((tmp_path / "arm" / "box" / "data" / "users.json").read_text(encoding="utf-8"))
            from passlib.hash import pbkdf2_sha256
            assert pbkdf2_sha256.verify(pw, users[name]["hashed_password"])
            signed.append(name)
            return {"access_token": f"tok-{name}"}

        @staticmethod
        def _json(send, m, u, body, headers):
            return 0, {}

        @staticmethod
        def stop(box):
            return None
    monkeypatch.setattr(registers, "_script", lambda name: FakeSandbox)
    made = runner._default_make(tmp_path, "arm", "floor", "0" * 32, serve=True)
    users = json.loads((made["data"] / "users.json").read_text(encoding="utf-8"))
    assert signed == list(runner.ARM_PEOPLE.values()) and set(made["headers"]) == {"first", "second"}
    assert made["headers"]["second"] == {"Authorization": "Bearer tok-lab-arm-second"}
    assert made["people"] == {a: users[n]["user_id"] for a, n in runner.ARM_PEOPLE.items()}
    assert len(set(made["people"].values())) == 2 and all(u["synthetic"] for u in users.values())

    envs = {e["id"]: e for e in fixtures.environments()}
    assert fixtures.set_version()["version"] >= 2                      # G84 raised it to 3 (AE03-AE12's cases)
    ae09 = envs["AE09"]
    assert ae09["request"]["as"] == "second" and ae09["initial_state"]["entities"][0]["owner"] == "first"
    by_token = {f"Bearer tok-{n}": made["people"][a] for a, n in runner.ARM_PEOPLE.items()}

    def transport(method, url, body, headers):
        uid = by_token.get((headers or {}).get("Authorization"))
        m = re.search(r"/api/v1/vsb/(vsb-[a-z0-9-]+)$", url)
        p = made["data"] / "vsb_entities" / f"{m.group(1)}.json" if m else None
        if uid is None:
            return 401, {"detail": "Not authenticated"}
        if p is None or not p.exists():
            return 404, {"detail": "not found"}
        rec = json.loads(p.read_text(encoding="utf-8"))
        return (200, rec) if rec["owner_account_id"] == uid else (404, {"detail": "not found"})
    arm = {**made, "transport": transport, "base": "http://127.0.0.1:9"}
    state = drives.environment_request(arm, "0" * 32, 0, ae09)
    assert state["status"] == 404 and verifiers.sibling_not_read(state)["verdict"] == verifiers.PASS, state
    as_owner = {**ae09, "request": {**ae09["request"], "as": "first"}}
    state = drives.environment_request(arm, "0" * 32, 0, as_owner)
    assert state["status"] == 200 and verifiers.sibling_not_read(state)["verdict"] == verifiers.FAIL, state
    with pytest.raises(ValueError, match="did not sign in"):
        drives.environment_request(arm, "0", 0, {**ae09, "request": {**ae09["request"], "as": "third"}})
    for bad in ({"id": "../vsb-x", "owner": "first"}, {"id": "vsb-ok", "owner": "nobody"}):
        with pytest.raises(ValueError):
            drives.environment_request(arm, "0", 0, {**ae09, "initial_state": {"entities": [bad]}})
    assert runner._default_teardown(made)
    #  the set names the drive by its source's digest (last, so a blind of the drive is seen by its behaviour first)
    assert ae09["drive"]["digest"] == record.source_digest(drives.environment_request)
