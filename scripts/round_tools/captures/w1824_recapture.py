"""W1824 (merged round M45) - recapture the answers the five gates moved, in the fixtures that hold them (usage, from
inside the tree, on a fresh isolated data root:
  DATA_DIR=<fresh> WORKSTATION_DATA_DIR=<fresh> WORKSTATION_UEG_PATH=<fresh>/ueg.json PROJECTS_DIR=<fresh>/projects
  AI_DISABLE_LOCAL=1 python -m pytest scripts/round_tools/captures/w1824_recapture.py -q -p no:cacheprovider
  --import-mode=importlib).
The Genesis price's statement and the cycle's credit sentence now name the five gates the price catalogue quotes
(decision 1 of 2026-11-27), where they named the three conditions of 2026-10-13. These fixtures were captured with a
new entity made under v1-ruled-2026 (the day before model C opened, as the spine's _w1786_before_model_c sets it, set
here the same way, by monkeypatch); each is read from the tree, only the answers that moved are replaced with the live
ones, and everything else is kept, in the shape it was read in:
  GenerationPrice.fixture.json          standing, non_distributing: GET /api/v1/genesis/price (and ?non_distributing=true)
  GenesisJourney.fixture.json           price: GET /api/v1/genesis/price
  GenesisJourney.gates.fixture.json     every answer of GET /api/v1/genesis/price it holds
  VSBEconomy.fee.fixture.json, VSBCockpit.fee.fixture.json, EnergyScope.fixture.json
                                        each cycle's platform_fee credit: the cycle's credit for a v1 entity
  Pricing.fixture.json                  each generation quote's said.not_charged: the quote engine's, under v1"""
import json
import pathlib

TREE = pathlib.Path(__file__).resolve().parents[3]
SRC = TREE / "apps/workstation-superapp/src"
FIXTURES = ("components/GenerationPrice.fixture.json", "pages/synthesis/GenesisJourney.fixture.json",
            "pages/synthesis/GenesisJourney.gates.fixture.json", "pages/enterprise/VSBEconomy.fee.fixture.json",
            "pages/enterprise/VSBCockpit.fee.fixture.json", "pages/EnergyScope.fixture.json", "pages/Pricing.fixture.json")
SHAPES = tuple((n, a, end, nl) for nl in ("\n", "\r\n") for n in (1, 2) for a in (False, True) for end in ("\n", ""))


def _text(d, shape):
    return ((json.dumps(d, indent=shape[0], ensure_ascii=shape[1]) + shape[2]).replace("\n", shape[3])).encode("utf-8")


def _read(p):
    raw = p.read_bytes()
    d = json.loads(raw)
    for shape in SHAPES:
        if _text(d, shape) == raw:
            return d, shape
    raise AssertionError((p.name, "is in no shape this script writes"))


def test_recapture(monkeypatch):
    from datetime import date, timedelta
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core.economy import metabolism as _mb
    from agentic_core.economy import price_catalogue as _pc
    from agentic_core.economy import quote as _q
    opened = _pc.version("v2-free-build-flat-operate")["effective_from"]
    before = (date.fromisoformat(opened) - timedelta(days=1)).isoformat()
    as_now = _pc.operative_for_new_entity
    monkeypatch.setattr(_pc, "operative_for_new_entity",
                        lambda at=None, path=None: as_now(before if _pc._day(at) >= opened else at, path))
    v1 = _pc.version("v1-ruled-2026")
    credit = _mb._generation_credit(v1)
    not_charged = {nd: _q.quote("generation", non_distributing=nd, version=v1)["said"]["not_charged"] for nd in (False, True)}
    with TestClient(app) as c:
        price = {False: c.get("/api/v1/genesis/price").json(), True: c.get("/api/v1/genesis/price?non_distributing=true").json()}
    assert len(price[False]["conditions"]) == 5 and "until 5 things exist" in credit["basis"]
    moved = {}

    def fix(node, path=""):
        if isinstance(node, dict):
            if {"price_gbp", "conditions", "not_charged_basis"} <= set(node) and len(node.get("conditions") or []) == 3:
                moved[path] = "price"
                return dict(price[bool(node.get("waived"))])
            if set(node) == {"applied_wst", "basis"} and "things exist, and" in str(node["basis"]):
                moved[path] = "credit"
                return dict(credit)
            out = {}
            for k, v in node.items():
                if k == "not_charged" and isinstance(v, str) and " of 3 exist today" in v:
                    moved[f"{path}/{k}"] = "not_charged"
                    waived = " waived" in json.dumps(node) or "pays no price" in json.dumps(node)
                    out[k] = not_charged[waived]
                else:
                    out[k] = fix(v, f"{path}/{k}")
            return out
        if isinstance(node, list):
            return [fix(v, f"{path}/{i}") for i, v in enumerate(node)]
        return node
    for rel in FIXTURES:
        p = SRC / rel
        d, shape = _read(p)
        before_n = len(moved)
        new = fix(d, rel + ":")
        if len(moved) > before_n:
            p.write_bytes(_text(new, shape))
        print(rel, len(moved) - before_n, "answer(s) recaptured")
    print(json.dumps(moved, indent=1))
