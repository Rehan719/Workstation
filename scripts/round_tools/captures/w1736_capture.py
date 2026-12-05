"""Recapture the pages' fixtures M19 changes (W1736, W1757, W1766) from the routes' own answers, on a fresh isolated
data root (usage, from inside the applied tree:
  W1736_ROOT=<tree> DATA_DIR=<fresh> WORKSTATION_DATA_DIR=<fresh> WORKSTATION_UEG_PATH=<fresh>/ueg.json
  PROJECTS_DIR=<fresh> AI_DISABLE_LOCAL=1 python -m pytest <S>/w1736_capture.py -q -p no:cacheprovider --import-mode=importlib).
Run as a pytest module so the stand-in runtime is set only by monkeypatch, in this process. Each fixture is read from
the tree, the answers named below are replaced with the live ones, everything else is kept, and the result is written
to S/w1736_src/ (the apply script replaces the tree's file only if it is still the base's, by its sha256).

GenesisJourney.fixture.json
  entity_types      GET /api/v1/economy/entity-types (W1757: the two descriptions as ruled, and no_company_formed)
  establish         POST /api/v1/genesis/establish with the page's own body for a journey of the captured request, on
                    the floor, with the second confirmation (W1504) and no name, as before (W1757: no_company_formed)
  establish_repeat  the same body again: the 409 a journey already established answers (W1736), {status, body}
VSBEconomy.fixture.json, VSBEconomy.fee.fixture.json
  each GET /api/v1/economy/entity-types answer (W1757)
ManagementSystemsHub.fixture.json
  standards, qms    GET /api/v1/mgmt/standards and the QMS outline for the captured org, on the floor (W1757)
VBSSystemsPanel.fixture.json
  systems           GET /api/v1/vbs/systems (W1757: no clause, nothing aligned)
NativeAI.configured.fixture.json (new)
  lifecycle, installed  GET /lifecycle and /lifecycle/installed with a stand-in runtime holding the configured name
                    (a made-up name) and a made-up licence text whose first line the map knows, nothing promoted (W1766)"""
import json
import os
import pathlib

TREE = pathlib.Path(os.environ["W1736_ROOT"])
S = pathlib.Path(__file__).resolve().parent
FE = "apps/workstation-superapp/src/pages/"
GJ = FE + "synthesis/GenesisJourney.fixture.json"
EC = FE + "enterprise/VSBEconomy.fixture.json"
FEE = FE + "enterprise/VSBEconomy.fee.fixture.json"
NAC = FE + "developers/NativeAI.configured.fixture.json"
TYPES = "/api/v1/economy/entity-types"
HUB = FE + "enterprise/ManagementSystemsHub.fixture.json"
VBSP = "apps/workstation-superapp/src/components/VBSSystemsPanel.fixture.json"


SHAPES = {}          # each fixture is written back in the shape it was read in


def _write(rel, d):
    indent, ascii_, end = SHAPES.get(rel, (1, False, "\n"))
    out = S / "w1736_src" / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps(d, indent=indent, ensure_ascii=ascii_) + end).encode("utf-8"))


def _own(rel):
    raw = (TREE / rel).read_bytes()
    d = json.loads(raw)
    for shape in ((1, False, "\n"), (2, True, ""), (1, True, "\n"), (2, False, "\n"), (2, True, "\n")):
        if (json.dumps(d, indent=shape[0], ensure_ascii=shape[1]) + shape[2]).encode("utf-8") == raw:
            SHAPES[rel] = shape
            return d
    raise AssertionError((rel, "is in no shape this script writes"))


def test_capture(monkeypatch, tmp_path):
    import httpx
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core.ai.native import model_resource as _mr
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
        c.portal.call(_stop)
        types = c.get(TYPES)
        assert types.status_code == 200
        types = types.json()

        g = _own(GJ)
        g["entity_types"] = types
        req = g["request"]
        j = c.post("/api/v1/genesis/journey", json={**req, "establish": False})
        assert j.status_code == 200, j.text[:300]
        j = j.json()
        assert j.get("no_model"), "the journey was not answered by the floor, as the captured one was"
        cands = j["stage_5_model_simulate_rank"].get("candidates") or []
        body = {"problem": req["problem"], "domain": req["domain"], "realm": req["realm"],
                "entity_type": types["default"], "concept": j["phase_1_conceptualisation"]["concept"],
                "design": j["phase_2_design_development"], "commercialisation": j["phase_3_commercialisation"],
                "research": j.get("stage_3_innovate_research") or "", "operations": j.get("stage_7_operational_intelligence") or "",
                "selected_candidate": cands[0] if cands else {}, "stage_verifications": j["stage_verifications"],
                "journey_id": j["journey_id"], "ai_provenance": j["ai_provenance"], "adult_learners_confirmed": False,
                "floor_served_confirmed": True}
        e = c.post("/api/v1/genesis/establish", json=body)
        assert e.status_code == 200, e.text[:300]
        assert set(g["establish"]) <= set(e.json()), sorted(set(g["establish"]) - set(e.json()))
        g["establish"] = e.json()
        again = c.post("/api/v1/genesis/establish", json=body)
        assert again.status_code == 409 and again.json()["detail"]["already_established"] is True, again.text[:300]
        g["establish_repeat"] = {"status": again.status_code, "body": again.json()}
        _write(GJ, g)

        ec = _own(EC)
        ec["answers"][TYPES] = {"status": 200, "body": types}
        _write(EC, ec)
        fee = _own(FEE)
        for case in ("apex", "entity"):
            fee[case]["opening"][TYPES] = {"status": 200, "body": types}
        _write(FEE, fee)

        #  W1757 - the systems catalogue, the standards and the quality outline as served now
        hub = _own(HUB)
        hub["standards"] = c.get("/api/v1/mgmt/standards").json()
        q = c.post("/api/v1/mgmt/qms/generate", json={"organisation_name": hub["org"], "domain": "general", "size": "small"})
        assert q.status_code == 200, q.text[:300]
        assert set(hub["qms"]) <= set(q.json()), sorted(set(hub["qms"]) - set(q.json()))
        hub["qms"] = q.json()
        _write(HUB, hub)
        vbs = _own(VBSP)
        vbs["systems"] = c.get("/api/v1/vbs/systems").json()
        _write(VBSP, vbs)

        #  the stand-in runtime: the configured name installed, a made-up licence text, nothing promoted
        base = "http://w1736-runtime.test:11434"
        monkeypatch.setenv("OLLAMA_MODEL", "w1736-made-up-model")     # a made-up name: no model is named here
        conf = _mr.configured_default_local()
        monkeypatch.setenv("OLLAMA_URL", base + "/api/generate")
        monkeypatch.delenv("AI_DISABLE_LOCAL", raising=False)
        monkeypatch.setattr(_mr, "_lifecycle_path", lambda *_a, **_k: tmp_path / "w1736_model_lifecycle.json")
        monkeypatch.setitem(_mr._MODELS_CACHE, "at", 0)
        monkeypatch.setitem(_mr._OLLAMA_CACHE, "at", 0)

        class _Resp:
            def __init__(self, code, b):
                self.status_code, self._b = code, b
                self.content = json.dumps(b).encode("utf-8")

            def json(self):
                return self._b

        def _get(url, *a, **k):
            if str(url) == base + "/api/tags":
                return _Resp(200, {"models": [{"name": conf, "model": conf, "digest": "sha256:w1736-made-up-build",
                                               "size": 1234, "details": {"family": "w1736-made-up-architecture"}}]})
            if str(url) == base + "/api/ps":
                return _Resp(200, {"models": []})
            return _Resp(404, {})

        def _post(url, *a, **k):
            if str(url) == base + "/api/show":
                return _Resp(200, {"license": "Apache License\nW1736 made-up text standing in for a licence; it is "
                                              "no licence.\n"})
            return _Resp(500, {"error": "w1736: not answering"})
        monkeypatch.setattr(httpx, "get", _get)
        monkeypatch.setattr(httpx, "post", _post)
        lc = c.get("/api/v1/native-ai/lifecycle")
        inst = c.get("/api/v1/native-ai/lifecycle/installed")
        assert lc.status_code == 200 and inst.status_code == 200, (lc.text[:200], inst.text[:200])
        assert lc.json()["served_by_configuration"]["served_by_configuration"] is True, lc.json()["served_by_configuration"]
        _write(NAC, {"lifecycle": {"status": 200, "body": lc.json()}, "installed": {"status": 200, "body": inst.json()}})
